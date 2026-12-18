"""QBench-1 local check: declaration and local reports under the resolved QBench dir."""

from __future__ import annotations

import json
import math
import re
import sys

from .. import layer
from .. import names
from . import common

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
    pass


class Unsupported(Exception):
    pass


def require_text(data, field, where):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("%s: %s must be a non-empty string" % (where, field))
    return value


def require_number(data, field, where):
    value = data.get(field)
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ConfigError("%s: %s must be a finite number" % (where, field))
    return float(value)


def require_hash(data, field, where):
    value = require_text(data, field, where)
    if not HEX64.match(value):
        raise ConfigError(
            "%s: %s must be a lowercase sha256 (64 hex digits)" % (where, field)
        )
    return value


def require_artifact_path(repo, bench_dir, value, field, where):
    if not isinstance(value, str):
        raise ConfigError("%s: %s must be a relative path" % (where, field))
    relative, error = common.validate_relative(repo.toplevel, value)
    if error:
        raise ConfigError("%s: %s %r: %s" % (where, field, value, error))
    prefix = bench_dir.rstrip("/") + "/"
    if not relative.startswith(prefix):
        raise ConfigError(
            "%s: %s %s must live under %s" % (where, field, relative, bench_dir)
        )
    return relative


def load_local_json(repo, relative, label):
    check_rel, error = common.validate_relative(repo.toplevel, relative)
    if error:
        raise ConfigError("%s %s: %s" % (label, relative, error))
    path = repo.toplevel / check_rel
    if not path.is_file():
        raise ConfigError("%s %s: missing" % (label, relative))
    text = common.read_worktree(path)
    if text is None:
        raise ConfigError("%s %s: cannot read" % (label, relative))
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ConfigError("%s %s is not valid JSON (%s)" % (label, relative, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s %s is not a JSON object" % (label, relative))
    return data


def read_declaration(repo, declaration, bench_dir):
    path = repo.toplevel / declaration
    if not path.is_file():
        raise ConfigError(
            "%s missing; install QBench-1 or restore the declaration" % declaration
        )
    text = common.read_worktree(path)
    if text is None:
        raise ConfigError("%s cannot be read" % declaration)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ConfigError("%s is not valid JSON (%s)" % (declaration, exc))
    if not isinstance(data, dict):
        raise ConfigError("%s is not a JSON object" % declaration)
    if data.get("protocol") != PROTOCOL:
        raise ConfigError(
            "%s is not a QBench-1 declaration (missing protocol %s)"
            % (declaration, PROTOCOL)
        )
    benchmarks = data.get("benchmarks")
    if not isinstance(benchmarks, list):
        raise ConfigError("%s: benchmarks must be a list" % declaration)
    result = []
    seen = set()
    for index, raw in enumerate(benchmarks, 1):
        result.append(
            validate_declaration(repo, declaration, bench_dir, raw, seen, index)
        )
    return result


def validate_declaration(repo, declaration, bench_dir, raw, seen, index):
    where = "%s benchmark #%d" % (declaration, index)
    if not isinstance(raw, dict):
        raise ConfigError("%s is not a JSON object" % where)
    for field in DECL_FIELDS:
        if field not in raw:
            raise ConfigError("%s: %s is missing" % (where, field))
    benchmark_id = require_text(raw, "id", where)
    if not ID_RE.match(benchmark_id):
        raise ConfigError(
            "%s: id %r must match lowercase slug [a-z0-9._-]" % (where, benchmark_id)
        )
    where = "%s benchmark %r" % (declaration, benchmark_id)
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
        raise ConfigError(
            "%s: direction must be one of: %s" % (where, ", ".join(DIRECTIONS))
        )
    for field in ("baseline", "candidate", "comparison"):
        entry[field] = require_artifact_path(
            repo, bench_dir, raw.get(field), field, where
        )
    if len({entry["baseline"], entry["candidate"], entry["comparison"]}) != 3:
        raise ConfigError(
            "%s: baseline, candidate and comparison must be distinct files" % where
        )
    for field in ("baseline", "candidate", "comparison"):
        if entry[field] == declaration:
            raise ConfigError(
                "%s: %s must not be the declaration" % (where, field)
            )
    return entry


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


def check_benchmark(repo, entry, declaration):
    baseline = load_local_json(repo, entry["baseline"], "baseline report")
    candidate = load_local_json(repo, entry["candidate"], "candidate report")
    baseline_value = validate_report(
        baseline, entry, "baseline report", entry["baseline"]
    )
    candidate_value = validate_report(
        candidate, entry, "candidate report", entry["candidate"]
    )
    for field in IDENTITY:
        if baseline.get(field) != candidate.get(field):
            raise Unsupported(
                "benchmark %r: reports disagree on %s (%r vs %r)"
                % (
                    entry["id"],
                    field,
                    baseline.get(field),
                    candidate.get(field),
                )
            )
    comparison = load_local_json(
        repo, entry["comparison"], "comparison artifact"
    )
    where = "comparison artifact %s" % entry["comparison"]
    for field in COMPARE_FIELDS:
        if field not in comparison:
            raise ConfigError("%s: %s is missing" % (where, field))
    if comparison.get("protocol") != PROTOCOL:
        raise ConfigError("%s: protocol must be %s" % (where, PROTOCOL))
    if require_text(comparison, "benchmark", where) != entry["id"]:
        raise Unsupported(
            "%s: benchmark %r does not match declaration"
            % (where, comparison.get("benchmark"))
        )
    check_identity(comparison, entry, where)
    if require_text(comparison, "metric", where) != entry["metric"]:
        raise Unsupported(
            "%s: metric %r differs from declared %r"
            % (where, comparison.get("metric"), entry["metric"])
        )

    if entry["direction"] == "lower":
        regression = candidate_value > entry["threshold"]
    else:
        regression = candidate_value < entry["threshold"]
    verdict = "regression" if regression else "pass"
    delta = candidate_value - baseline_value

    failures = []
    if (
        comparison.get("baseline") != entry["baseline"]
        or comparison.get("candidate") != entry["candidate"]
    ):
        failures.append("%s: report paths do not match the declaration" % where)
    if require_text(comparison, "direction", where) != entry["direction"]:
        failures.append(
            "%s: direction %r differs from declared %r"
            % (where, comparison.get("direction"), entry["direction"])
        )
    for field, expected in (
        ("baseline_value", baseline_value),
        ("candidate_value", candidate_value),
        ("delta", delta),
        ("threshold", entry["threshold"]),
    ):
        actual = require_number(comparison, field, where)
        if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9):
            failures.append(
                "%s: %s %r does not match the reports (%r)"
                % (where, field, actual, expected)
            )
    if require_text(comparison, "verdict", where) != verdict:
        failures.append(
            "%s: verdict %r does not match the reports (%r)"
            % (where, comparison.get("verdict"), verdict)
        )
    if regression:
        relation = "exceeds" if entry["direction"] == "lower" else "is below"
        required = (
            "lower is better" if entry["direction"] == "lower" else "higher is better"
        )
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


def check(repo, staged=False, out=None, refresh=None):
    out = out if out is not None else sys.stdout
    try:
        mapping = layer.load_mapping(repo)
        paths = layer.mapping_paths(mapping)
    except layer.LayerError as exc:
        print("qbench: configuration error: %s" % exc, file=out)
        return 2
    if "bench" not in paths or "bench_dir" not in paths:
        print(
            "qbench: configuration error: QBench is not installed in this layer; run `qp add qbench`",
            file=out,
        )
        return 2
    family = mapping.get("family")
    protocol = mapping.get("protocol")
    if family not in names.FAMILY_PROTOCOLS or protocol != names.FAMILY_PROTOCOLS[family]:
        print(
            "qbench: configuration error: unsupported core (%r, %r)"
            % (family, protocol),
            file=out,
        )
        return 2
    if names.FAMILY_PROTOCOLS[family] not in names.EXTENSION_CORES["qbench"]:
        print(
            "qbench: configuration error: QBench is not supported on %s" % family,
            file=out,
        )
        return 2
    declaration = paths["bench"]
    bench_dir = paths["bench_dir"]
    try:
        entries = read_declaration(repo, declaration, bench_dir)
        failures = []
        for entry in entries:
            failures.extend(check_benchmark(repo, entry, declaration))
    except Unsupported as exc:
        print("qbench: verdict unsupported: %s" % exc, file=out)
        return 2
    except ConfigError as exc:
        print("qbench: configuration error: %s" % exc, file=out)
        return 2

    if failures:
        for line in failures:
            print("FAIL %s" % line, file=out)
        print("%d violation(s) in %s." % (len(failures), declaration), file=out)
        return 1
    print(
        "qbench consistent: %s declaration verified (%d benchmark(s))."
        % (declaration, len(entries)),
        file=out,
    )
    return 0
