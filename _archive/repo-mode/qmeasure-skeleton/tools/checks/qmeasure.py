#!/usr/bin/env python3
# QMeasure-1
"""QMeasure-1 - verify measurement provenance rows in STATE.md.

Checks the fixed STATE.md table (what, value, date, source, configuration), the configuration and
command declarations in QMEASURE.json, and the SHA-256 hashes of raw artifacts under docs/bench/.
With --staged it reads the git index instead of the working tree (pre-commit hook).

Usage: python tools/checks/qmeasure.py [--staged]
Exit 0 valid (or STATE.md absent), 1 rule violated, 2 configuration error.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = "STATE.md"
CONFIG = "QMEASURE.json"
PROTOCOL = "QMeasure-1"
HEADER = ["what", "value", "date", "source", "configuration"]
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEPARATOR = re.compile(r"^:?-{3,}:?$")
PLACEHOLDERS = {"—", "-"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
ARTIFACT = re.compile(r"^(.*)#sha256=([0-9a-fA-F]{64})$")
COMMAND_PREFIX = "cmd:"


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


def read_bytes(relative, staged):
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
        return out, None
    path = ROOT / relative
    try:
        if not path.is_file():
            return None, "missing"
        return path.read_bytes(), None
    except OSError as exc:
        return None, "cannot read: %s" % exc


def load_config(staged):
    text, problem = read_file(CONFIG, staged)
    if text is None:
        raise ConfigError(
            "%s %s; install QMeasure-1 or restore the configuration" % (CONFIG, problem)
        )
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ConfigError("%s is not valid JSON (%s)" % (CONFIG, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s is not a JSON object" % CONFIG)
    if data.get("protocol") != PROTOCOL:
        raise ConfigError(
            "%s is not a QMeasure-1 file (missing protocol %s)" % (CONFIG, PROTOCOL)
        )
    cleaned = {}
    for section in ("configurations", "commands"):
        mapping = data.get(section)
        if not isinstance(mapping, dict):
            raise ConfigError("%s: %s must be an object" % (CONFIG, section))
        entries = {}
        for key, value in mapping.items():
            if not isinstance(key, str) or not ID_RE.match(key):
                raise ConfigError(
                    "%s: %s identifier %r must match [A-Za-z0-9][A-Za-z0-9._-]*"
                    % (CONFIG, section, key)
                )
            if not isinstance(value, str) or not value.strip() or value.strip() in PLACEHOLDERS:
                raise ConfigError("%s: %s %r has no definition" % (CONFIG, section, key))
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
                raise ConfigError(
                    "%s: %s %r contains control characters" % (CONFIG, section, key)
                )
            entries[key] = value.strip()
        cleaned[section] = entries
    return cleaned["configurations"], cleaned["commands"]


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
        raise ConfigError("%s has multiple tables with the expected header" % STATE)
    if not matches:
        return None
    return matches[0]


def check_source(source, commands, staged):
    if source.startswith(COMMAND_PREFIX):
        command_id = source[len(COMMAND_PREFIX):].strip()
        if not command_id:
            return "source command id is empty"
        if not ID_RE.match(command_id):
            return "source command id %r is malformed" % command_id
        if command_id not in commands:
            return "source command %r is not declared in %s" % (command_id, CONFIG)
        return None
    match = ARTIFACT.match(source)
    if not match:
        return "source %r must be docs/bench/<file>#sha256=<64 hex> or cmd:<id>" % source
    artifact_path = match.group(1)
    expected_hash = match.group(2).lower()
    relative, error = validate_relative(artifact_path)
    if error:
        return "source %s: %s" % (artifact_path, error)
    parts = relative.split("/")
    if len(parts) < 3 or parts[0] != "docs" or parts[1] != "bench":
        return "source %s is not a raw artifact under docs/bench/" % relative
    data, problem = read_bytes(relative, staged)
    if data is None:
        return "source %s: %s" % (relative, problem)
    if not data:
        return "source %s is empty" % relative
    if hashlib.sha256(data).hexdigest() != expected_hash:
        return "source %s sha256 differs from the cited hash" % relative
    return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="QMeasure-1 measurement provenance verifier.")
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
        configurations, commands = load_config(staged)
        state_text, problem = read_file(STATE, staged)
        if state_text is None:
            if problem in ("missing", "missing from the staged index"):
                print(
                    "qmeasure consistent: STATE.md is absent; no measurement rows to verify."
                )
                return 0
            raise ConfigError("%s %s" % (STATE, problem))
        rows = find_table(state_text)
    except ConfigError as exc:
        print("qmeasure: configuration error: %s" % exc, file=sys.stderr)
        return 2

    if rows is None:
        print(
            "FAIL %s has no table with header: | %s |" % (STATE, " | ".join(HEADER))
        )
        print("1 violation(s) in %s." % STATE)
        return 1
    if not rows:
        print("FAIL %s QMeasure table has no data rows" % STATE)
        print("1 violation(s) in %s." % STATE)
        return 1

    failures = []
    config_failures = []
    for number, row_cells in rows:
        where = "%s:%d" % (STATE, number)
        if len(row_cells) != len(HEADER):
            failures.append(
                "%s: expected %d cells, found %d" % (where, len(HEADER), len(row_cells))
            )
            continue
        values = dict(zip(HEADER, row_cells))
        what = values["what"]
        value = values["value"]
        date = values["date"]
        source = values["source"]
        configuration = values["configuration"]

        if not what or what in PLACEHOLDERS:
            failures.append("%s: what is empty or a placeholder" % where)
        if not value or value in PLACEHOLDERS:
            failures.append("%s: value is empty or a placeholder" % where)
        elif not re.search(r"\d", value):
            failures.append("%s: value %r must contain a digit" % (where, value))
        if not date:
            failures.append("%s: date is empty" % where)
        elif not iso_date(date):
            failures.append("%s: date %r must be a valid ISO date (YYYY-MM-DD)" % (where, date))

        if not configuration or configuration in PLACEHOLDERS:
            config_failures.append("%s: configuration is missing" % where)
        elif configuration not in configurations:
            config_failures.append(
                "%s: configuration %r is not defined in %s"
                % (where, configuration, CONFIG)
            )

        if not source or source in PLACEHOLDERS:
            failures.append("%s: source is empty or a placeholder" % where)
        else:
            reason = check_source(source, commands, staged)
            if reason:
                failures.append("%s: %s" % (where, reason))

    for line in failures:
        print("FAIL %s" % line)
    if failures:
        print("%d violation(s) in %s." % (len(failures), STATE))
    for line in config_failures:
        print("qmeasure: configuration error: %s" % line, file=sys.stderr)
    if config_failures:
        return 2
    if failures:
        return 1
    print("qmeasure consistent: %s verified (%d row(s))." % (STATE, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
