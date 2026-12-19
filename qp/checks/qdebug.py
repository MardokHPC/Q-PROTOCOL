"""QDebug-1 check: defect registry QBUGS.md against its pointed evidence."""

from __future__ import annotations

import re
import sys

from .. import gitops
from .. import layer
from .. import names
from . import common

PROTOCOL = "QDebug-1"
MARKER = "<!-- QDebug-1 -->"
HEADER = ["id", "symptom", "status", "reproduction", "evidence", "regression", "date"]
STATUSES = ("open", "reproduced", "closed")
ID_RE = re.compile(r"^B-\d{2,}$")
PLACEHOLDERS = common.PLACEHOLDERS


class ConfigError(Exception):
    pass


def usable_line(line):
    stripped = line.strip()
    if not stripped:
        return False, "empty line"
    if stripped.startswith("#"):
        return False, "heading line"
    if set(stripped) <= set("-: ") and "-" in stripped:
        return False, "separator line"
    return True, ""


def resolve_pointer(repo, value, label, staged):
    raw = value.strip()
    if not raw or raw in PLACEHOLDERS:
        return False, "%s is empty" % label
    path_part = raw
    line_part = None
    if ":" in raw:
        base, tail = raw.rsplit(":", 1)
        if tail.isdigit():
            path_part, line_part = base, tail
    relative, error = common.validate_relative(repo.toplevel, path_part)
    if error:
        return False, "%s %s: %s" % (label, path_part, error)
    if staged:
        text = gitops.read_index_file(repo, relative)
        if text is None:
            return False, "%s %s: missing from the staged index" % (label, relative)
    else:
        text = common.read_worktree(repo.toplevel / relative)
        if text is None:
            return False, "%s %s: missing" % (label, relative)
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
            return False, "%s %s:%d points to a %s" % (
                label,
                relative,
                wanted,
                why,
            )
    elif not any(usable_line(line)[0] for line in lines):
        return False, "%s %s has no usable line" % (label, relative)
    return True, ""


def check(repo, staged=False, out=None, refresh=None):
    out = out if out is not None else sys.stdout
    try:
        mapping = layer.load_mapping(repo)
        paths = layer.mapping_paths(mapping)
    except layer.LayerError as exc:
        print("qdebug: configuration error: %s" % exc, file=out)
        return 2
    if "bugs" not in paths:
        print(
            "qdebug: configuration error: QDebug is not installed in this layer; run `qp add qdebug`",
            file=out,
        )
        return 2
    family = mapping.get("family")
    protocol = mapping.get("protocol")
    if family not in names.FAMILY_PROTOCOLS or protocol != names.FAMILY_PROTOCOLS[family]:
        print(
            "qdebug: configuration error: unsupported core (%r, %r)"
            % (family, protocol),
            file=out,
        )
        return 2
    registry = paths["bugs"]
    registry_path = repo.toplevel / registry
    try:
        if not registry_path.is_file():
            raise ConfigError(
                "%s missing; install QDebug-1 or restore the registry" % registry
            )
        registry_text = common.read_worktree(registry_path)
        if registry_text is None:
            raise ConfigError("%s cannot be read" % registry)
        header_lines = [
            line.strip() for line in registry_text.splitlines()[:10]
        ]
        if MARKER not in header_lines:
            raise ConfigError(
                "%s is not a QDebug-1 registry (missing marker %s in the header)"
                % (registry, MARKER)
            )
        matches = common.match_tables(registry_text, HEADER)
        if len(matches) > 1:
            raise ConfigError(
                "%s has multiple tables with the expected header" % registry
            )
        if not matches:
            raise ConfigError(
                "%s has no table with header: | %s |"
                % (registry, " | ".join(HEADER))
            )
        rows = matches[0]
    except ConfigError as exc:
        print("qdebug: configuration error: %s" % exc, file=out)
        return 2

    failures = []
    seen_ids = {}
    for number, row_cells in rows:
        where = "%s:%d" % (registry, number)
        if len(row_cells) != len(HEADER):
            failures.append(
                "%s: expected %d cells, found %d"
                % (where, len(HEADER), len(row_cells))
            )
            continue
        values = dict(zip(HEADER, row_cells))
        for field in HEADER:
            if not values[field]:
                failures.append("%s: %s is empty" % (where, field))
        bug_id = values["id"]
        if bug_id:
            if not ID_RE.match(bug_id):
                failures.append(
                    "%s: id %r must match B-xx (two or more digits)"
                    % (where, bug_id)
                )
            else:
                numeric = int(bug_id.split("-", 1)[1])
                if numeric in seen_ids:
                    failures.append(
                        "%s: duplicate id %s (first at %s)"
                        % (where, bug_id, seen_ids[numeric])
                    )
                else:
                    seen_ids[numeric] = where
        symptom = values["symptom"]
        if symptom and symptom in PLACEHOLDERS:
            failures.append("%s: symptom cannot be a placeholder" % where)
        status = values["status"]
        if status and status not in STATUSES:
            failures.append(
                "%s: status %r must be one of: %s"
                % (where, status, ", ".join(STATUSES))
            )
        date = values["date"]
        if date and not common.iso_date(date):
            failures.append(
                "%s: date %r must be a valid ISO date (YYYY-MM-DD)"
                % (where, date)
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
                        "%s: status %s requires evidence (path[:line])"
                        % (where, status)
                    )
            if status == "closed":
                if not regression or regression in PLACEHOLDERS:
                    failures.append(
                        "%s: status closed requires a regression test (path[:line])"
                        % where
                    )
            if evidence and evidence not in PLACEHOLDERS:
                ok, why = resolve_pointer(repo, evidence, "evidence", staged)
                if not ok:
                    failures.append("%s: %s" % (where, why))
            if regression and regression not in PLACEHOLDERS:
                ok, why = resolve_pointer(repo, regression, "regression", staged)
                if not ok:
                    failures.append("%s: %s" % (where, why))

    if failures:
        for line in failures:
            print("FAIL %s" % line, file=out)
        print("%d violation(s) in %s." % (len(failures), registry), file=out)
        return 1
    print(
        "qdebug consistent: %s registry verified (%d row(s))."
        % (registry, len(rows)),
        file=out,
    )
    return 0
