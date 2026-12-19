"""Shared helpers for qp built-in checks."""

from __future__ import annotations

import datetime
import os
import re
import stat

SEPARATOR = re.compile(r"^:?-{3,}:?$")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLACEHOLDERS = {"—", "-"}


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


def validate_relative(root, value):
    """Validate a relative path inside root; return (rel, error)."""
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
        base = root.resolve()
        candidate = (root / _join_parts(parts)).resolve()
        candidate.relative_to(base)
    except (OSError, ValueError):
        return None, "path escapes the repository root"
    current = root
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


def _join_parts(parts):
    from pathlib import Path

    return Path(*parts)


def iso_date(value):
    if not isinstance(value, str) or not ISO.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def cells(line):
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def normalized_header(values):
    return [" ".join(cell.lower().split()) for cell in values]


def match_tables(text, header):
    """Return a list of matching tables; each table is [(line_number, cells)]."""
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
    expected = normalized_header(header)
    matches = []
    for block in blocks:
        if len(block) < 2:
            continue
        block_header = normalized_header(cells(block[0][1]))
        separator = cells(block[1][1])
        if (
            block_header == expected
            and len(separator) == len(header)
            and all(SEPARATOR.match(item) for item in separator)
        ):
            data = []
            for number, stripped in block[2:]:
                row_cells = cells(stripped)
                if row_cells and all(SEPARATOR.match(item) for item in row_cells):
                    continue
                data.append((number, row_cells))
            matches.append(data)
    return matches


def read_worktree(path):
    try:
        if not path.is_file():
            return None
        return path.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError:
        return None
