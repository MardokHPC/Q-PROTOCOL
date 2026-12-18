#!/usr/bin/env python3
# QDebug-1
"""QDebug-1 - verify the defect registry BUGS.md against its pointed evidence.

Checks only the registry skeleton and its references: IDs, statuses, dates, required fields for
open/reproduced/closed and pointer resolution. With --staged it reads the git index instead of the
working tree (pre-commit hook).

Usage: python tools/checks/qdebug.py [--staged]
Exit 0 valid, 1 rule violated, 2 configuration error or verdict that cannot be supported.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = "BUGS.md"
MARKER = "<!-- QDebug-1 -->"
HEADER = ["id", "symptom", "status", "reproduction", "evidence", "regression", "date"]
STATUSES = ("open", "reproduced", "closed")
ID_RE = re.compile(r"^B-\d{2,}$")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEPARATOR = re.compile(r"^:?-{3,}:?$")
PLACEHOLDERS = {"—", "-"}
POINTER = re.compile(r"^(.*?)(?::(\d+))?$")


class ConfigError(Exception):
    """Raised when no verdict can be supported (exit 2)."""


def git(*args):
    try:
        completed = subprocess.run(
            ("git", "-C", str(ROOT)) + args,
            capture_output=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, b"", str(exc).encode()
    return completed.returncode, completed.stdout, completed.stderr


def ensure_staged_repo():
    code, out, _err = git("rev-parse", "--is-inside-work-tree")
    if code != 0 or out.decode("utf-8", errors="replace").strip() != "true":
        raise ConfigError("--staged requires a git repository")
    code, out, _err = git("rev-parse", "--show-toplevel")
    if code != 0 or not out.strip():
        raise ConfigError("--staged cannot find the repository root")
    top = Path(out.decode("utf-8", errors="replace").strip())
    try:
        top_resolved = top.resolve()
    except OSError:
        raise ConfigError("--staged cannot resolve the repository root")
    if top_resolved != ROOT.resolve():
        raise ConfigError("--staged must run at the repository root")


def iso_date(value):
    if not isinstance(value, str) or not ISO.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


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


def validate_relative(value):
    if not isinstance(value, str) or not value or not value.strip():
        return None, "path is empty"
    if value != value.strip():
        return None, "path has leading or trailing whitespace"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None, "path contains control characters"
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", value):
        return None, "path is absolute or rooted"
    raw_parts = re.split(r"[\\/]", value)
    if any(part == ".." for part in raw_parts):
        return None, "path contains .."
    parts = [part for part in raw_parts if part not in ("", ".")]
    if not parts:
        return None, "path is empty"
    if parts[0].lower() == ".git":
        return None, "path must not start with .git"
    for part in parts:
        if part.endswith(".") or part.endswith(" "):
            return None, "path has a component ending with a dot or space"
    rel = "/".join(parts)
    try:
        root = ROOT.resolve()
        candidate = (ROOT / Path(*parts)).resolve()
        candidate.relative_to(root)
    except (OSError, ValueError):
        return None, "path escapes the repository root"
    current = ROOT
    for part in parts:
        current = current / part
        try:
            if (current.exists() or current.is_symlink()) and is_reparse(current):
                return None, "path goes through a link or junction"
        except OSError:
            return None, "path cannot be inspected"
    if candidate.exists() and candidate.is_file():
        try:
            if os.stat(candidate).st_nlink > 1:
                return None, "path is a hardlinked file"
        except OSError:
            return None, "path cannot be inspected"
    return rel, None


def read_file(relative, staged):
    if staged:
        code, out, _err = git("--literal-pathspecs", "ls-files", "-s", "--", relative)
        entry = out.decode("utf-8", errors="replace").strip() if code == 0 else ""
        if not entry:
            return None, "missing from the staged index"
        mode = entry.split(" ", 1)[0]
        if mode not in ("100644", "100755"):
            return None, "not a regular file in the staged index"
        code, out, _err = git("show", ":" + relative)
        if code != 0:
            return None, "missing from the staged index"
        return out.decode("utf-8", errors="replace").lstrip("\ufeff"), None
    path = ROOT / relative
    try:
        if not path.is_file():
            return None, "missing"
        return path.read_bytes().decode("utf-8-sig", errors="replace"), None
    except OSError as exc:
        return None, "cannot read: %s" % exc


def usable_line(line):
    stripped = line.strip()
    if not stripped:
        return False, "empty line"
    if stripped.startswith("#"):
        return False, "heading line"
    if set(stripped) <= set("-: ") and "-" in stripped:
        return False, "separator line"
    return True, ""


def resolve_pointer(value, label, staged):
    raw = value.strip()
    if not raw or raw in PLACEHOLDERS:
        return False, "%s is empty" % label
    match = POINTER.match(raw)
    if not match:
        return False, "%s must be path[:line]" % label
    path_part = match.group(1).strip()
    line_part = match.group(2)
    relative, error = validate_relative(path_part)
    if error:
        return False, "%s %s: %s" % (label, path_part, error)
    text, problem = read_file(relative, staged)
    if text is None:
        return False, "%s %s: %s" % (label, relative, problem)
    lines = text.splitlines()
    if line_part is not None:
        wanted = int(line_part)
        if wanted < 1 or wanted > len(lines):
            return False, "%s %s:%d is out of range (%d lines)" % (
                label,
                relative,
                wanted,
                len(lines),
            )
        ok, why = usable_line(lines[wanted - 1])
        if not ok:
            return False, "%s %s:%d points to a %s" % (label, relative, wanted, why)
    elif not any(usable_line(line)[0] for line in lines):
        return False, "%s %s has no usable line" % (label, relative)
    return True, ""


def cells(line):
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def normalized_header(values):
    return [" ".join(cell.lower().split()) for cell in values]


def find_table(text):
    blocks = []
    current = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("|"):
            current.append((number, stripped))
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    expected = normalized_header(HEADER)
    matches = []
    for block in blocks:
        if len(block) < 2:
            continue
        header = normalized_header(cells(block[0][1]))
        separator = cells(block[1][1])
        if (
            header == expected
            and len(separator) == len(HEADER)
            and all(SEPARATOR.match(item) for item in separator)
        ):
            data = []
            for number, stripped in block[2:]:
                row_cells = cells(stripped)
                if row_cells and all(SEPARATOR.match(item) for item in row_cells):
                    continue
                data.append((number, row_cells))
            matches.append(data)
    if len(matches) > 1:
        raise ConfigError("%s has multiple tables with the expected header" % REGISTRY)
    if not matches:
        raise ConfigError("%s has no table with header: | %s |" % (REGISTRY, " | ".join(HEADER)))
    return matches[0]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="QDebug-1 defect registry verifier.")
    parser.add_argument(
        "--staged",
        action="store_true",
        help="verify the git index instead of the working tree",
    )
    options = parser.parse_args()
    staged = options.staged

    try:
        if staged:
            ensure_staged_repo()
        registry_text, problem = read_file(REGISTRY, staged)
        if registry_text is None:
            raise ConfigError(
                "%s %s; install QDebug-1 or restore the registry" % (REGISTRY, problem)
            )
        header_lines = [line.strip() for line in registry_text.splitlines()[:10]]
        if MARKER not in header_lines:
            raise ConfigError(
                "%s is not a QDebug-1 registry (missing %s in the header)" % (REGISTRY, MARKER)
            )
        rows = find_table(registry_text)
    except ConfigError as exc:
        print("qdebug: configuration error: %s" % exc, file=sys.stderr)
        return 2

    failures = []
    seen_ids = {}
    for number, row_cells in rows:
        where = "%s:%d" % (REGISTRY, number)
        if len(row_cells) != len(HEADER):
            failures.append(
                "%s: expected %d cells, found %d" % (where, len(HEADER), len(row_cells))
            )
            continue
        values = dict(zip(HEADER, row_cells))
        for field in HEADER:
            if not values[field]:
                failures.append("%s: %s is empty" % (where, field))
        bug_id = values["id"]
        if bug_id:
            if not ID_RE.match(bug_id):
                failures.append("%s: id %r must match B-xx (two or more digits)" % (where, bug_id))
            else:
                numeric = int(bug_id.split("-", 1)[1])
                if numeric in seen_ids:
                    failures.append(
                        "%s: duplicate id %s (first at %s)" % (where, bug_id, seen_ids[numeric])
                    )
                else:
                    seen_ids[numeric] = where
        symptom = values["symptom"]
        if symptom and symptom in PLACEHOLDERS:
            failures.append("%s: symptom cannot be a placeholder" % where)
        status = values["status"]
        if status and status not in STATUSES:
            failures.append(
                "%s: status %r must be one of: %s" % (where, status, ", ".join(STATUSES))
            )
        date = values["date"]
        if date and not iso_date(date):
            failures.append(
                "%s: date %r must be a valid ISO date (YYYY-MM-DD)" % (where, date)
            )
        reproduction = values["reproduction"]
        evidence = values["evidence"]
        regression = values["regression"]
        if status in STATUSES:
            if status in ("reproduced", "closed"):
                if not reproduction or reproduction in PLACEHOLDERS:
                    failures.append(
                        "%s: status %s requires a reproduction (command or pointer)"
                        % (where, status)
                    )
                if not evidence or evidence in PLACEHOLDERS:
                    failures.append(
                        "%s: status %s requires evidence (path[:line])" % (where, status)
                    )
            if status == "closed":
                if not regression or regression in PLACEHOLDERS:
                    failures.append(
                        "%s: status closed requires a regression test (path[:line])" % where
                    )
            if evidence and evidence not in PLACEHOLDERS:
                ok, why = resolve_pointer(evidence, "evidence", staged)
                if not ok:
                    failures.append("%s: %s" % (where, why))
            if regression and regression not in PLACEHOLDERS:
                ok, why = resolve_pointer(regression, "regression", staged)
                if not ok:
                    failures.append("%s: %s" % (where, why))

    if failures:
        for line in failures:
            print("FAIL %s" % line)
        print("%d violation(s) in %s." % (len(failures), REGISTRY))
        return 1
    print("qdebug consistent: %s registry verified (%d row(s))." % (REGISTRY, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
