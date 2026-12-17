# QMeasure — measurement provenance for `STATE.md`

> **QMeasure-1 · 17/12/2026.** One strict row schema, one configuration file, one automatic check.
> QMeasure is an extension for repositories with a **QBoy-1** (QDev) or **QMan-1** (QHPC) memory
> core. It owns only its own files (`QMEASURE.json` and `tools/checks/qmeasure.py`) and never
> duplicates or writes `AGENTS.md`, `HANDOFF.md`, `PROJECT.json`, `tools/check_memory.py`,
> `STATE.md` or the core pre-commit hook. Qdinger already validates its own `STATE.md` schema, so
> it is out of scope for QMeasure-1.

## The rule

**A measurement row without date, source, artifact/command link and configuration does not exist.**
Every measured number in `STATE.md` lives in one fixed table with five columns:

```text
| what | value | date | source | configuration |
```

Each data row must have exactly five non-empty cells, with no `|` inside a cell:

- `what`: the measured quantity, plain text, not a placeholder (`—` or `-`);
- `value`: the measured result; it must contain at least one digit (`\d`);
- `date`: a valid ISO date (`YYYY-MM-DD`) on which the measurement was taken;
- `source`: either a raw artifact under `docs/bench/` **with its SHA-256 hash**, or a command
  identifier declared in `QMEASURE.json`;
- `configuration`: an identifier defined in `QMEASURE.json`; a missing identifier or an unknown
  configuration stops the check with exit `2`.

Source forms are fixed:

```text
docs/bench/<relative-path>#sha256=<64 hex digits>    # raw artifact, hash checked
cmd:<command-id>                                      # command declared in QMEASURE.json
```

- The artifact path is relative to the repository root, must stay under `docs/bench/`, must be a
  regular non-empty file, with no `..`, drive, absolute path, symlink/junction/reparse component,
  hardlink or escape. The cited SHA-256 is computed over the raw file bytes, in the staged index
  when `--staged` is used and in the working tree otherwise. A missing file, an empty file, a
  missing hash or a changed artifact violates the rule (exit `1`).
- A `cmd:<command-id>` source resolves only against `commands` in `QMEASURE.json`. The check does
  not execute the command; the command is the declared reproducible procedure for the row.

## Configuration definitions (`QMEASURE.json`)

Configuration and environment definitions live in a single QMeasure-owned tracked file at the
repository root, `QMEASURE.json`:

```json
{
  "protocol": "QMeasure-1",
  "configurations": {
    "cpu-py314": "Windows x64, Python 3.14.8, CPU only, commit 2eb6edc"
  },
  "commands": {
    "pytest": "python -m pytest -q"
  }
}
```

- `configurations` maps each identifier used in the `configuration` column to a non-empty
  environment definition: the machine, runtime, toolchain, hardware and settings the number
  belongs to. The same number on another environment is another number; write the environment
  next to the number through this identifier.
- `commands` maps each identifier accepted after `cmd:` to its command line. Identifiers match
  `[A-Za-z0-9][A-Za-z0-9._-]*`.
- Both sections must be JSON objects. A missing or invalid `QMEASURE.json`, a missing protocol
  marker, an empty definition or an unknown configuration identifier is a configuration error
  (exit `2`), never a warning.
- Why here and not in `PROJECT.json` or the contract: `PROJECT.json` owns machine state (version,
  branch, release, tag, manifest), while QMeasure owns measurement environments and declared
  commands. The contract §8 stays the decision owner for suite conventions and can point to these
  identifiers without copying them. Keeping the definitions in QMeasure's own tracked file gives
  one owner, keeps the check deterministic on the staged index, and lets QMeasure be removed by
  deleting its two files without touching the core's state files.
- `STATE.md` stays owned by QBoy/QMan: it holds the rows, and this extension only validates their
  provenance. A table with the fixed header is located anywhere in `STATE.md`; other tables (for
  example the Identity table) are ignored. More than one table with the fixed header is
  ambiguous and exits `2`.

## The check

`tools/checks/qmeasure.py` is a deterministic local check using Python 3.8+ standard library and
git only; it uses no network, credentials or hardware, never runs a command and runs in the hook
path.

```bash
python tools/checks/qmeasure.py              # working tree
python tools/checks/qmeasure.py --staged     # git index, as the hook runs it
```

Exit codes follow the suite:

- `0`: the `STATE.md` table is valid, every artifact hash matches and every command and
  configuration identifier resolves; also when `STATE.md` is absent from the verified view;
- `1`: a rule is violated (missing or malformed table/row, empty or placeholder field, value
  without a digit, bad date, empty/malformed source, source outside `docs/bench/`, missing or
  empty artifact, artifact hash changed, undeclared command);
- `2`: no verdict can be supported (missing or invalid `QMEASURE.json`, missing protocol marker,
  missing configuration identifier, undefined/empty configuration definition, unknown
  configuration identifier, multiple fixed-header tables, `--staged` outside the repository root).

### If `STATE.md` is absent

QMeasure exits `0` and reports that there is no `STATE.md` to verify. QBoy and QMan state that
`STATE.md` **is not born with the project**: it appears the day the first measurement exists, and
an empty numbers file would be decorative. The QMeasure installer therefore never creates
`STATE.md`, and installing QMeasure on a project before its first measurement must not block
commits. Once `STATE.md` exists, it must contain the fixed table with at least one data row; an
existing `STATE.md` with a missing table or zero data rows exits `1` (missing row). Deleting the
file is a change to the core's state and is not silently prevented here, but the core rules and
review still apply.

When `STATE.md` exists, the table is:

```markdown
## What is measured

| what | value | date | source | configuration |
|---|---|---|---|---|
| matrix multiply throughput | 121.4 GFLOP/s | 2026-12-17 | docs/bench/matmul.txt#sha256=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef | cpu-py314 |
| test suite wall time | 12.3 s | 2026-12-17 | cmd:pytest | cpu-py314 |
```

The check verifies provenance, not truth: it does not compare thresholds, execute commands,
prove that an artifact was produced by the cited command or judge whether a number is good.

## How to install

From the Q-PROTOCOL repository root:

```bash
python QMeasure/install.py <folder> [--name <project>] [--force] [--dry-run]
```

Prerequisites: the folder already has a QBoy-1 or QMan-1 memory core and a pre-commit hook with
the extension dispatcher (use the core installer's `--update-tools` on an older core). A
Qdinger-1 project is refused with exit `2`, because Qdinger validates its own `STATE.md` rows.

- **additive**: writes only `QMEASURE.json` and `tools/checks/qmeasure.py`; a second run skips
  both; `--name` is accepted for symmetry with the other installers and `PROJECT.json` remains
  the owner of the project name;
- `--force` overwrites only QMeasure-1 files (protocol field `"QMeasure-1"` in `QMEASURE.json`,
  `# QMeasure-1` in the check header); a foreign file is refused with exit `2` and nothing is
  written;
- refuses a missing or incomplete memory core, an unsupported core, or a core hook that does not
  run `tools/checks/*.py`, with exit `2` and no writes;
- symlinks, junctions, reparse points, hardlinked targets and escapes stop with exit `3` and
  nothing is written;
- `--dry-run` shows without writing;
- the installer never edits the core hook, `PROJECT.json`, `AGENTS.md`, `HANDOFF.md`,
  `STATE.md`, `tools/check_memory.py` or `.gitignore`; the core hook already runs
  `tools/checks/*.py`.

The folder is ready when the hook is active (`git config core.hooksPath` prints `tools/hooks`;
after a clone run `git config core.hooksPath tools/hooks`) and `QMEASURE.json` defines at least
the configuration identifiers used by `STATE.md`.

## Measuring in practice

1. Record the raw artifact under `docs/bench/` (or declare the reproducing command in
   `QMEASURE.json`).
2. Define the environment in `QMEASURE.json` under `configurations`.
3. Add the row to the fixed table in `STATE.md` with what, value containing the number, ISO date,
   source (artifact path with its SHA-256 hash, or `cmd:<id>`) and configuration identifier.
4. Stage the files and commit. The core hook runs `tools/check_memory.py --staged` first, then
   `tools/checks/qmeasure.py --staged`; a bad date, empty source, changed artifact hash or unknown
   configuration blocks the commit.

## Removing QMeasure

Delete `QMEASURE.json` and `tools/checks/qmeasure.py`. Nothing in the core's state files changes,
`STATE.md` remains the measured-numbers file, and the core hook returns to its no-op for an absent
`tools/checks/`.

## What QMeasure is not

- It is not a benchmark runner, threshold gate or performance comparator.
- It is not a second memory core and does not own version, branch, live state or `PROJECT.json`.
- It does not prove that an artifact was produced by the declared command or that a number is
  correct; it checks the provenance skeleton and raw-byte hashes.
- It does not cover Qdinger projects; an adapter for its existing `STATE.md` row schema is a
  separate decision.
- It does not require any service, network access, credential or dependency beyond Python 3.8+
  and git.

QMeasure-1 — 17/12/2026.
