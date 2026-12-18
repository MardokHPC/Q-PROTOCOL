#!/usr/bin/env python3
"""QMeasure-1 - install the measurement-provenance extension in a project with a memory core.

Additive: creates only its own files (QMEASURE.json and tools/checks/qmeasure.py) and never writes
AGENTS.md, HANDOFF.md, PROJECT.json, STATE.md, tools/check_memory.py or tools/hooks/pre-commit. The
project must already have a QBoy-1 (QDev) or QMan-1 (QHPC) memory core whose pre-commit hook runs
tools/checks/*.py. Qdinger-1 is out of scope and refused. Existing QMeasure-1 files are skipped
unless --force; foreign files are never overwritten.

Usage:
    python install.py <folder> [--name NAME] [--force] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKELETON = HERE / "skeleton"
PROTOCOL = "QMeasure-1"
MARKER_HASH = "# QMeasure-1"
SUPPORTED_CORE = {"QBoy-1", "QMan-1"}
KNOWN_CORE = {"QBoy-1", "QMan-1", "Qdinger-1"}
FILES = [("QMEASURE.json", "json"), ("tools/checks/qmeasure.py", "script")]


class ContainmentError(Exception):
    """Raised when a write would leave the destination or follow a link/hardlink."""


def is_reparse(path):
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
    parts = [part for part in str(relative).replace("\\", "/").split("/") if part not in ("", ".")]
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


def file_owned(path, kind):
    if not path.is_file():
        return False
    try:
        text = path.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError:
        return False
    if kind == "json":
        try:
            data = json.loads(text)
        except ValueError:
            return False
        return isinstance(data, dict) and data.get("protocol") == PROTOCOL
    header = [line.strip() for line in text.splitlines()[:15]]
    return MARKER_HASH in header


def read_project(destination):
    project_path = destination / "PROJECT.json"
    safe_target(destination, "PROJECT.json", check_hardlink=True)
    if not project_path.is_file():
        return None, "PROJECT.json is missing"
    try:
        data = json.loads(project_path.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError) as exc:
        return None, "PROJECT.json cannot be read (%s)" % exc
    if not isinstance(data, dict):
        return None, "PROJECT.json is not a JSON object"
    if data.get("protocol") not in KNOWN_CORE:
        return None, "PROJECT.json declares protocol %r, not a supported memory core" % data.get("protocol")
    return data, None


def run_git(destination, *arguments):
    try:
        completed = subprocess.run(
            ("git", "-C", str(destination)) + arguments,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description="Install the QMeasure-1 extension in a project.")
    parser.add_argument("folder", nargs="?", default=".", help="project folder with a memory core")
    parser.add_argument(
        "--name",
        help="project name (accepted for symmetry; PROJECT.json owns the project name)",
    )
    parser.add_argument("--force", action="store_true", help="overwrite existing QMeasure-1 files")
    parser.add_argument("--dry-run", action="store_true", help="show without writing")
    options = parser.parse_args()

    destination = Path(options.folder).resolve()
    if destination.exists() and not destination.is_dir():
        print("error: %s exists but is not a folder." % destination, file=sys.stderr)
        return 2
    if not destination.is_dir():
        print(
            "refused: %s does not exist; install a memory core first." % destination,
            file=sys.stderr,
        )
        return 2

    data, error = read_project(destination)
    if error:
        print(
            "refused: %s. QMeasure is an extension: install QBoy or QMan first."
            % error,
            file=sys.stderr,
        )
        return 2
    core_protocol = data.get("protocol")
    if core_protocol not in SUPPORTED_CORE:
        if core_protocol == "Qdinger-1":
            print(
                "refused: QMeasure-1 targets QDev (QBoy-1) and QHPC (QMan-1) only; "
                "Qdinger-1 already validates its own STATE.md rows.",
                file=sys.stderr,
            )
        else:
            print(
                "refused: protocol %r is not supported by QMeasure-1 (use QBoy-1 or QMan-1)."
                % core_protocol,
                file=sys.stderr,
            )
        return 2

    check_memory = destination / "tools" / "check_memory.py"
    hook = destination / "tools" / "hooks" / "pre-commit"
    safe_target(destination, "tools/check_memory.py", check_hardlink=True)
    safe_target(destination, "tools/hooks/pre-commit", check_hardlink=True)
    if not check_memory.is_file():
        print(
            "refused: tools/check_memory.py is missing; the memory core is incomplete.",
            file=sys.stderr,
        )
        return 2
    if not hook.is_file():
        print(
            "refused: tools/hooks/pre-commit is missing; the memory core is incomplete.",
            file=sys.stderr,
        )
        return 2
    try:
        hook_text = hook.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as exc:
        print("refused: cannot read tools/hooks/pre-commit (%s)." % exc, file=sys.stderr)
        return 2
    if "tools/checks" not in hook_text:
        print(
            "refused: the core pre-commit hook does not run tools/checks/*.py.",
            file=sys.stderr,
        )
        print(
            "  Update the memory core tools first: python <path-to-core>/install.py . --update-tools",
            file=sys.stderr,
        )
        return 2

    if options.name is not None and not options.name.strip():
        print("error: --name cannot be empty.", file=sys.stderr)
        return 2

    actions = []
    for relative, kind in FILES:
        target = safe_target(destination, relative, check_hardlink=True)
        source = SKELETON / relative
        if not source.is_file():
            print("error: skeleton %s is missing." % relative, file=sys.stderr)
            return 2
        if target.exists():
            if not file_owned(target, kind):
                print(
                    "refused: %s exists and is not a QMeasure-1 file; nothing written." % relative,
                    file=sys.stderr,
                )
                return 2
            if not options.force:
                actions.append((relative, target, source, kind, "skip"))
                continue
        actions.append((relative, target, source, kind, "write"))

    for relative, target, source, kind, action in actions:
        if action != "write":
            continue
        if not options.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            text = source.read_bytes().decode("utf-8-sig")
            with target.open("w", encoding="utf-8", newline="\n") as writer:
                writer.write(text)

    print("QMeasure-1 -> %s" % destination)
    print("  core: %s" % core_protocol)
    for relative, target, source, kind, action in actions:
        if action == "skip":
            print("  skipped: %s (exists)" % relative)
        else:
            print("  created: %s" % relative)
    if options.dry_run:
        print("\ndry run: nothing was written.")
        return 0

    top = run_git(destination, "rev-parse", "--show-toplevel")
    if top and Path(top).resolve() == destination:
        hooks_path = run_git(destination, "config", "--get", "core.hooksPath") or ""
        if hooks_path.strip() != "tools/hooks":
            print(
                "  warning: core.hooksPath is %r; set it to tools/hooks so the hook runs the extension"
                % hooks_path.strip()
            )
    print(
        "\nNow: define configurations and commands in QMEASURE.json, then run "
        "python tools/checks/qmeasure.py"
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
