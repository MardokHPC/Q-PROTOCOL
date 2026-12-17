#!/usr/bin/env python3
# Qdinger-1
"""Qdinger-1 - verify that the memory declared in PROJECT.json matches the registries.

Checks only the skeleton and its references: PROJECT.json, declared files, CLAIMS.md,
NEGATIVES.md, PROBES.md, STATE.md schema, pointers, states and git membership.
With --staged it reads the git index instead of the working tree (pre-commit hook).

Usage: python tools/check_memory.py [--staged]
Exit 0 if no FAIL (WARN does not block), 1 otherwise.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL = "Qdinger-1"

CLAIMS_NAME = "CLAIMS.md"
NEGATIVES_NAME = "NEGATIVES.md"
PROBES_NAME = "PROBES.md"
STATE_NAME = "STATE.md"

CLAIMS_HEADER = ["id", "claim", "status", "date", "source", "notes"]
NEGATIVES_HEADER = ["id", "what died", "evidence", "why it died", "date"]
PROBES_HEADER = ["id", "question", "claim", "gate", "kill", "budget", "status", "outcome"]
STATE_HEADER = ["what", "value", "date", "source", "configuration"]

CLAIM_STATUSES = ("open", "conditional", "numerical-evidence", "proved", "refuted")
PROBE_STATUSES = ("planned", "in-progress", "passed", "killed", "withdrawn")
AGENT_FILES = {"AGENTS.md", "QDINGER.md"}

ID_PATTERNS = {
    "C": re.compile(r"^C-\d+$"),
    "N": re.compile(r"^N-\d+$"),
    "P": re.compile(r"^P-\d+$"),
}
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEPARATOR = re.compile(r"^:?-{3,}:?$")
PLACEHOLDERS = {"—", "-"}
EXT_RE = re.compile(
    r"^(?:arxiv:\d{4}\.\d{4,5}(?:v\d+)?|doi:10\.\d{4,}/\S+|https?://\S+)$",
    re.IGNORECASE,
)
REF_NC = re.compile(r"(?<![A-Za-z0-9-])([NC])-(\d+)(?![0-9])")
REF_N = re.compile(r"(?<![A-Za-z0-9-])N-\d+(?![0-9])")

RESERVED_NAMES = {
    "project.json",
    "claims.md",
    "negatives.md",
    "probes.md",
    "state.md",
    ".gitignore",
    ".gitattributes",
    "agents.md",
    "qdinger.md",
    "masterhandoff.md",
}
RESERVED_DIRS = {"tools", "history"}
REGISTRY_FILES = {"project.json", "claims.md", "negatives.md", "probes.md"}

rows = []  # (name, expected, found, status: OK | WARN | FAIL)


def record(name, expected, found, ok, level="FAIL"):
    status = "OK" if ok else level
    rows.append((str(name), str(expected), str(found), status))


def iso_date(value):
    if not isinstance(value, str) or not ISO.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def canonical_id(value, letter):
    if not isinstance(value, str) or value != value.strip():
        return None
    pattern = ID_PATTERNS.get(letter)
    if not pattern or not pattern.match(value):
        return None
    number = value.split("-", 1)[1]
    if not number.isdecimal():
        return None
    return "%s-%d" % (letter, int(number))


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _norm_header(cells):
    return [" ".join(c.lower().split()) for c in cells]


def read_table(text, expected):
    """Return (rows, error). rows = list of (line_number, cells)."""
    blocks = []
    current = []
    for number, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("|"):
            current.append((number, s))
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    expected_norm = _norm_header(expected)
    matches = []
    for block in blocks:
        if len(block) < 2:
            continue
        header = _norm_header(_cells(block[0][1]))
        separator = _cells(block[1][1])
        if (
            header == expected_norm
            and len(separator) == len(expected)
            and all(SEPARATOR.match(c) for c in separator)
        ):
            data = []
            for number, s in block[2:]:
                cells = _cells(s)
                if cells and all(SEPARATOR.match(c) for c in cells):
                    continue
                data.append((number, cells))
            matches.append(data)
    if len(matches) > 1:
        return None, "multiple tables with expected header"
    if not matches:
        return None, "table with expected header not found"
    return matches[0], None


def tokenize(cell):
    cell = cell.strip()
    if not cell:
        return []
    return [t.strip() for t in cell.split(";") if t.strip()]


def is_placeholder(token):
    return token in PLACEHOLDERS


def is_heading(line):
    return line.strip().startswith("#")


def is_separator_line(line):
    cells = _cells(line)
    return bool(cells) and all(SEPARATOR.match(c) for c in cells)


def usable_line(line):
    s = line.strip()
    if not s:
        return False, "empty line"
    if s.startswith("#"):
        return False, "heading line"
    if "|" in s:
        cells = _cells(s)
        if all(c == "" for c in cells):
            return False, "empty table row"
        if all(SEPARATOR.match(c) for c in cells):
            return False, "table separator"
    return True, ""


def substantial(text):
    for line in text.splitlines():
        ok, _why = usable_line(line)
        if ok:
            return True
    return False


def run_git(*args):
    try:
        completed = subprocess.run(
            ("git",) + args,
            cwd=str(ROOT),
            capture_output=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, b"", str(exc).encode()
    return completed.returncode, completed.stdout, completed.stderr


def git_text(*args):
    code, out, _err = run_git(*args)
    if code != 0:
        return None
    return out.decode("utf-8", errors="replace").strip()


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


def report():
    width = max(len(r[0]) for r in rows) + 2 if rows else 2
    failed = 0
    for name, expected, found, status in rows:
        if status == "FAIL":
            failed += 1
        print("%-4s %-*s expected: %-28s found: %s" % (status, width, name, expected, found))
    print()
    if failed:
        print("%d checks failed: the declared memory does not match the repo." % failed)
        return 1
    print("memory consistent: PROJECT.json and registries match (skeleton only).")
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Qdinger-1 memory verifier.")
    parser.add_argument("--staged", action="store_true", help="verify the git index instead of the working tree")
    args = parser.parse_args()
    staged = args.staged

    inside_git = git_text("rev-parse", "--is-inside-work-tree") == "true"
    if staged and not inside_git:
        record("git repository", "--staged requires a git repository", "not a git repo", False)
        return report()
    if staged:
        prefix = git_text("rev-parse", "--show-prefix")
        if prefix is None or prefix.strip():
            record(
                "git repository root",
                "--staged must run from the repository root",
                "subfolder prefix %r" % (prefix or ""),
                False,
            )
            return report()

    cache = {}
    read_problems = {}

    def containment_problem(rel):
        parts = [p for p in str(rel).replace("\\", "/").split("/") if p not in ("", ".")]
        current = ROOT
        for part in parts:
            current = current / part
            try:
                if (current.exists() or current.is_symlink()) and is_reparse(current):
                    return "link or junction in path"
            except OSError:
                return "path cannot be inspected"
        try:
            candidate = (ROOT / Path(*parts)).resolve() if parts else ROOT
            candidate.relative_to(ROOT)
        except (OSError, ValueError):
            return "path escapes the root"
        if candidate.exists() and candidate.is_file():
            try:
                if os.stat(candidate).st_nlink > 1:
                    return "hardlinked file"
            except OSError:
                return "file cannot be inspected"
        return None

    def read_file(rel):
        if rel in cache:
            return cache[rel]
        problem = containment_problem(rel)
        if problem is not None:
            cache[rel] = None
            read_problems[rel] = problem
            return None
        if staged:
            code, out, _err = run_git("--literal-pathspecs", "ls-files", "-s", "--", rel)
            entry = out.decode("utf-8", errors="replace").strip() if code == 0 else ""
            if not entry:
                cache[rel] = None
                read_problems[rel] = "missing from index"
                return None
            mode = entry.split(" ", 1)[0]
            if mode not in ("100644", "100755"):
                cache[rel] = None
                read_problems[rel] = "not a regular file in the index"
                return None
            code, out, _err = run_git("show", ":" + rel)
            if code != 0:
                cache[rel] = None
                read_problems[rel] = "missing from index"
                return None
            text = out.decode("utf-8", errors="replace").lstrip("\ufeff")
        else:
            path = ROOT / rel
            try:
                text = path.read_bytes().decode("utf-8-sig", errors="replace") if path.is_file() else None
            except OSError:
                text = None
            if text is None:
                read_problems.setdefault(rel, "missing")
        cache[rel] = text
        return text

    def is_tracked(rel):
        if not inside_git:
            return True
        out = git_text("--literal-pathspecs", "ls-files", "--", rel)
        return bool(out)

    def validate_rel(value, label, reserved=False):
        if not isinstance(value, str):
            return None, "%s must be a string" % label
        if not value or not value.strip():
            return None, "%s is empty" % label
        if value != value.strip():
            return None, "%s has leading or trailing whitespace" % label
        stripped = value
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in stripped):
            return None, "%s contains control characters" % label
        if stripped.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", stripped):
            return None, "%s is absolute or rooted" % label
        raw_parts = re.split(r"[\\/]", stripped)
        if any(part == ".." for part in raw_parts):
            return None, "%s contains .." % label
        parts = [part for part in raw_parts if part not in ("", ".")]
        if not parts:
            return None, "%s is empty" % label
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
                return None, "%s uses a reserved name" % label
        try:
            root = ROOT.resolve()
            candidate = (ROOT / Path(*parts)).resolve()
            candidate.relative_to(root)
        except (OSError, ValueError):
            return None, "%s escapes the root" % label
        current = ROOT
        for part in parts:
            current = current / part
            try:
                if (current.exists() or current.is_symlink()) and is_reparse(current):
                    return None, "%s goes through a link or junction" % label
            except OSError:
                return None, "%s cannot be inspected" % label
        if candidate.exists() and candidate.is_file():
            try:
                if os.stat(candidate).st_nlink > 1:
                    return None, "%s is a hardlinked file" % label
            except OSError:
                return None, "%s cannot be inspected" % label
        return rel, None

    # 1. PROJECT.json (minimal: protocol, project, live_state, agents)
    project_text = read_file("PROJECT.json")
    if project_text is None:
        record("PROJECT.json", "file present", read_problems.get("PROJECT.json", "missing"), False)
        return report()
    try:
        state = json.loads(project_text)
    except (OSError, ValueError) as exc:
        record("PROJECT.json", "valid JSON", "invalid: %s" % exc, False)
        return report()
    if not isinstance(state, dict):
        record("PROJECT.json", "JSON object", type(state).__name__, False)
        return report()
    record("PROJECT.json", "valid JSON", "valid", True)

    required = ("protocol", "project", "live_state", "agents")
    missing = [
        field for field in required if not isinstance(state.get(field), str) or not state.get(field).strip()
    ]
    record(
        "required fields",
        ", ".join(required),
        "all present" if not missing else "missing or empty: " + ", ".join(missing),
        not missing,
    )
    protocol = state.get("protocol")
    record("protocol", PROTOCOL, protocol if "protocol" in state else "<missing>", protocol == PROTOCOL)

    live_state = None
    live_value = state.get("live_state")
    live_rel, live_error = validate_rel(live_value, "live_state", reserved=True)
    if live_error:
        record("live_state", "safe relative path, not reserved", live_error, False)
    else:
        live_state = live_rel

    agents_value = state.get("agents")
    agents_name = agents_value.strip() if isinstance(agents_value, str) else ""
    agents_ok = agents_name in AGENT_FILES
    record("agents", "AGENTS.md or QDINGER.md", agents_name or "<missing>", agents_ok)

    if agents_ok:
        if read_file(agents_name) is None:
            record("file agents", agents_name, read_problems.get(agents_name, "missing"), False)
        else:
            record("file agents", agents_name, "exists", True)

    # live state is local and ignored: allowed to be missing in a clean clone
    if live_state is not None:
        if staged:
            pass
        else:
            live_path = ROOT / live_state
            if live_path.is_file():
                record("file live_state", live_state, "exists", True)
            elif live_path.exists():
                record("file live_state", live_state, "not a file", False)
            else:
                record("file live_state", live_state, "missing (local, ignored)", False, "WARN")

    # fixed files exist (in the index when --staged)
    texts = {"PROJECT.json": project_text}
    for name in (CLAIMS_NAME, NEGATIVES_NAME, PROBES_NAME):
        text = read_file(name)
        texts[name] = text
        if text is None:
            record(
                "file %s" % name,
                name,
                read_problems.get(name, "missing from index" if staged else "missing"),
                False,
            )
        else:
            record("file %s" % name, name, "exists", True)

    claims_text = texts.get(CLAIMS_NAME)
    negatives_text = texts.get(NEGATIVES_NAME)
    probes_text = texts.get(PROBES_NAME)

    # STATE.md schema: if the file exists, the table header is required
    state_rows_by_line = None
    state_text = read_file(STATE_NAME)
    if state_text is None:
        state_reason = read_problems.get(STATE_NAME)
        blocked = bool(state_reason and state_reason not in ("missing", "missing from index"))
        if blocked or (not staged and os.path.lexists(ROOT / STATE_NAME)):
            record(
                "STATE.md",
                "regular file inside the root",
                state_reason or "present but not readable",
                False,
            )
    if state_text is not None:
        state_table, state_error = read_table(state_text, STATE_HEADER)
        if state_error:
            record(
                "STATE.md: table",
                "header | %s |" % " | ".join(STATE_HEADER),
                state_error,
                False,
            )
        else:
            state_rows_by_line = {number: cells for number, cells in state_table}
            record("STATE.md: table", "header | %s |" % " | ".join(STATE_HEADER), "valid", True)

    # 4. CLAIMS.md structure
    claim_rows = []
    claim_by_canon = {}
    if claims_text is not None:
        claim_table, error = read_table(claims_text, CLAIMS_HEADER)
        if error:
            record(
                "CLAIMS.md: table",
                "header | %s |" % " | ".join(CLAIMS_HEADER),
                error,
                False,
            )
        else:
            if not claim_table:
                record("CLAIMS.md: rows", ">= 1", "0 (allowed on day zero)", False, "WARN")
            for number, cells in claim_table:
                if len(cells) != len(CLAIMS_HEADER):
                    record(
                        "%s:%d" % (CLAIMS_NAME, number),
                        "%d cells" % len(CLAIMS_HEADER),
                        "%d cells" % len(cells),
                        False,
                    )
                    continue
                claim_id, claim_text, status, date, source, _notes = cells
                problems = []
                canon = canonical_id(claim_id, "C")
                if canon is None:
                    problems.append(("id %r" % claim_id, "C-<number>", "invalid format"))
                if not claim_text:
                    problems.append(("claim", "not empty", "empty"))
                if status not in CLAIM_STATUSES:
                    problems.append(("status", "one of: " + ", ".join(CLAIM_STATUSES), status or "empty"))
                if not iso_date(date):
                    problems.append(("date", "YYYY-MM-DD", date or "empty"))
                if canon is not None and canon in claim_by_canon:
                    problems.append(("unique id", "unique id", "duplicate %s" % claim_id))
                for field, expected, found in problems:
                    record("%s:%d %s" % (CLAIMS_NAME, number, field), expected, found, False)
                info = {
                    "number": number,
                    "id": claim_id,
                    "canon": canon,
                    "claim": claim_text,
                    "status": status,
                    "source": source,
                    "ok": not problems,
                }
                if canon is not None and canon not in claim_by_canon:
                    claim_by_canon[canon] = info
                claim_rows.append(info)

    # 5. NEGATIVES.md structure
    negative_rows = []
    negative_by_canon = {}
    if negatives_text is not None:
        negative_table, error = read_table(negatives_text, NEGATIVES_HEADER)
        if error:
            record(
                "NEGATIVES.md: table",
                "header | %s |" % " | ".join(NEGATIVES_HEADER),
                error,
                False,
            )
        else:
            for number, cells in negative_table:
                if len(cells) != len(NEGATIVES_HEADER):
                    record(
                        "%s:%d" % (NEGATIVES_NAME, number),
                        "%d cells" % len(NEGATIVES_HEADER),
                        "%d cells" % len(cells),
                        False,
                    )
                    continue
                negative_id, what_died, evidence, why_died, date = cells
                problems = []
                canon = canonical_id(negative_id, "N")
                if canon is None:
                    problems.append(("id %r" % negative_id, "N-<number>", "invalid format"))
                if not what_died:
                    problems.append(("what died", "not empty", "empty"))
                if not evidence.strip():
                    problems.append(("evidence", "path or ext pointer", "empty"))
                if not why_died:
                    problems.append(("why it died", "not empty", "empty"))
                if not iso_date(date):
                    problems.append(("date", "YYYY-MM-DD", date or "empty"))
                if canon is not None and canon in negative_by_canon:
                    problems.append(("unique id", "unique id", "duplicate %s" % negative_id))
                for field, expected, found in problems:
                    record("%s:%d %s" % (NEGATIVES_NAME, number, field), expected, found, False)
                info = {
                    "number": number,
                    "id": negative_id,
                    "canon": canon,
                    "evidence": evidence,
                    "ok": not problems,
                }
                if canon is not None and canon not in negative_by_canon:
                    negative_by_canon[canon] = info
                negative_rows.append(info)

    # 6. PROBES.md structure
    probe_rows = []
    probe_by_canon = {}
    if probes_text is not None:
        probe_table, error = read_table(probes_text, PROBES_HEADER)
        if error:
            record(
                "PROBES.md: table",
                "header | %s |" % " | ".join(PROBES_HEADER),
                error,
                False,
            )
        else:
            for number, cells in probe_table:
                if len(cells) != len(PROBES_HEADER):
                    record(
                        "%s:%d" % (PROBES_NAME, number),
                        "%d cells" % len(PROBES_HEADER),
                        "%d cells" % len(cells),
                        False,
                    )
                    continue
                probe_id, question, claim, gate, kill, budget, status, outcome = cells
                problems = []
                canon = canonical_id(probe_id, "P")
                if canon is None:
                    problems.append(("id %r" % probe_id, "P-<number>", "invalid format"))
                if not question:
                    problems.append(("question", "not empty", "empty"))
                claim_canon = canonical_id(claim.strip(), "C")
                if claim_canon is None or claim_canon not in claim_by_canon:
                    problems.append(("claim", "C-xx existing in CLAIMS.md", claim or "empty"))
                for field_name, value in (("gate", gate), ("kill", kill), ("budget", budget)):
                    if not value or value.strip() in PLACEHOLDERS:
                        problems.append((field_name, "required and not —", value or "empty"))
                if status not in PROBE_STATUSES:
                    problems.append(("status", "one of: " + ", ".join(PROBE_STATUSES), status or "empty"))
                if canon is not None and canon in probe_by_canon:
                    problems.append(("unique id", "unique id", "duplicate %s" % probe_id))
                for field, expected, found in problems:
                    record("%s:%d %s" % (PROBES_NAME, number, field), expected, found, False)
                info = {
                    "number": number,
                    "id": probe_id,
                    "canon": canon,
                    "claim_canon": claim_canon,
                    "status": status,
                    "outcome": outcome,
                    "ok": not problems,
                }
                if canon is not None and canon not in probe_by_canon:
                    probe_by_canon[canon] = info
                probe_rows.append(info)

    def resolve_token(token, role):
        """Return (ok, kind, detail). kind: path, ext, N, P, state, C."""
        raw = token.strip()
        if raw[:4].lower() == "ext:":
            body = raw[4:].strip()
            if EXT_RE.fullmatch(body) and body:
                if role == "probe:passed":
                    return False, "ext", "probe outcome must be a path or STATE.md:line"
                return True, "ext", body
            return False, "ext", "invalid ext format (expected arXiv:id, DOI:10.x/y or http(s) URL)"
        if ID_PATTERNS["C"].match(raw):
            return False, "C", "C-xx is not a source pointer"
        if ID_PATTERNS["N"].match(raw) or ID_PATTERNS["P"].match(raw):
            if role == "negative":
                return False, "id", "ID pointers are not allowed in negative evidence"
            if role == "probe:passed":
                return False, "id", "probe outcome must be a path or STATE.md:line"
            letter = "N" if raw.startswith("N-") else "P"
            canon = canonical_id(raw, letter)
            if letter == "N":
                if canon in negative_by_canon:
                    return True, "N", canon
                return False, "N", "N not defined in NEGATIVES.md"
            if canon in probe_by_canon:
                return True, "P", canon
            return False, "P", "P not defined in PROBES.md"
        path, line = raw, None
        if ":" in raw:
            base, tail = raw.rsplit(":", 1)
            if tail.isdecimal():
                path, line = base, int(tail)
        rel, error = validate_rel(path, "pointer")
        if error:
            return False, "path", error
        base_name = rel.split("/")[-1].lower()
        if base_name in REGISTRY_FILES:
            return False, "registry", "registry files cannot be cited as evidence"
        if base_name == "state.md":
            if rel.lower() != "state.md":
                return False, "state", "STATE.md must be the root STATE.md"
            if role not in ("claim:numerical-evidence", "probe:passed"):
                return False, "state", "STATE.md is only allowed for numerical-evidence or probe outcomes"
            if line is None:
                return False, "state", "STATE.md pointer requires :line"
            if inside_git and not is_tracked(STATE_NAME):
                return False, "state", "STATE.md not tracked in git"
            if state_rows_by_line is None:
                return False, "state", "STATE.md table is missing or invalid"
            cells = state_rows_by_line.get(line)
            if cells is None:
                return False, "state", "not a STATE.md data row (header, separator or other line)"
            if len(cells) != len(STATE_HEADER):
                return False, "state", "STATE.md row must have %d cells" % len(STATE_HEADER)
            what, value, date, source, configuration = cells
            if not iso_date(date):
                return False, "state", "STATE.md row date is not ISO"
            if not re.search(r"\d", value):
                return False, "state", "STATE.md row value has no digit"
            for field_name, field_value in (
                ("what", what),
                ("source", source),
                ("configuration", configuration),
            ):
                if not field_value.strip() or field_value.strip() in PLACEHOLDERS:
                    return False, "state", "STATE.md row %s is empty" % field_name
            return True, "state", (rel, line, cells)
        text = read_file(rel)
        if text is None:
            return False, "path", read_problems.get(rel, "missing from the index" if staged else "file missing")
        if inside_git and not is_tracked(rel):
            return False, "path", "file not tracked in git"
        if not text.strip():
            return False, "path", "empty file"
        if line is not None:
            lines = text.splitlines()
            if line < 1 or line > len(lines):
                return False, "path", "line %d out of range 1..%d" % (line, len(lines))
            ok_line, why = usable_line(lines[line - 1])
            if not ok_line:
                return False, "path", why
        elif role in ("claim:proved", "probe:passed") and not substantial(text):
            return False, "path", "file content is not substantial"
        return True, "path", (rel, line)

    # 4b. CLAIMS sources and status rules
    for info in claim_rows:
        number = info["number"]
        status = info["status"]
        cell = info["source"]
        stripped = cell.strip()
        tokens = tokenize(cell)
        valid = []
        ok = info["ok"]
        if not stripped:
            if status != "open":
                record("%s:%d source" % (CLAIMS_NAME, number), "source not empty", "empty", False)
                ok = False
        elif stripped in PLACEHOLDERS:
            if status != "open":
                record(
                    "%s:%d source" % (CLAIMS_NAME, number),
                    "source required for %s" % (status or "empty status"),
                    stripped,
                    False,
                )
                ok = False
        else:
            for token in tokens:
                if is_placeholder(token):
                    record(
                        "%s:%d source" % (CLAIMS_NAME, number),
                        "— only if open and alone",
                        cell,
                        False,
                    )
                    ok = False
                    continue
                token_ok, kind, detail = resolve_token(token, "claim:%s" % status)
                if not token_ok:
                    record(
                        "%s:%d source %s" % (CLAIMS_NAME, number, token),
                        "pointer that resolves",
                        detail,
                        False,
                    )
                    ok = False
                else:
                    valid.append((token, kind, detail))

        if status == "proved":
            if not any(kind in ("path", "ext") for _t, kind, _d in valid):
                record(
                    "%s:%d proved rule" % (CLAIMS_NAME, number),
                    "path[:line] or ext:",
                    cell or "empty",
                    False,
                )
                ok = False
        elif status == "conditional":
            if not valid:
                record(
                    "%s:%d conditional rule" % (CLAIMS_NAME, number),
                    "at least one pointer",
                    cell or "empty",
                    False,
                )
                ok = False
        elif status == "numerical-evidence":
            has_probe = False
            for _token, kind, detail in valid:
                if kind == "P":
                    probe = probe_by_canon.get(detail)
                    if (
                        probe
                        and probe.get("status") == "passed"
                        and probe.get("claim_canon") == info["canon"]
                    ):
                        has_probe = True
            has_state = any(kind == "state" for _t, kind, _d in valid)
            if not has_probe:
                record(
                    "%s:%d numerical-evidence rule" % (CLAIMS_NAME, number),
                    "P-xx passed for this claim",
                    cell or "empty",
                    False,
                )
                ok = False
            if not has_state:
                record(
                    "%s:%d numerical-evidence rule" % (CLAIMS_NAME, number),
                    "STATE.md:line data row",
                    cell or "empty",
                    False,
                )
                ok = False
        elif status == "refuted":
            cited_negatives = [detail for _t, kind, detail in valid if kind == "N"]
            if not cited_negatives:
                record(
                    "%s:%d refuted rule" % (CLAIMS_NAME, number),
                    "an existing N-xx",
                    cell or "empty",
                    False,
                )
                ok = False
            for negative_canon in cited_negatives:
                negative = negative_by_canon.get(negative_canon)
                if not negative:
                    continue
                evidence_text = negative["evidence"]
                bad = False
                if "claims.md" in evidence_text.lower():
                    bad = True
                for letter, digits in REF_NC.findall(evidence_text):
                    if canonical_id("%s-%s" % (letter, digits), letter) == info["canon"]:
                        bad = True
                    else:
                        bad = True
                if bad:
                    record(
                        "%s:%d refuted rule" % (CLAIMS_NAME, number),
                        "N evidence free of CLAIMS.md, this claim and other N/C ids",
                        evidence_text or "empty",
                        False,
                    )
                    ok = False
        info["ok"] = ok
        info["valid"] = valid

    # 5b. NEGATIVES evidence: at least one path or ext pointer, no ID citations, no registries
    for info in negative_rows:
        number = info["number"]
        cell = info["evidence"].strip()
        ok = info["ok"]
        if cell:
            if REF_NC.search(cell):
                record(
                    "%s:%d evidence" % (NEGATIVES_NAME, number),
                    "no N-xx or C-xx citations",
                    cell,
                    False,
                )
                ok = False
            tokens = tokenize(cell)
            valid_pointer = False
            for token in tokens:
                if is_placeholder(token):
                    record("%s:%d evidence" % (NEGATIVES_NAME, number), "pointer(s) (not —)", token, False)
                    ok = False
                    continue
                token_ok, kind, detail = resolve_token(token, "negative")
                if not token_ok:
                    record(
                        "%s:%d evidence %s" % (NEGATIVES_NAME, number, token),
                        "path or ext pointer",
                        detail,
                        False,
                    )
                    ok = False
                elif kind in ("path", "ext"):
                    valid_pointer = True
            if not valid_pointer:
                record(
                    "%s:%d evidence" % (NEGATIVES_NAME, number),
                    "at least one path or ext pointer",
                    cell,
                    False,
                )
                ok = False
        info["ok"] = ok

    # 6b. PROBES outcomes
    for info in probe_rows:
        number = info["number"]
        status = info["status"]
        cell = info["outcome"].strip()
        tokens = tokenize(cell)
        ok = info["ok"]
        if status in ("planned", "in-progress"):
            if cell and cell not in PLACEHOLDERS:
                record(
                    "%s:%d outcome" % (PROBES_NAME, number),
                    "empty or — until the probe is closed",
                    cell,
                    False,
                )
                ok = False
        elif status == "withdrawn":
            if not cell or cell in PLACEHOLDERS:
                record("%s:%d outcome" % (PROBES_NAME, number), "reason in one line", cell or "empty", False)
                ok = False
        elif status == "passed":
            if not cell or cell in PLACEHOLDERS or not tokens:
                record(
                    "%s:%d outcome" % (PROBES_NAME, number),
                    "pointer to a substantial path or STATE.md:line",
                    cell or "empty",
                    False,
                )
                ok = False
            else:
                valid_pointer = False
                for token in tokens:
                    if is_placeholder(token):
                        record(
                            "%s:%d outcome" % (PROBES_NAME, number),
                            "pointer that resolves (not —)",
                            token,
                            False,
                        )
                        ok = False
                        continue
                    token_ok, kind, detail = resolve_token(token, "probe:passed")
                    if not token_ok:
                        record(
                            "%s:%d outcome %s" % (PROBES_NAME, number, token),
                            "pointer that resolves",
                            detail,
                            False,
                        )
                        ok = False
                    elif kind in ("path", "state"):
                        valid_pointer = True
                if not valid_pointer:
                    record(
                        "%s:%d outcome" % (PROBES_NAME, number),
                        "pointer to a substantial path or STATE.md:line",
                        cell,
                        False,
                    )
                    ok = False
        elif status == "killed":
            if not cell or cell in PLACEHOLDERS:
                record(
                    "%s:%d outcome" % (PROBES_NAME, number),
                    "cites an existing N-xx",
                    cell or "empty",
                    False,
                )
                ok = False
            else:
                found_ids = REF_N.findall(cell)
                if not found_ids:
                    record(
                        "%s:%d outcome" % (PROBES_NAME, number),
                        "cites at least one existing N-xx",
                        cell,
                        False,
                    )
                    ok = False
                for negative_id in found_ids:
                    canon = canonical_id(negative_id, "N")
                    if canon not in negative_by_canon:
                        record(
                            "%s:%d outcome" % (PROBES_NAME, number),
                            "N-xx existing in NEGATIVES.md",
                            "%s not defined" % negative_id,
                            False,
                        )
                        ok = False
        info["ok"] = ok

    # 3. git rules: live state and MASTERHANDOFF.md must not be tracked
    if inside_git:
        tracked_contract = is_tracked("MASTERHANDOFF.md")
        record(
            "MASTERHANDOFF.md not tracked",
            "not in git ls-files",
            "tracked" if tracked_contract else "not tracked",
            not tracked_contract,
        )
        if live_state is not None:
            tracked_live = is_tracked(live_state)
            record(
                "live state not tracked (%s)" % live_state,
                "not in git ls-files",
                "tracked" if tracked_live else "not tracked",
                not tracked_live,
            )
    elif not staged:
        record("git folder", "git repository", "not a git repo", False, "WARN")

    if inside_git and not staged:
        head = git_text("rev-parse", "--verify", "--quiet", "HEAD")
        if not head:
            record("git commit", "at least one commit", "no commits yet", False, "WARN")

    return report()


if __name__ == "__main__":
    sys.exit(main())
