#!/usr/bin/env python3
"""QMan - verify that the state declared in PROJECT.json matches the repo.

Checks only what the JSON declares: version, branch, release commit, tag, manifest hash, image id,
live state naming the version. Fields set to null are skipped, so a project on day zero passes with
warnings only.

Exit 0 if everything matches, 1 otherwise. Non-blocking checks (missing live state or version file,
docker not running, folder without git) are WARN.

Usage: python tools/check_memory.py
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECLARED = ROOT / "PROJECT.json"
rows = []


def git(*args):
    try:
        completed = subprocess.run(
            ("git",) + args,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout).strip()
        return None, message.splitlines()[0] if message else "exit %d" % completed.returncode
    return completed.stdout.strip(), None


def row(name, expected, found, ok, blocking=True):
    rows.append((name, str(expected), str(found), ok, blocking))


def main():
    if not DECLARED.exists():
        print("PROJECT.json is missing")
        return 1
    state = json.loads(DECLARED.read_text(encoding="utf-8"))

    def field(name, default=None):
        value = state.get(name, default)
        return value if value not in ("", None) else default

    # 1. declared version against the file that holds it (skipped when version is null)
    declared_version = field("version")
    if declared_version is not None:
        version_file = field("version_file", "VERSION")
        version_path = ROOT / version_file
        if version_path.is_file():
            found_version = version_path.read_text(encoding="utf-8", errors="replace").strip()
            row(
                "version (%s)" % version_file,
                declared_version,
                found_version,
                found_version == str(declared_version),
            )
        else:
            row("version (%s)" % version_file, declared_version, "file missing", False, False)

    # 2. git: the official branch must exist and contain the release commit
    head, _ = git("rev-parse", "--is-inside-work-tree")
    in_git = head == "true"
    branch = field("branch", "main")
    release = field("release_commit")
    tag = field("tag")

    if not in_git:
        row("git repository", "yes", "no (.git missing)", False, False)
    else:
        if release:
            try:
                completed = subprocess.run(
                    ("git", "merge-base", "--is-ancestor", release, branch),
                    cwd=str(ROOT),
                    capture_output=True,
                    timeout=120,
                )
                contains = completed.returncode == 0
            except (OSError, subprocess.SubprocessError):
                contains = False
            tip, _ = git("rev-parse", "--short=7", branch)
            row(
                "%s contains the release" % branch,
                release[:7],
                "%s (tip %s)" % ("yes" if contains else "NO", tip or "?"),
                contains,
            )
        else:
            head_exists, _ = git("rev-parse", "--verify", "--quiet", "HEAD")
            if not head_exists:
                # Day zero: the branch does not exist until the first commit lands.
                # Blocking here would make the first commit impossible, so WARN.
                row("%s exists" % branch, "yes", "no commits yet", False, False)
            else:
                found, _ = git("rev-parse", "--verify", "--quiet", branch)
                row("%s exists" % branch, "yes", "yes" if found else "no", bool(found))

        if tag:
            existing, _ = git("tag", "--list", tag)
            if not existing:
                row("tag %s" % tag, (release or "-")[:7], "missing", False)
            elif release:
                pointing, _ = git("rev-list", "-n", "1", tag)
                row("tag %s" % tag, release[:7], (pointing or "error")[:7], pointing == release)
            else:
                row("tag %s" % tag, "-", "without release_commit", False, False)

    # 3. manifest: number of entries and hashes, only if declared
    entry_count = field("manifest_n")
    if entry_count:
        manifest_path = ROOT / field("manifest", "MANIFEST.sha256")
        if not manifest_path.is_file():
            row("MANIFEST", manifest_path.name, "missing", False)
        else:
            entries = []
            for line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(None, 1)
                if len(parts) == 2:
                    entries.append((parts[0], parts[1].strip()))
            row("files in MANIFEST", entry_count, len(entries), str(entry_count) == str(len(entries)))
            wrong = []
            for digest, relative in entries:
                path = ROOT / relative
                if not path.is_file():
                    wrong.append(relative + " (missing)")
                elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                    wrong.append(relative)
            row(
                "MANIFEST hashes",
                "%d/%d ok" % (len(entries), len(entries)),
                "%d/%d ok" % (len(entries) - len(wrong), len(entries)),
                not wrong,
            )
            for relative in wrong[:10]:
                row("  differs", "-", relative, False)

    # 4. docker image, only if declared
    image = field("image")
    if image:
        found_image = None
        try:
            completed = subprocess.run(
                ("docker", "image", "inspect", "--format", "{{.Id}}", image),
                capture_output=True,
                text=True,
                timeout=60,
            )
            if completed.returncode == 0:
                found_image = completed.stdout.strip().replace("sha256:", "")[:12]
        except (OSError, subprocess.SubprocessError):
            found_image = None
        if found_image is None:
            row("image " + image, field("image_id"), "not verifiable (docker not running)", False, False)
        else:
            row("image " + image, field("image_id"), found_image, found_image == str(field("image_id")))

    # 5. live state: it exists, and it names the version it claims to describe.
    #    A timestamp comparison cannot work: the state is written before the commit that
    #    records it, so every new commit would flip the verdict.
    live_state = field("live_state", "HANDOFF.md")
    live_state_path = ROOT / live_state
    if not live_state_path.is_file():
        row("live state (%s)" % live_state, "exists", "missing", False, False)
    else:
        state_text = live_state_path.read_text(encoding="utf-8", errors="replace")
        version = str(field("version", ""))
        if not version:
            row("live state names the version", "-", "no version declared", False, False)
        else:
            row(
                "live state names the version",
                version,
                "yes" if version in state_text else "no",
                version in state_text,
                False,
            )

    # 5b. operating contract: the file declared in `agents` must exist.
    #     Reported only when missing: a constant OK on a static file is noise.
    agents = field("agents", "AGENTS.md")
    if not (ROOT / agents).is_file():
        row("operating contract (%s)" % agents, "exists", "missing", False, False)

    # 6. worktree: informational, exactly one is the norm
    listing, _ = git("worktree", "list", "--porcelain")
    count = sum(1 for r in (listing or "").splitlines() if r.startswith("worktree "))
    if count:
        row("registered worktrees", "1", count, count == 1, False)

    # 7. the contract must stay local: a tracked MASTERHANDOFF.md ships the private notes
    if in_git:
        tracked, _ = git("ls-files", "--", "MASTERHANDOFF.md")
        if tracked:
            row("MASTERHANDOFF.md is local", "not tracked", "tracked", False)

    # print
    width = max(len(r[0]) for r in rows) + 2
    failed = 0
    for name, expected, found, ok, blocking in rows:
        if ok:
            sign = "OK  "
        elif blocking:
            sign = "FAIL"
            failed += 1
        else:
            sign = "WARN"
        print("%s %-*s  expected: %-26s found: %s" % (sign, width, name, expected, found))

    print()
    if failed:
        print("%d checks failed: the declared state does not match the repo." % failed)
        return 1
    print("state consistent: PROJECT.json describes the repo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
