#!/usr/bin/env python3
"""QMan - install the memory protocol in a folder.

Additive: overwrites nothing that exists, renames nothing, touches no project
document. Writes only the gaps.

Usage:
    python install.py <folder> [--name NAME] [--version X.Y.Z] [--branch BRANCH]
                                [--live-state FILE] [--with-state] [--force] [--dry-run]
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKELETON = HERE / "skeleton"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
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

BASE_TEXT = "<to fill in: what the project does and for whom, in three lines.>"
END_MARKER = "# --- end QMan ---"


def run(*commands):
    try:
        completed = subprocess.run(commands, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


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
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and isinstance(data.get("agents"), str):
        return data["agents"]
    return None


def safe_live_state(destination, value):
    if not isinstance(value, str) or not value:
        return False
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        return False
    try:
        (destination / path).resolve().relative_to(destination.resolve())
    except (OSError, ValueError):
        return False
    return True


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
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8", newline="\n") as writer:
                writer.write(gitignore_template(live_state))
        return "created: .gitignore"
    text = path.read_text(encoding="utf-8", errors="replace")
    if "QMan: local documents do not ship" in text:
        if live_state and live_state not in ("MASTERHANDOFF.md", "HANDOFF.md"):
            lines = text.splitlines()
            if live_state not in lines and END_MARKER in lines:
                lines.insert(lines.index(END_MARKER), live_state)
                if not dry_run:
                    with path.open("w", encoding="utf-8", newline="\n") as writer:
                        writer.write("\n".join(lines) + "\n")
                return "updated: .gitignore (live state added)"
        return "skipped: .gitignore (QMan block already present)"
    if not dry_run:
        with path.open("a", encoding="utf-8", newline="\n") as writer:
            if not text.endswith("\n"):
                writer.write("\n")
            writer.write(gitignore_block(live_state))
    return "updated: .gitignore (local documents block)"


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
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--dry-run", action="store_true", help="show without writing")
    options = parser.parse_args()

    destination = Path(options.destination).resolve()
    if not options.dry_run and not destination.is_dir():
        destination.mkdir(parents=True, exist_ok=True)
    if not safe_live_state(destination, options.live_state):
        print("error: --live-state must be a relative path inside the folder.", file=sys.stderr)
        return 2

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

        target = destination / chosen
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

    # chronology: the folder exists and the month file has its header
    history = destination / "history" / ("%s.md" % today[:7])
    if not history.exists():
        if not options.dry_run:
            history.parent.mkdir(parents=True, exist_ok=True)
            history.write_text(
                "# History - %s\n\n"
                "> Project chronology: appended at the bottom, never rewritten. The current state\n"
                "> lives in `%s`; the numbers live in `STATE.md`.\n\n"
                "## %s - start\n\n"
                "- QMan-1 installed: AGENTS.md, PROJECT.json, tools/check_memory.py.\n"
                % (name, options.live_state, today),
                encoding="utf-8",
            )
        created.append("history/%s.md" % today[:7])
    else:
        skipped.append("history/%s.md (exists)" % today[:7])

    # hook: only if the folder is already a git repository
    if (destination / ".git").exists():
        if not options.dry_run:
            run("git", "-C", str(destination), "config", "core.hooksPath", "tools/hooks")
            hook_note = "core.hooksPath set to tools/hooks"
        else:
            hook_note = "dry run: core.hooksPath not changed (would be tools/hooks)"
    else:
        hook_note = "not a git repo: once it is one, run git config core.hooksPath tools/hooks"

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
    print("  %s" % hook_note)
    if options.dry_run:
        print("\ndry run: nothing was written.")
    else:
        print(
            "\nNow: fill in %s (three slots), then run python tools/check_memory.py" % agent_name
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
