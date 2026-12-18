#!/usr/bin/env python3
"""Qdinger-1 - install the memory protocol of a research repo into a folder.

Additive: creates only gaps, never overwrites a foreign AGENTS.md, touches nothing
outside the folder. If the folder declares another protocol in PROJECT.json it stops with exit 2
without writing unless --force is given.
--update-tools copies only tools/check_memory.py and tools/hooks/pre-commit and updates
.gitattributes.

Usage:
    python install.py <folder> [--name NAME] [--live-state FILE] [--with-state]
                                [--update-tools] [--force] [--dry-run]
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
CHECK_MEMORY = HERE / "check_memory.py"
PROTOCOL = "Qdinger-1"
MARKER_MD = "<!-- Qdinger-1 -->"
MARKER_HASH = "# Qdinger-1"

GITIGNORE_MARKER = "Qdinger-1: local documents do not ship"
GITATTRIBUTES_RULE = "tools/hooks/* text eol=lf"


class ContainmentError(Exception):
    """Raised when a write would leave the destination or follow a link/hardlink."""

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
    "mathhandoff.md",
}
RESERVED_DIRS = {"tools", "history"}
AGENT_FILES = {"AGENTS.md", "QDINGER.md"}

AGENTS_TEMPLATE = """# {{AGENT_FILE}} — {{PROJECT}}

<!-- Qdinger-1 -->

> Operating contract of the project: read at the start of every session.
> It does not say *what* we build (if needed, `MATHhandoff.md` does): it says **where the truth lives**,
> **how we work** and **what must not be touched**. Protocol: **Qdinger-1**.

<to fill in: the project in three lines.>

Scope: <to fill in: what is inside and what is outside, in one line.>

---

## Where the truth lives (routing)

| need | file | note |
|---|---|---|
| **direction, decisions, standards** | `MATHhandoff.md` | if it exists it is gold: read at session start and wins on decisions. Never copied here |
| **live state** | `{{LIVE_STATE}}` | one page, overwritten at every end of session |
| **claims and statuses** | `CLAIMS.md` | single source for the status of a claim; quoted by ID `C-xx` |
| **measured numbers** | `STATE.md` | single source for numbers: date, source, configuration |
| **negatives** | `NEGATIVES.md` | what died, quoted by ID `N-xx` |
| **probes** | `PROBES.md` | pre-registration and closure, quoted by ID `P-xx` |
| **machine state** | `PROJECT.json` + `tools/check_memory.py` | verify, do not narrate |
| **chronology** | `history/YYYY-MM.md` | appended, never rewritten |

<!-- One fact, one owner: if a document contradicts the owner, fix the non-owner, never the owner.
     A mention elsewhere is a quotation, not a source. -->

## Session protocol

1. **Start**: `git status -sb`, `MATHhandoff.md` if it exists, `{{LIVE_STATE}}`, then `CLAIMS.md` and `PROBES.md`.
2. **Before quoting a number**: it must be in `STATE.md` with date, source and configuration.
3. **Before measuring**: read the probe in `PROBES.md` (gate, kill, budget) and check `NEGATIVES.md`.
4. **Before changing a status**: `CLAIMS.md` (status, date, resolvable source); what dies goes to `NEGATIVES.md`.
5. **End**: overwrite `{{LIVE_STATE}}` (not a diary), append to `history/`, run `python tools/check_memory.py`, commit.

## Invariants (non-negotiable)

<!-- Things that, if violated, invalidate work already done or data already produced.
     If they are in the contract, here only a pointer. -->

- <to fill in>
- <to fill in>

## How it is verified

```bash
python tools/check_memory.py     # 0 = consistent, 1 = drift
```

## Traps already paid for

<!-- Only things that really cost time. One line: symptom -> cause -> fix. -->

- <to fill in>

## Conventions

- **One fact, one owner.** Never two tables with the same numbers.
- **Nothing is deleted; what dies stays on the record**: chronology in `history/`, negatives in `NEGATIVES.md`, old files in `_archive/`.
- **Only the skeleton and its references are checked**: the verifier does not prove that a proof or a source is true.
- **Local documents**: `MATHhandoff.md`, the live state (`{{LIVE_STATE}}`), `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md` stay out of git (`.gitignore` and `.gitattributes` keep the hook LF).
- **Git identity per repository**, never the global one: set `user.name` and `user.email` in the repo.
"""

HANDOFF_TEMPLATE = """# HANDOFF — {{PROJECT}}

<!-- Qdinger-1 -->

> One page, **overwritten** at every end of session. It is not a diary: chronology goes to `history/`,
> numbers to `STATE.md`, claims to `CLAIMS.md`, negatives to `NEGATIVES.md`, direction to `MATHhandoff.md`.
> Last update: {{DATE}}.

## Where we are

- <3–5 lines: what was done in this last session, with the files touched if they matter>

## Open

- <what is missing, in order of importance; if blocked, say so>

## Next three moves

1. <the next concrete thing>
2. <the second>
3. <the third>

## Today's traps

- <today's, not the permanent ones: the stable ones live in {{AGENT_FILE}}>
"""

CLAIMS_TEMPLATE = """# CLAIMS — {{PROJECT}}

<!-- Qdinger-1 -->

> Registry of claims. **A claim without status and source does not exist.**
> Statuses: `open` · `conditional` · `numerical-evidence` · `proved` · `refuted`.
> `date`: ISO, last status change. `source`: tokens separated by `;` — `path[:line]`, `ext:<DOI|arXiv|URL>`, `N-xx`, `P-xx`; `—` only if `open`.
> Rules: `proved` → path[:line] or ext: · `conditional` → one pointer · `numerical-evidence` → `P-xx` in status `passed` for this claim + `STATE.md:line` · `refuted` → `N-xx`.
> IDs are never reused; rows are appended at the bottom. No `|` inside cells.

| id | claim | status | date | source | notes |
|---|---|---|---|---|---|
"""

NEGATIVES_TEMPLATE = """# NEGATIVES — {{PROJECT}}

<!-- Qdinger-1 -->

> Registry of negatives. **Nothing is deleted; what dies stays on the record.**
> `evidence`: path[:line] or ext: pointers only (`N-xx`, registries and STATE.md are not valid here).
> `why it died`: one line with the consequence ("do not retry without ..."). `date`: ISO.

| id | what died | evidence | why it died | date |
|---|---|---|---|---|
"""

PROBES_TEMPLATE = """# PROBES — {{PROJECT}}

<!-- Qdinger-1 -->

> Registry of probes. **Pre-register before running**: gate, kill and budget are not written after the number.
> `claim`: `C-xx` existing in `CLAIMS.md`. `status`: `planned` · `in-progress` · `passed` · `killed` · `withdrawn`.
> `passed` → outcome a substantial path or `STATE.md:line` · `killed` → outcome cites an existing `N-xx` + row in `NEGATIVES.md` · `withdrawn` → reason in one line.
> A probe without gate, kill and budget does not pass the verifier. Numbers live in `STATE.md`.

| id | question | claim | gate | kill | budget | status | outcome |
|---|---|---|---|---|---|---|---|
"""

STATE_TEMPLATE = """# STATE — {{PROJECT}}

<!-- Qdinger-1 -->

> **Single source of numbers.** A number that is not here is not quoted. A number without
> **date + source + configuration** is not a number. One data row per measurement; value has a digit.

| what | value | date | source | configuration |
|---|---|---|---|---|
"""

HISTORY_TEMPLATE = """# History — {{PROJECT}} — {{MONTH}}

<!-- Qdinger-1 -->

> Project chronology: appended at the bottom, never rewritten.
> The live state is in `{{LIVE_STATE}}`; claims in `CLAIMS.md`; numbers in `STATE.md`.

## {{DATE}} — start

- Installed Qdinger-1: `{{AGENT_FILE}}`, `PROJECT.json`, `CLAIMS.md`, `NEGATIVES.md`, `PROBES.md`, `tools/check_memory.py`.
"""

PRE_COMMIT_TEMPLATE = """#!/bin/sh
# Qdinger-1
# pre-commit: the memory declared in PROJECT.json must match the staged index.
# Then every extension in tools/checks/*.py runs on the same staged index, sorted by name.
# Skip with:  git commit --no-verify
# Enable with: git config core.hooksPath tools/hooks

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
    echo "pre-commit: not inside a git repository; commit blocked." >&2
    exit 1
}
cd "$ROOT" || exit 1

if [ ! -f tools/check_memory.py ]; then
    echo "pre-commit: tools/check_memory.py is missing; commit blocked." >&2
    echo "  Restore it from a Qdinger checkout: python <path-to-qdinger>/install.py . --update-tools" >&2
    echo "  Or bypass knowingly with: git commit --no-verify" >&2
    exit 1
fi

PY=""
for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(0 if sys.version_info[0] >= 3 else 1)' >/dev/null 2>&1; then
        PY="$candidate"
        break
    fi
done
if [ -z "$PY" ] && command -v py >/dev/null 2>&1 && py -3 -c 'import sys; sys.exit(0 if sys.version_info[0] >= 3 else 1)' >/dev/null 2>&1; then
    PY="py -3"
fi

if [ -z "$PY" ]; then
    echo "pre-commit: no working Python 3 found (tried python3, python, py -3); commit blocked." >&2
    echo "  Install Python 3 or bypass knowingly with: git commit --no-verify" >&2
    exit 1
fi

run_python() {
    if [ "$PY" = "py -3" ]; then
        py -3 "$@"
    else
        "$PY" "$@"
    fi
}

run_python tools/check_memory.py --staged
STATUS=$?

if [ "$STATUS" -ne 0 ]; then
    echo "" >&2
    echo "commit blocked: the staged memory does not match the repo." >&2
    echo "Fix the registries or PROJECT.json and stage the fix. If you know what you are doing:" >&2
    echo "  git commit --no-verify" >&2
    exit 1
fi

if [ -d tools/checks ]; then
    for script in tools/checks/*.py; do
        [ -f "$script" ] || continue
        run_python "$script" --staged
        STATUS=$?
        if [ "$STATUS" -ne 0 ]; then
            echo "" >&2
            echo "commit blocked: extension check failed: $script (exit $STATUS)." >&2
            echo "Fix the staged files or the check. If you know what you are doing:" >&2
            echo "  git commit --no-verify" >&2
            exit 1
        fi
    done
fi
"""


def run_process(*args):
    try:
        completed = subprocess.run(args, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "", str(exc)
    return (
        completed.returncode,
        completed.stdout.decode("utf-8", errors="replace").strip(),
        completed.stderr.decode("utf-8", errors="replace").strip(),
    )


def write_text_file(destination, relative, text):
    target = safe_target(destination, relative, check_hardlink=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(text)


def read_text_file(path):
    return path.read_bytes().decode("utf-8-sig", errors="replace")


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


def file_owned(path, kind="markdown"):
    if not path.is_file():
        return False
    try:
        text = read_text_file(path)
    except OSError:
        return False
    header = [line.strip() for line in text.splitlines()[:5]]
    if kind == "markdown":
        return MARKER_MD in header
    if MARKER_HASH in header:
        return True
    return any(
        line.startswith("# Qdinger-1 -") or line.startswith('"""Qdinger-1 -')
        for line in header
    )


def preflight(destination, plans):
    for relative, will_write in plans:
        safe_target(destination, relative, check_hardlink=will_write)


def validate_relative(value, label, destination, reserved=False):
    if not isinstance(value, str):
        return None, "%s must be a string" % label
    if not value or not value.strip():
        return None, "%s cannot be empty" % label
    if value != value.strip():
        return None, "%s has leading or trailing whitespace" % label
    stripped = value
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in stripped):
        return None, "%s contains control characters" % label
    if stripped.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", stripped):
        return None, "%s must be a relative path inside the folder" % label
    raw_parts = re.split(r"[\\/]", stripped)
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


def gitignore_block(live_state):
    lines = [
        "# --- Qdinger-1: local documents do not ship ---",
        "MATHhandoff.md",
        "HANDOFF.md",
        "*_REVIEW.md",
        "PLAN_*.md",
    ]
    if live_state and live_state not in ("MATHhandoff.md", "HANDOFF.md") and live_state not in lines:
        lines.append(live_state)
    lines.append("# --- end Qdinger-1 ---")
    return lines


def gitignore_action(destination, live_state):
    path = destination / ".gitignore"
    if not path.exists():
        return "create"
    text = path.read_bytes().decode("utf-8-sig", errors="replace")
    if GITIGNORE_MARKER not in text:
        return "append"
    if not live_state or live_state in ("MATHhandoff.md", "HANDOFF.md"):
        return "skip"
    inside = False
    for line in text.splitlines():
        stripped = line.strip()
        if GITIGNORE_MARKER in stripped:
            inside = True
            continue
        if inside and stripped == "# --- end Qdinger-1 ---":
            inside = False
            continue
        if inside and stripped == live_state:
            return "skip"
    return "update"


def ensure_gitignore(destination, live_state, dry_run):
    action = gitignore_action(destination, live_state)
    if action == "skip":
        return "skipped: .gitignore (Qdinger block already present)"
    if action == "create":
        if not dry_run:
            write_text_file(destination, ".gitignore", "\n".join(gitignore_block(live_state)) + "\n")
        return "created: .gitignore"
    target = safe_target(destination, ".gitignore", check_hardlink=True)
    raw = target.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    if action == "append":
        newline = "\r\n" if "\r\n" in text else "\n"
        block = (newline.join(gitignore_block(live_state)) + newline).encode("utf-8")
        if not dry_run:
            data = bytearray(raw)
            if text and not (text.endswith("\n") or text.endswith("\r")):
                data += newline.encode("utf-8")
            if text and not (text.endswith("\n\n") or text.endswith("\r\n\r\n")):
                data += newline.encode("utf-8")
            data += block
            target.write_bytes(bytes(data))
        return "updated: .gitignore (Qdinger block appended)"
    if not dry_run:
        newline = b"\r\n" if b"\r\n" in raw else b"\n"
        lines = raw.splitlines(keepends=True)
        insert_at = None
        inside = False
        for index, raw_line in enumerate(lines):
            stripped = raw_line.decode("utf-8", errors="replace").strip()
            if GITIGNORE_MARKER in stripped:
                inside = True
                continue
            if inside and stripped == "# --- end Qdinger-1 ---":
                insert_at = index
                break
        if insert_at is None:
            data = bytearray(raw)
            if raw and not raw.endswith((b"\n", b"\r")):
                data += newline
            data += live_state.encode("utf-8") + newline
            target.write_bytes(bytes(data))
        else:
            lines.insert(insert_at, live_state.encode("utf-8") + newline)
            target.write_bytes(b"".join(lines))
    return "updated: .gitignore (live_state added)"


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
            write_text_file(destination, ".gitattributes", GITATTRIBUTES_RULE + "\n")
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


def copy_tool(destination, relative, source, mode):
    target = safe_target(destination, relative, check_hardlink=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(source), str(target))
    try:
        os.chmod(str(target), mode)
    except OSError:
        pass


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
    if data["agents"].strip() not in AGENT_FILES:
        return "agents must be AGENTS.md or QDINGER.md"
    return None


def execute(options):
    destination = Path(options.folder).resolve()
    dry_run = options.dry_run

    if destination.exists() and not destination.is_dir():
        print("error: %s exists but is not a folder." % destination, file=sys.stderr)
        return 2

    # --update-tools: refresh only the checker and the hook
    if options.update_tools:
        if not destination.is_dir():
            print("error: %s does not exist." % destination, file=sys.stderr)
            return 2
        project_path = destination / "PROJECT.json"
        safe_target(destination, "PROJECT.json", check_hardlink=True)
        if not project_path.is_file():
            print("refused: PROJECT.json is missing; --update-tools needs a Qdinger-1 project.", file=sys.stderr)
            return 2
        try:
            project_data = json.loads(read_text_file(project_path))
        except (OSError, ValueError) as exc:
            print("refused: PROJECT.json cannot be read (%s)." % exc, file=sys.stderr)
            return 2
        error = project_validation_error(project_data, destination)
        if error:
            print("refused: PROJECT.json is not valid Qdinger-1: %s." % error, file=sys.stderr)
            return 2
        check_rel = "tools/check_memory.py"
        hook_rel = "tools/hooks/pre-commit"
        check_target = destination / check_rel
        hook_target = destination / hook_rel
        write_check = (not check_target.exists()) or file_owned(check_target, "script")
        write_hook = (not hook_target.exists()) or file_owned(hook_target, "script")
        attr_action = gitattributes_action(destination)
        write_attr = attr_action != "skip"
        hard_plan = []
        if write_check:
            hard_plan.append((check_rel, True))
        if write_hook:
            hard_plan.append((hook_rel, True))
        if write_attr:
            hard_plan.append((".gitattributes", True))
        preflight(destination, hard_plan)
        if not dry_run:
            if write_check:
                copy_tool(destination, check_rel, CHECK_MEMORY, 0o644)
            if write_hook:
                write_text_file(destination, hook_rel, PRE_COMMIT_TEMPLATE)
                try:
                    os.chmod(str(destination / hook_rel), 0o755)
                except OSError:
                    pass
        attr_status = ensure_gitattributes(destination, dry_run)
        if write_hook and not dry_run:
            code, out, _err = run_process("git", "-C", str(destination), "rev-parse", "--show-toplevel")
            if code == 0 and out and Path(out).resolve() == destination:
                run_process(
                    "git",
                    "-C",
                    str(destination),
                    "update-index",
                    "--add",
                    "--chmod=+x",
                    "--",
                    hook_rel,
                )
        print("Qdinger-1 update-tools -> %s" % destination)
        if write_check:
            print("  updated: tools/check_memory.py")
        else:
            print("  skipped: tools/check_memory.py (exists, not a Qdinger-1 file; left untouched)")
        if write_hook:
            print("  updated: tools/hooks/pre-commit")
        else:
            print("  skipped: tools/hooks/pre-commit (exists, not a Qdinger-1 file; left untouched)")
        print("  %s" % attr_status)
        if dry_run:
            print("\ndry run: nothing was written.")
        return 0

    # Read PROJECT.json for protocol ownership checks
    project_path = destination / "PROJECT.json"
    safe_target(destination, "PROJECT.json", check_hardlink=True)
    existing = None
    if project_path.exists():
        try:
            existing = json.loads(read_text_file(project_path))
        except (OSError, ValueError) as exc:
            if not options.force:
                print("refused: PROJECT.json exists but is not valid JSON (%s)." % exc, file=sys.stderr)
                print("  Nothing written. To replace it anyway: --force", file=sys.stderr)
                return 2
            existing = None
        if existing is not None and (
            not isinstance(existing, dict) or existing.get("protocol") != PROTOCOL
        ):
            if not options.force:
                protocol = existing.get("protocol") if isinstance(existing, dict) else None
                print(
                    "refused: PROJECT.json declares protocol %r, not %s." % (protocol, PROTOCOL),
                    file=sys.stderr,
                )
                print("  Nothing written: this folder belongs to another protocol.", file=sys.stderr)
                print("  To replace it anyway: --force", file=sys.stderr)
                return 2
            existing = None

    project_is_qdinger = isinstance(existing, dict) and existing.get("protocol") == PROTOCOL

    prior = existing if project_is_qdinger else None
    prior_live = None
    prior_agents = None
    prior_project = None
    if prior is not None:
        error = project_validation_error(prior, destination)
        if error:
            if not options.force:
                print("refused: existing PROJECT.json is invalid: %s." % error, file=sys.stderr)
                return 2
            prior = None
        else:
            prior_project = prior["project"].strip()
            prior_live, _ = validate_relative(
                prior["live_state"], "live_state", destination, reserved=True
            )
            prior_agents = prior["agents"].strip()

    if options.name is not None:
        project = options.name.strip()
        if not project:
            print("error: --name cannot be empty.", file=sys.stderr)
            return 2
    elif prior_project:
        project = prior_project
    else:
        project = destination.name or "project"

    explicit_live = None
    if options.live_state is not None:
        explicit_live, live_error = validate_relative(
            options.live_state, "--live-state", destination, reserved=True
        )
        if live_error:
            print("error: %s." % live_error, file=sys.stderr)
            return 2
        if prior_live is not None and not options.force and explicit_live != prior_live:
            print(
                "refused: --live-state %s differs from PROJECT.json live_state %s; use --force to change it."
                % (explicit_live, prior_live),
                file=sys.stderr,
            )
            print("  Nothing written.", file=sys.stderr)
            return 2
    if explicit_live is not None:
        live_state = explicit_live
    elif prior_live is not None:
        live_state = prior_live
    else:
        live_state = "HANDOFF.md"
    live_state, live_error = validate_relative(live_state, "live_state", destination, reserved=True)
    if live_error:
        print("refused: %s." % live_error, file=sys.stderr)
        return 2
    current = destination
    for part in live_state.split("/"):
        current = current / part
        try:
            if (current.exists() or current.is_symlink()) and is_reparse(current):
                print("refused: live_state goes through a link or junction.", file=sys.stderr)
                return 2
        except OSError:
            print("refused: live_state cannot be inspected.", file=sys.stderr)
            return 2
    try:
        if current.exists() and current.is_file() and os.stat(current).st_nlink > 1:
            print("refused: live_state is a hardlinked file.", file=sys.stderr)
            return 2
    except OSError:
        print("refused: live_state cannot be inspected.", file=sys.stderr)
        return 2

    today = datetime.date.today().isoformat()
    month = today[:7]

    # Agent file choice: never overwrite a foreign AGENTS.md, even with --force
    agents_path = destination / "AGENTS.md"
    qdinger_path = destination / "QDINGER.md"
    agents_foreign = agents_path.exists() and not file_owned(agents_path, "markdown")
    qdinger_owned = file_owned(qdinger_path, "markdown")
    if prior_agents == "AGENTS.md" and agents_path.exists() and agents_foreign and not options.force:
        print(
            "refused: PROJECT.json declares agents AGENTS.md but the file is not a Qdinger skeleton; "
            "use --force to rewrite the declaration or fix the file.",
            file=sys.stderr,
        )
        return 2
    if agents_foreign:
        if qdinger_path.exists() and not qdinger_owned:
            print(
                "refused: AGENTS.md and QDINGER.md exist and neither is a Qdinger-1 file.",
                file=sys.stderr,
            )
            return 2
        agent_file = "QDINGER.md"
        write_agents = (not qdinger_path.exists()) or (options.force and qdinger_owned)
    elif prior_agents == "QDINGER.md":
        if qdinger_path.exists() and not qdinger_owned:
            print("refused: QDINGER.md exists and is not a Qdinger-1 file.", file=sys.stderr)
            return 2
        agent_file = "QDINGER.md"
        write_agents = (not qdinger_path.exists()) or (options.force and qdinger_owned)
    elif not agents_path.exists():
        agent_file, write_agents = "AGENTS.md", True
    else:
        agent_file = "AGENTS.md"
        write_agents = options.force

    values = {
        "PROJECT": project,
        "DATE": today,
        "MONTH": month,
        "LIVE_STATE": live_state,
        "AGENT_FILE": agent_file,
    }

    def fill(text):
        return re.sub(
            r"\{\{([A-Z_]+)\}\}",
            lambda match: values.get(match.group(1), match.group(0)),
            text,
        )

    month_rel = "history/%s.md" % month

    def put_would_write(relative, preserve_existing=False, kind="markdown"):
        target = destination / relative
        if target.exists():
            if preserve_existing:
                return False
            if not options.force:
                return False
            return file_owned(target, kind)
        return True

    tool_rel = "tools/check_memory.py"
    tool_target = destination / tool_rel
    write_tool = CHECK_MEMORY.is_file() and (
        not tool_target.exists() or (options.force and file_owned(tool_target, "script"))
    )
    write_project = (not project_path.exists()) or options.force
    write_live = put_would_write(live_state, preserve_existing=True, kind="markdown")
    write_claims = put_would_write("CLAIMS.md", kind="markdown")
    write_negatives = put_would_write("NEGATIVES.md", kind="markdown")
    write_probes = put_would_write("PROBES.md", kind="markdown")
    write_state = options.with_state and put_would_write("STATE.md", kind="markdown")
    write_hook = put_would_write("tools/hooks/pre-commit", kind="script")
    write_history = put_would_write(month_rel, preserve_existing=True, kind="markdown")
    gitignore_will_write = gitignore_action(destination, live_state) != "skip"
    gitattributes_will_write = gitattributes_action(destination) != "skip"

    hard_plan = []
    for relative, will_write in (
        ("PROJECT.json", write_project),
        (agent_file, write_agents),
        (live_state, write_live),
        ("CLAIMS.md", write_claims),
        ("NEGATIVES.md", write_negatives),
        ("PROBES.md", write_probes),
        ("STATE.md", write_state),
        ("tools/check_memory.py", write_tool),
        ("tools/hooks/pre-commit", write_hook),
        (month_rel, write_history),
        (".gitignore", gitignore_will_write),
        (".gitattributes", gitattributes_will_write),
    ):
        if will_write:
            hard_plan.append((relative, True))
    preflight(destination, hard_plan)

    if not dry_run:
        destination.mkdir(parents=True, exist_ok=True)

    created, skipped = [], []

    def put(relative, text, preserve_existing=False, kind="markdown"):
        target = destination / relative
        if target.exists():
            if preserve_existing:
                skipped.append("%s (exists; left untouched)" % relative)
                return False
            if not options.force:
                skipped.append("%s (exists)" % relative)
                return False
            if not file_owned(target, kind):
                skipped.append("%s (exists, not a Qdinger-1 file; left untouched)" % relative)
                return False
        if not dry_run:
            write_text_file(destination, relative, text)
            if relative == "tools/hooks/pre-commit":
                try:
                    os.chmod(str(destination / relative), 0o755)
                except OSError:
                    pass
        created.append(relative)
        return True

    if write_agents:
        if not dry_run:
            write_text_file(destination, agent_file, fill(AGENTS_TEMPLATE))
        if agent_file != "AGENTS.md" and agents_path.exists():
            created.append("%s (instead of AGENTS.md, already taken)" % agent_file)
        else:
            created.append(agent_file)
    else:
        if agent_file == "QDINGER.md" and qdinger_path.exists() and not qdinger_owned:
            skipped.append("%s (exists, not a Qdinger-1 file; left untouched)" % agent_file)
        else:
            skipped.append("%s (exists)" % agent_file)

    put(live_state, fill(HANDOFF_TEMPLATE), preserve_existing=True)
    put("CLAIMS.md", fill(CLAIMS_TEMPLATE))
    put("NEGATIVES.md", fill(NEGATIVES_TEMPLATE))
    put("PROBES.md", fill(PROBES_TEMPLATE))
    if options.with_state:
        put("STATE.md", fill(STATE_TEMPLATE))

    declared = {
        "protocol": PROTOCOL,
        "project": project,
        "live_state": live_state,
        "agents": agent_file,
    }
    if project_path.exists() and not options.force:
        skipped.append("PROJECT.json (exists)")
    else:
        if not dry_run:
            write_text_file(
                destination, "PROJECT.json", json.dumps(declared, indent=2, ensure_ascii=False) + "\n"
            )
        created.append("PROJECT.json")

    if not CHECK_MEMORY.is_file():
        print("warning: missing %s, cannot copy tools/check_memory.py" % CHECK_MEMORY, file=sys.stderr)
        skipped.append("tools/check_memory.py (source missing)")
    else:
        if tool_target.exists() and not options.force:
            skipped.append("tools/check_memory.py (exists)")
        elif tool_target.exists() and not file_owned(tool_target, "script"):
            skipped.append("tools/check_memory.py (exists, not a Qdinger-1 file; left untouched)")
        else:
            if not dry_run:
                copy_tool(destination, tool_rel, CHECK_MEMORY, 0o644)
            created.append("tools/check_memory.py")

    put("tools/hooks/pre-commit", PRE_COMMIT_TEMPLATE, kind="script")
    put(month_rel, fill(HISTORY_TEMPLATE), preserve_existing=True)

    gitignore_status = ensure_gitignore(destination, live_state, dry_run)
    gitattributes_status = ensure_gitattributes(destination, dry_run)

    git_notes = []
    if dry_run:
        git_notes.append("dry run: git configuration and index hooks not changed")
    else:
        code, toplevel, _err = run_process(
            "git", "-C", str(destination), "rev-parse", "--show-toplevel"
        )
        if code != 0 or not toplevel:
            git_notes.append(
                "not a git repo: M0 git sequence: git init; "
                "git config user.name <name>; git config user.email <email>; git add -A; "
                "git config core.hooksPath tools/hooks; "
                "git update-index --chmod=+x -- tools/hooks/pre-commit; "
                'git commit -m "M0: Qdinger-1"; python tools/check_memory.py'
            )
        elif Path(toplevel).resolve() != destination:
            git_notes.append(
                "warning: folder is inside another git repo (%s): core.hooksPath not touched" % toplevel
            )
        else:
            code_cfg, current, _err_cfg = run_process(
                "git", "-C", str(destination), "config", "--get", "core.hooksPath"
            )
            if code_cfg == 0 and current.strip():
                if current.strip() == "tools/hooks":
                    git_notes.append("core.hooksPath already tools/hooks")
                else:
                    git_notes.append(
                        "warning: core.hooksPath already set to %r; left unchanged. "
                        "To use the Qdinger hook: git config core.hooksPath tools/hooks" % current.strip()
                    )
            else:
                code_set, _out, err_set = run_process(
                    "git", "-C", str(destination), "config", "core.hooksPath", "tools/hooks"
                )
                if code_set == 0:
                    git_notes.append("core.hooksPath set to tools/hooks")
                else:
                    git_notes.append("warning: git config core.hooksPath failed: %s" % err_set)
            hook_path = destination / "tools" / "hooks" / "pre-commit"
            if hook_path.is_file() and file_owned(hook_path, "script"):
                code_idx, _out, err_idx = run_process(
                    "git",
                    "-C",
                    str(destination),
                    "update-index",
                    "--add",
                    "--chmod=+x",
                    "--",
                    "tools/hooks/pre-commit",
                )
                if code_idx == 0:
                    git_notes.append("tools/hooks/pre-commit index mode 100755")
                else:
                    git_notes.append("warning: git update-index --chmod=+x failed: %s" % err_idx)

    print("Qdinger-1 -> %s" % destination)
    print("  project: %s   live state: %s   agent: %s" % (project, live_state, agent_file))
    for relative in created:
        print("  created:  %s" % relative)
    for relative in skipped:
        print("  skipped: %s" % relative)
    print("  %s" % gitignore_status)
    print("  %s" % gitattributes_status)
    for note in git_notes:
        print("  %s" % note)
    if dry_run:
        print("\ndry run: nothing was written.")
    else:
        print(
            "\nNow: fill in %s, register in CLAIMS.md/PROBES.md and run python tools/check_memory.py"
            % agent_file
        )
    return 0


def main():
    parser = argparse.ArgumentParser(description="Install the Qdinger-1 protocol in a folder.")
    parser.add_argument("folder", nargs="?", default=".", help="project folder")
    parser.add_argument("--name", help="project name (default: existing value or folder name)")
    parser.add_argument("--live-state", help="live state file (default: existing value or HANDOFF.md)")
    parser.add_argument("--with-state", action="store_true", help="also create STATE.md")
    parser.add_argument(
        "--update-tools",
        action="store_true",
        help="copy only tools/check_memory.py and tools/hooks/pre-commit",
    )
    parser.add_argument("--force", action="store_true", help="overwrite Qdinger-1 protocol files")
    parser.add_argument("--dry-run", action="store_true", help="show without writing")
    options = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        return execute(options)
    except ContainmentError as exc:
        print("error: %s" % exc, file=sys.stderr)
        print("  nothing was written.", file=sys.stderr)
        return 3
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        print(
            "  installation is incomplete; fix the cause and rerun the same command.",
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    sys.exit(main())
