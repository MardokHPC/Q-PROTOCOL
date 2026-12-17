#!/usr/bin/env python3
# QBench-1
"""QBench-1 - verify benchmark declarations and committed comparison artifacts.

Checks the declaration docs/bench/qbench.json, the raw reports and the comparison artifacts it
names under docs/bench/. The compared reports must share input hash, schema, units and pinned
environment (else exit 2); a threshold violation exits 1; matching artifacts exit 0. It never runs
a benchmark or project code. With --staged it reads the git index (pre-commit hook).

Usage: python tools/checks/qbench.py [--staged]
Exit 0 conforming, 1 regression or violated rule, 2 configuration error or unsupported comparison.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECLARATION = "docs/bench/qbench.json"
BENCH_PREFIX = "docs/bench/"
PROTOCOL = "QBench-1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
DIRECTIONS = ("lower", "higher")
DECL_FIELDS = (
    "id",
    "input_sha256",
    "schema",
    "units",
    "environment",
    "metric",
    "direction",
    "threshold",
    "baseline",
    "candidate",
    "comparison",
)
REPORT_FIELDS = (
    "protocol",
    "benchmark",
    "input_sha256",
    "schema",
    "units",
    "environment",
    "metric",
    "value",
)
COMPARE_FIELDS = (
    "protocol",
    "benchmark",
    "baseline",
    "candidate",
    "input_sha256",
    "schema",
    "units",
    "environment",
    "metric",
    "baseline_value",
    "candidate_value",
    "delta",
    "threshold",
    "direction",
    "verdict",
)
IDENTITY = ("input_sha256", "schema", "units", "environment")


class ConfigError(Exception):
    """Raised when no verdict can be supported (exit 2)."""


class Unsupported(Exception):
    """Raised when the compared reports are not comparable (exit 2)."""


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


def read_declaration(staged):
    text, problem = read_file(DECLARATION, staged)
    if text is None:
        raise ConfigError(
            "%s %s; install QBench-1 or restore the declaration" % (DECLARATION, problem)
        )
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ConfigError("%s is not valid JSON (%s)" % (DECLARATION, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s is not a JSON object" % DECLARATION)
    if data.get("protocol") != PROTOCOL:
        raise ConfigError("%s is not a QBench-1 declaration (missing protocol %s)" % (DECLARATION, PROTOCOL))
    benchmarks = data.get("benchmarks")
    if not isinstance(benchmarks, list):
        raise ConfigError("%s: benchmarks must be a list" % DECLARATION)
    return benchmarks


def require_text(data, field, where):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("%s: %s must be a non-empty string" % (where, field))
    return value


def require_number(data, field, where):
    value = data.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ConfigError("%s: %s must be a finite number" % (where, field))
    return float(value)


def require_hash(data, field, where):
    value = require_text(data, field, where)
    if not HEX64.match(value):
        raise ConfigError("%s: %s must be a lowercase sha256 (64 hex digits)" % (where, field))
    return value


def require_artifact_path(value, field, where):
    if not isinstance(value, str):
        raise ConfigError("%s: %s must be a relative path" % (where, field))
    relative, error = validate_relative(value)
    if error:
        raise ConfigError("%s: %s %r: %s" % (where, field, value, error))
    if not relative.startswith(BENCH_PREFIX):
        raise ConfigError("%s: %s %s must live under %s" % (where, field, relative, BENCH_PREFIX))
    return relative


def load_json(relative, label, staged):
    text, problem = read_file(relative, staged)
    if text is None:
        raise ConfigError("%s %s: %s" % (label, relative, problem))
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ConfigError("%s %s is not valid JSON (%s)" % (label, relative, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s %s is not a JSON object" % (label, relative))
    return data


def validate_declaration(raw, seen, index):
    where = "%s benchmark #%d" % (DECLARATION, index)
    if not isinstance(raw, dict):
        raise ConfigError("%s is not a JSON object" % where)
    for field in DECL_FIELDS:
        if field not in raw:
            raise ConfigError("%s: %s is missing" % (where, field))
    benchmark_id = require_text(raw, "id", where)
    if not ID_RE.match(benchmark_id):
        raise ConfigError("%s: id %r must match lowercase slug [a-z0-9._-]" % (where, benchmark_id))
    where = "%s benchmark %r" % (DECLARATION, benchmark_id)
    if benchmark_id in seen:
        raise ConfigError("%s: duplicate benchmark id" % where)
    seen.add(benchmark_id)
    entry = {
        "id": benchmark_id,
        "input_sha256": require_hash(raw, "input_sha256", where),
        "schema": require_text(raw, "schema", where),
        "units": require_text(raw, "units", where),
        "environment": require_text(raw, "environment", where),
        "metric": require_text(raw, "metric", where),
        "direction": require_text(raw, "direction", where),
        "threshold": require_number(raw, "threshold", where),
    }
    if entry["direction"] not in DIRECTIONS:
        raise ConfigError("%s: direction must be one of: %s" % (where, ", ".join(DIRECTIONS)))
    for field in ("baseline", "candidate", "comparison"):
        entry[field] = require_artifact_path(raw.get(field), field, where)
    if len({entry["baseline"], entry["candidate"], entry["comparison"]}) != 3:
        raise ConfigError("%s: baseline, candidate and comparison must be distinct files" % where)
    if entry["comparison"] == DECLARATION:
        raise ConfigError("%s: comparison must not be the declaration" % where)
    if entry["baseline"] == DECLARATION or entry["candidate"] == DECLARATION:
        raise ConfigError("%s: reports must not be the declaration" % where)
    return entry


def validate_report(data, entry, label, relative):
    where = "%s %s" % (label, relative)
    for field in REPORT_FIELDS:
        if field not in data:
            raise ConfigError("%s: %s is missing" % (where, field))
    if data.get("protocol") != PROTOCOL:
        raise ConfigError("%s: protocol must be %s" % (where, PROTOCOL))
    if require_text(data, "benchmark", where) != entry["id"]:
        raise ConfigError("%s: benchmark must be %r" % (where, entry["id"]))
    check_identity(data, entry, where)
    if require_text(data, "metric", where) != entry["metric"]:
        raise Unsupported(
            "%s: metric %r differs from declared %r"
            % (where, data.get("metric"), entry["metric"])
        )
    return require_number(data, "value", where)


def check_identity(data, entry, where):
    require_hash(data, "input_sha256", where)
    require_text(data, "schema", where)
    require_text(data, "units", where)
    require_text(data, "environment", where)
    for field in IDENTITY:
        if data.get(field) != entry[field]:
            raise Unsupported(
                "%s: %s %r differs from declared %r"
                % (where, field, data.get(field), entry[field])
            )


def check_benchmark(entry, staged):
    baseline = load_json(entry["baseline"], "baseline report", staged)
    candidate = load_json(entry["candidate"], "candidate report", staged)
    baseline_value = validate_report(baseline, entry, "baseline report", entry["baseline"])
    candidate_value = validate_report(candidate, entry, "candidate report", entry["candidate"])
    for field in IDENTITY:
        if baseline.get(field) != candidate.get(field):
            raise Unsupported(
                "benchmark %r: reports disagree on %s (%r vs %r)"
                % (entry["id"], field, baseline.get(field), candidate.get(field))
            )
    comparison = load_json(entry["comparison"], "comparison artifact", staged)
    where = "comparison artifact %s" % entry["comparison"]
    for field in COMPARE_FIELDS:
        if field not in comparison:
            raise ConfigError("%s: %s is missing" % (where, field))
    if comparison.get("protocol") != PROTOCOL:
        raise ConfigError("%s: protocol must be %s" % (where, PROTOCOL))
    if require_text(comparison, "benchmark", where) != entry["id"]:
        raise Unsupported("%s: benchmark %r does not match declaration" % (where, comparison.get("benchmark")))
    check_identity(comparison, entry, where)
    if require_text(comparison, "metric", where) != entry["metric"]:
        raise Unsupported("%s: metric %r differs from declared %r" % (where, comparison.get("metric"), entry["metric"]))

    if entry["direction"] == "lower":
        regression = candidate_value > entry["threshold"]
    else:
        regression = candidate_value < entry["threshold"]
    verdict = "regression" if regression else "pass"
    delta = candidate_value - baseline_value

    failures = []
    if comparison.get("baseline") != entry["baseline"] or comparison.get("candidate") != entry["candidate"]:
        failures.append("%s: report paths do not match the declaration" % where)
    if require_text(comparison, "direction", where) != entry["direction"]:
        failures.append("%s: direction %r differs from declared %r" % (where, comparison.get("direction"), entry["direction"]))
    if require_text(comparison, "verdict", where) not in ("pass", "regression"):
        raise ConfigError("%s: verdict must be pass or regression" % where)
    for field, expected in (
        ("baseline_value", baseline_value),
        ("candidate_value", candidate_value),
        ("delta", delta),
        ("threshold", entry["threshold"]),
    ):
        actual = require_number(comparison, field, where)
        if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9):
            failures.append(
                "%s: %s %r does not match the reports (%r)" % (where, field, actual, expected)
            )
    if comparison.get("verdict") != verdict:
        failures.append(
            "%s: verdict %r does not match the reports (%r)" % (where, comparison.get("verdict"), verdict)
        )
    if regression:
        relation = "exceeds" if entry["direction"] == "lower" else "is below"
        required = "lower is better" if entry["direction"] == "lower" else "higher is better"
        failures.append(
            "benchmark %r: regression: %s %s %s threshold %s (%s)"
            % (
                entry["id"],
                format_value(candidate_value),
                entry["units"],
                relation,
                format_value(entry["threshold"]),
                required,
            )
        )
    return failures


def format_value(value):
    return "%.12g" % value


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="QBench-1 benchmark declaration and gate verifier.")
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
        raw_benchmarks = read_declaration(staged)
        seen = set()
        entries = [
            validate_declaration(raw, seen, index)
            for index, raw in enumerate(raw_benchmarks, 1)
        ]
        failures = []
        for entry in entries:
            failures.extend(check_benchmark(entry, staged))
    except Unsupported as exc:
        print("qbench: verdict unsupported: %s" % exc, file=sys.stderr)
        return 2
    except ConfigError as exc:
        print("qbench: configuration error: %s" % exc, file=sys.stderr)
        return 2

    if failures:
        for line in failures:
            print("FAIL %s" % line)
        print("%d violation(s) in %s." % (len(failures), DECLARATION))
        return 1
    print(
        "qbench consistent: %s declaration verified (%d benchmark(s))."
        % (DECLARATION, len(entries))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
