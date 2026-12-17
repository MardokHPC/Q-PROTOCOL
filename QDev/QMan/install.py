#!/usr/bin/env python3
"""QMan - install the memory protocol in a folder.

Additive: overwrites nothing that exists, renames nothing, touches no project
document. Writes only the gaps. If the folder declares another protocol in
PROJECT.json it stops with exit 2 without writing unless --force is given.
--update-tools copies only tools/check_memory.py and tools/hooks/pre-commit and
updates .gitattributes.

Usage:
    python install.py <folder> [--name NAME] [--version X.Y.Z] [--branch BRANCH]
                                [--live-state FILE] [--with-state] [--update-tools]
                                [--force] [--dry-run]
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKELETON = HERE / "skeleton"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
PROTOCOL = "QMan-1"
REQUIRED = [
    "AGENTS.md",
    "HANDOFF.md",
    "PROJECT.json",
    "tools/check_memory.py",
    "tools/hooks/pre-commit",
]
OPTIONAL = ["STATE.md"]

# If the name is already taken by a project file, the alternative is written and
# declared in PROJECT.json. Nothing is overwritten and nothing is renamed.
ALTERNATIVES = {"AGENTS.md": "QMAN.md"}

# Names the live state cannot take: protocol files and a path under tools/ or history/.
RESERVED_NAMES = {
    "project.json",
    "agents.md",
    "state.md",
    ".gitignore",
    ".gitattributes",
    "qman.md",
    "masterhandoff.md",
    "version",
}
RESERVED_DIRS = {"tools", "history"}

GITATTRIBUTES_RULE = "tools/hooks/* text eol=lf"

BASE_TEXT = "<to fill in: what the project does and for whom, in three lines.>"
END_MARKER = "# --- end QMan ---"


class ContainmentError(Exception):
    """Raised when a write would leave the destination or follow a link/hardlink."""


def run(*commands):
    try:
        completed = subprocess.run(commands, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def repo_toplevel(destination):
    top = run("git", "-C", str(destination), "rev-parse", "--show-toplevel")
    if not top:
        return None
    try:
        return Path(top).resolve()
    except OSError:
        return None


def current_branch(destination):
    branch = run("git", "-C", str(destination), "symbolic-ref", "--short", "HEAD")
    return branch or "main"


def existing_version(destination):
    path = destination / "VERSION"
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if text:
            return text
    return "0.1.0"


def fill(text, values):
    return PLACEHOLDER.sub(lambda match: values.get(match.group(1), match.group(0)), text)


def declared_agents(destination):
    path = destination / "PROJECT.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and isinstance(data.get("agents"), str):
        return data["agents"]
    return None


def is_reparse(path):
    """Symlink, junction or Windows reparse point."""
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    if os.name != "nt":
        return False
    is_junction = getattr(os.path, "isjunction", None)
    if is_junction is not None:
        try:
            if is_junction(str(path)):
                return True
        except OSError:
            return True
    try:
        result = os.lstat(str(path))
    except OSError:
        return True
    tag = getattr(result, "st_reparse_tag", None)
    if tag is not None:
        return tag in (0xA000000C, 0xA0000003)
    attributes = getattr(result, "st_file_attributes", 0)
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def safe_target(destination, relative, check_hardlink=True):
    """Resolve a write target inside the destination, refusing links and hardlinks."""
    parts = [p for p in str(relative).replace("\\", "/").split("/") if p not in ("", ".")]
    root = destination.resolve()
    current = destination
    for part in parts:
        current = current / part
        try:
            exists = current.exists() or current.is_symlink()
        except OSError as exc:
            raise ContainmentError("cannot inspect %s: %s" % (current, exc))
        if exists and is_reparse(current):
            raise ContainmentError("refusing to write through a link or junction: %s" % current)
    try:
        candidate = (destination / Path(*parts)).resolve()
        candidate.relative_to(root)
    except (OSError, ValueError):
        raise ContainmentError("refusing to write outside the folder: %s" % relative)
    if candidate.exists() and not candidate.is_dir() and check_hardlink:
        try:
            if os.stat(candidate).st_nlink > 1:
                raise ContainmentError("refusing to overwrite a hardlinked file: %s" % candidate)
        except OSError as exc:
            raise ContainmentError("cannot stat %s: %s" % (candidate, exc))
    return candidate


def validate_relative(value, label, destination, reserved=False):
    """Validate a relative path inside the destination. Return (path, error)."""
    if not isinstance(value, str):
        return None, "%s must be a string" % label
    if not value or not value.strip():
        return None, "%s cannot be empty" % label
    if value != value.strip():
        return None, "%s has leading or trailing whitespace" % label
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None, "%s contains control characters" % label
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", value):
        return None, "%s must be a relative path inside the folder" % label
    raw_parts = re.split(r"[\\/]", value)
    if any(part == ".." for part in raw_parts):
        return None, "%s must not contain .." % label
    parts = [part for part in raw_parts if part not in ("", ".")]
    if not parts:
        return None, "%s cannot be empty" % label
    if parts[0].lower() == ".git":
        return None, "%s must not start with .git" % label
    for part in parts:
        if part.endswith(".") or part.endswith(" "):
            return None, "%s has a component ending with a dot or space" % label
    if reserved and parts[0].startswith(("!", "#")):
        return None, "%s must not start with ! or #" % label
    rel = "/".join(parts)
    if reserved:
        if parts[-1].lower() in RESERVED_NAMES or parts[0].lower() in RESERVED_DIRS:
            return None, "%s uses a reserved name or directory" % label
    try:
        root = destination.resolve()
        candidate = (destination / Path(*parts)).resolve()
        candidate.relative_to(root)
    except (OSError, ValueError):
        return None, "%s escapes the folder (including through a symlink)" % label
    return rel, None


def preflight(destination, plans):
    for relative, will_write in plans:
        safe_target(destination, relative, check_hardlink=will_write)


def gitattributes_action(destination):
    path = destination / ".gitattributes"
    if not path.exists():
        return "create"
    text = path.read_bytes().decode("utf-8-sig", errors="replace")
    for line in text.splitlines():
        if " ".join(line.split()) == GITATTRIBUTES_RULE:
            return "skip"
    return "append"


def ensure_gitattributes(destination, dry_run):
    action = gitattributes_action(destination)
    if action == "skip":
        return "skipped: .gitattributes (hook LF rule present)"
    if action == "create":
        if not dry_run:
            target = safe_target(destination, ".gitattributes", check_hardlink=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8", newline="\n") as writer:
                writer.write(GITATTRIBUTES_RULE + "\n")
        return "created: .gitattributes"
    target = safe_target(destination, ".gitattributes", check_hardlink=True)
    raw = target.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    newline = "\r\n" if "\r\n" in text else "\n"
    if not dry_run:
        data = bytearray(raw)
        if text and not (text.endswith("\n") or text.endswith("\r")):
            data += newline.encode("utf-8")
        if text and not (text.endswith("\n\n") or text.endswith("\r\n\r\n")):
            data += newline.encode("utf-8")
        data += (GITATTRIBUTES_RULE + newline).encode("utf-8")
        target.write_bytes(bytes(data))
    return "updated: .gitattributes (hook LF rule added)"


def gitignore_would_write(destination, live_state):
    path = destination / ".gitignore"
    if not path.exists():
        return True
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return True
    if "QMan: local documents do not ship" not in text:
        return True
    if live_state and live_state not in ("MASTERHANDOFF.md", "HANDOFF.md"):
        lines = text.splitlines()
        if live_state not in lines and END_MARKER in lines:
            return True
    return False


def gitignore_block(live_state):
    lines = [
        "# --- QMan: local documents do not ship ---",
        "MASTERHANDOFF.md",
        "HANDOFF.md",
        "*_REVIEW.md",
        "PLAN_*.md",
    ]
    if live_state and live_state not in ("MASTERHANDOFF.md", "HANDOFF.md") and live_state not in lines:
        lines.append(live_state)
    lines.append(END_MARKER)
    return "\n".join(lines) + "\n"


def gitignore_template(live_state):
    text = (SKELETON / ".gitignore").read_text(encoding="utf-8")
    if not live_state or live_state in ("MASTERHANDOFF.md", "HANDOFF.md"):
        return text
    lines = text.splitlines()
    if live_state not in lines and END_MARKER in lines:
        lines.insert(lines.index(END_MARKER), live_state)
        text = "\n".join(lines) + "\n"
    return text


def handle_gitignore(destination, live_state, dry_run):
    """Create .gitignore, or append the local-document block to the existing one."""
    path = destination / ".gitignore"
    if not path.exists():
        if not dry_run:
            target = safe_target(destination, ".gitignore", check_hardlink=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8", newline="\n") as writer:
                writer.write(gitignore_template(live_state))
        return "created: .gitignore"
    text = path.read_text(encoding="utf-8", errors="replace")
    if "QMan: local documents do not ship" in text:
        if live_state and live_state not in ("MASTERHANDOFF.md", "HANDOFF.md"):
            lines = text.splitlines()
            if live_state not in lines and END_MARKER in lines:
                lines.insert(lines.index(END_MARKER), live_state)
                if not dry_run:
                    target = safe_target(destination, ".gitignore", check_hardlink=True)
                    with target.open("w", encoding="utf-8", newline="\n") as writer:
                        writer.write("\n".join(lines) + "\n")
                return "updated: .gitignore (live state added)"
        return "skipped: .gitignore (QMan block already present)"
    if not dry_run:
        target = safe_target(destination, ".gitignore", check_hardlink=True)
        with target.open("a", encoding="utf-8", newline="\n") as writer:
            if not text.endswith("\n"):
                writer.write("\n")
            writer.write(gitignore_block(live_state))
    return "updated: .gitignore (local documents block)"


def project_validation_error(data, destination):
    if not isinstance(data, dict):
        return "JSON object required"
    if data.get("protocol") != PROTOCOL:
        return "protocol must be %s" % PROTOCOL
    for field in ("protocol", "project", "live_state", "agents"):
        if not isinstance(data.get(field), str) or not data.get(field).strip():
            return "%s is missing or empty" % field
    _rel, error = validate_relative(data["live_state"], "live_state", destination, reserved=True)
    if error:
        return error
    if data["agents"].strip() not in ("AGENTS.md", "QMAN.md"):
        return "agents must be AGENTS.md or QMAN.md"
    return None


def update_index_hook(destination):
    if repo_toplevel(destination) == destination.resolve():
        run(
            "git",
            "-C",
            str(destination),
            "update-index",
            "--add",
            "--chmod=+x",
            "--",
            "tools/hooks/pre-commit",
        )


def update_tools(destination, dry_run):
    if not destination.is_dir():
        print("error: %s does not exist." % destination, file=sys.stderr)
        return 2
    safe_target(destination, "PROJECT.json", check_hardlink=True)
    project_path = destination / "PROJECT.json"
    if not project_path.is_file():
        print("refused: PROJECT.json is missing; --update-tools needs a QMan-1 project.", file=sys.stderr)
        return 2
    try:
        data = json.loads(project_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print("refused: PROJECT.json cannot be read (%s)." % exc, file=sys.stderr)
        return 2
    error = project_validation_error(data, destination)
    if error:
        print("refused: PROJECT.json is not valid QMan-1: %s." % error, file=sys.stderr)
        return 2

    check_rel = "tools/check_memory.py"
    hook_rel = "tools/hooks/pre-commit"
    attr_action = gitattributes_action(destination)
    plans = [(check_rel, True), (hook_rel, True)]
    if attr_action != "skip":
        plans.append((".gitattributes", True))
    preflight(destination, plans)

    if not dry_run:
        for relative, mode in ((check_rel, 0o644), (hook_rel, 0o755)):
            source = SKELETON / relative
            if not source.is_file():
                print("error: skeleton %s is missing." % relative, file=sys.stderr)
                return 2
            target = safe_target(destination, relative, check_hardlink=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            try:
                os.chmod(str(target), mode)
            except OSError:
                pass
        update_index_hook(destination)
    attr_status = ensure_gitattributes(destination, dry_run)

    print("QMan-1 update-tools -> %s" % destination)
    print("  updated: tools/check_memory.py")
    print("  updated: tools/hooks/pre-commit")
    print("  %s" % attr_status)
    if dry_run:
        print("\ndry run: nothing was written.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Install the QMan protocol in a folder.")
    parser.add_argument("destination", nargs="?", default=".", help="project folder")
    parser.add_argument("--name", help="project name (default: folder name)")
    parser.add_argument("--version", help="declared version (default: from VERSION or 0.1.0)")
    parser.add_argument("--branch", help="official branch (default: current one or main)")
    parser.add_argument(
        "--live-state", default="HANDOFF.md", help="file holding the state (default: HANDOFF.md)"
    )
    parser.add_argument("--with-state", action="store_true", help="also create STATE.md")
    parser.add_argument(
        "--update-tools",
        action="store_true",
        help="copy only tools/check_memory.py and tools/hooks/pre-commit, update .gitattributes",
    )
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--dry-run", action="store_true", help="show without writing")
    options = parser.parse_args()

    destination = Path(options.destination).resolve()
    if destination.exists() and not destination.is_dir():
        print("error: %s exists but is not a folder." % destination, file=sys.stderr)
        return 2

    if options.update_tools:
        return update_tools(destination, options.dry_run)

    live_state, live_error = validate_relative(
        options.live_state, "--live-state", destination, reserved=True
    )
    if live_error:
        print("error: %s." % live_error, file=sys.stderr)
        return 2
    options.live_state = live_state

    if not options.force and (destination / "PROJECT.json").exists():
        project_path = destination / "PROJECT.json"
        safe_target(destination, "PROJECT.json", check_hardlink=True)
        try:
            existing = json.loads(project_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            print("refused: PROJECT.json exists but is not valid JSON (%s)." % exc, file=sys.stderr)
            print("  Nothing written. To replace it anyway: --force", file=sys.stderr)
            return 2
        if not isinstance(existing, dict) or existing.get("protocol") != PROTOCOL:
            protocol = existing.get("protocol") if isinstance(existing, dict) else None
            print(
                "refused: PROJECT.json declares protocol %r, not %s." % (protocol, PROTOCOL),
                file=sys.stderr,
            )
            print("  Nothing written: this folder belongs to another protocol.", file=sys.stderr)
            print("  To replace it anyway: --force", file=sys.stderr)
            return 2

    if not options.dry_run and not destination.is_dir():
        destination.mkdir(parents=True, exist_ok=True)

    name = options.name or destination.name
    version = options.version or existing_version(destination)
    branch = options.branch or current_branch(destination)
    today = datetime.date.today().isoformat()

    values = {
        "PROJECT": name,
        "VERSION": version,
        "BRANCH": branch,
        "LIVE_STATE": options.live_state,
        "DATE": today,
        "BRIEF_DESCRIPTION": BASE_TEXT,
    }

    to_do = list(REQUIRED)
    if options.with_state:
        to_do += OPTIONAL

    known_agents = declared_agents(destination)

    # The name actually used for each file: the original one, or the alternative
    # declared when the name is already taken. None = skip and say so.
    effective = {}
    for relative in to_do:
        target_relative = options.live_state if relative == "HANDOFF.md" else relative
        taken = (destination / target_relative).exists() and not options.force
        if not taken:
            effective[relative] = target_relative
            continue
        if relative == "AGENTS.md" and known_agents == "AGENTS.md":
            effective[relative] = None
            continue
        alternative = ALTERNATIVES.get(relative)
        effective[relative] = (
            alternative if alternative and not (destination / alternative).exists() else None
        )

    agent_name = effective.get("AGENTS.md") or known_agents or "AGENTS.md"

    declared = {
        "schema": 1,
        "protocol": "QMan-1",
        "project": name,
        "version": version,
        "version_file": "VERSION",
        "branch": branch,
        "live_state": options.live_state,
        "agents": agent_name,
        "release_commit": None,
        "tag": None,
        "manifest": None,
        "manifest_n": None,
        "image": None,
        "image_id": None,
        "updated": today,
    }

    history_rel = "history/%s.md" % today[:7]
    planned = []
    for relative in to_do:
        chosen = effective.get(relative)
        if chosen is not None:
            planned.append((chosen, True))
    if gitignore_would_write(destination, options.live_state):
        planned.append((".gitignore", True))
    if gitattributes_action(destination) != "skip":
        planned.append((".gitattributes", True))
    if not (destination / history_rel).exists():
        planned.append((history_rel, True))
    preflight(destination, planned)

    created, skipped = [], []
    for relative in to_do:
        source = SKELETON / relative
        chosen = effective.get(relative)
        if chosen is None:
            target_relative = options.live_state if relative == "HANDOFF.md" else relative
            if (destination / target_relative).exists():
                skipped.append("%s (exists)" % target_relative)
            else:
                skipped.append("%s (name and alternative are both taken)" % relative)
            continue
        if not source.is_file() and relative != "PROJECT.json":
            print("warning: skeleton %s is missing, skipping" % relative)
            skipped.append("%s (skeleton missing)" % relative)
            continue

        target = safe_target(destination, chosen, check_hardlink=True)
        if options.dry_run:
            created.append(chosen)
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        if relative == "PROJECT.json":
            target.write_text(
                json.dumps(declared, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        else:
            text = source.read_text(encoding="utf-8")
            if PLACEHOLDER.search(text):
                text = fill(text, values)
            if PLACEHOLDER.search(text):
                print("warning: %s contains unfilled placeholders" % relative)
            target.write_text(text, encoding="utf-8")
            if relative == "tools/hooks/pre-commit":
                try:
                    os.chmod(str(target), 0o755)
                except OSError:
                    pass
        if relative == "HANDOFF.md":
            created.append(chosen)
        elif chosen != relative:
            created.append("%s (instead of %s, already taken)" % (chosen, relative))
        else:
            created.append(chosen)

    # .gitignore: created, or updated with the local-document block
    gitignore_status = handle_gitignore(destination, options.live_state, options.dry_run)

    # .gitattributes: hook files stay LF on every checkout
    gitattributes_status = ensure_gitattributes(destination, options.dry_run)

    # chronology: the folder exists and the month file has its header
    history = destination / history_rel
    if not (destination / history_rel).exists():
        if not options.dry_run:
            history_target = safe_target(destination, history_rel, check_hardlink=True)
            history_target.parent.mkdir(parents=True, exist_ok=True)
            history_target.write_text(
                "# History - %s\n\n"
                "> Project chronology: appended at the bottom, never rewritten. The current state\n"
                "> lives in `%s`; the numbers live in `STATE.md`.\n\n"
                "## %s - start\n\n"
                "- QMan-1 installed: AGENTS.md, PROJECT.json, tools/check_memory.py.\n"
                % (name, options.live_state, today),
                encoding="utf-8",
            )
        created.append(history_rel)
    else:
        skipped.append("%s (exists)" % history_rel)

    # hook: only if the folder is the root of a git repository
    if options.dry_run:
        if (destination / ".git").exists() or repo_toplevel(destination) == destination:
            hook_note = "dry run: core.hooksPath not changed (would be tools/hooks)"
        else:
            hook_note = "not a git repo: once it is one, run git config core.hooksPath tools/hooks"
    else:
        top = repo_toplevel(destination)
        if top is None:
            hook_note = "not a git repo: once it is one, run git config core.hooksPath tools/hooks"
        elif top != destination:
            hook_note = (
                "warning: folder is inside another git repo (%s): core.hooksPath not touched" % top
            )
        else:
            current = run("git", "-C", str(destination), "config", "--get", "core.hooksPath") or ""
            if current.strip() == "tools/hooks":
                hook_note = "core.hooksPath already tools/hooks"
            elif current.strip():
                hook_note = (
                    "warning: core.hooksPath already set to %r; left unchanged. "
                    "To use the QMan hook: git config core.hooksPath tools/hooks" % current.strip()
                )
            else:
                run("git", "-C", str(destination), "config", "core.hooksPath", "tools/hooks")
                hook_note = "core.hooksPath set to tools/hooks"
            update_index_hook(destination)

    print("QMan-1 -> %s" % destination)
    print(
        "  project: %s   version: %s   branch: %s   live state: %s   contract: %s"
        % (name, version, branch, options.live_state, agent_name)
    )
    for relative in created:
        print("  created:  %s" % relative)
    for relative in skipped:
        print("  skipped: %s" % relative)
    print("  %s" % gitignore_status)
    print("  %s" % gitattributes_status)
    print("  %s" % hook_note)
    if options.dry_run:
        print("\ndry run: nothing was written.")
    else:
        print(
            "\nNow: fill in %s (three slots), then run python tools/check_memory.py" % agent_name
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ContainmentError as exc:
        print("error: %s" % exc, file=sys.stderr)
        print("  nothing was written.", file=sys.stderr)
        sys.exit(3)
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        print(
            "  installation is incomplete; fix the cause and rerun the same command.",
            file=sys.stderr,
        )
        sys.exit(3)
