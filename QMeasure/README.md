# QMeasure

Measurement-provenance extension for repositories that already have a QBoy-1 (QDev) or QMan-1
(QHPC) memory core. One strict table in `STATE.md`, one QMeasure-owned configuration file
(`QMEASURE.json`), one deterministic check (`tools/checks/qmeasure.py`). It never duplicates
`AGENTS.md`, `HANDOFF.md`, `PROJECT.json`, `tools/check_memory.py` or `STATE.md`. Qdinger already
validates its own `STATE.md` rows and is out of scope for QMeasure-1.

| file | owns |
|---|---|
| `QMEASURE.md` | protocol document: row schema, configuration definitions, exit codes, install, removal |
| `skeleton/QMEASURE.json` | installed configuration template with the QMeasure-1 marker |
| `skeleton/tools/checks/qmeasure.py` | installed check: exit 0 valid, 1 rule violated, 2 configuration error |
| `install.py` | additive installer for `QMEASURE.json` and `tools/checks/qmeasure.py` |
| `selftest.py` | self-test in temporary folders, touching no real project |

## Commands

Run from the Q-PROTOCOL repository root:

```bash
python QMeasure/install.py <folder> --name <project>    # install with a QBoy or QMan memory core
python QMeasure/install.py <folder> --dry-run           # show without writing
python QMeasure/selftest.py                             # self-test; touches no project
```

After installing, in the project folder:

```bash
python tools/checks/qmeasure.py              # validate STATE.md against the working tree
python tools/checks/qmeasure.py --staged     # what the pre-commit hook runs
```

## Proof

`python QMeasure/selftest.py` creates temporary git repositories with a memory core (QBoy and QMan)
plus QMeasure, then proves: a valid `STATE.md` table with a hashed artifact and a declared command
passes; bad date, empty source, altered artifact hash, missing table row and undeclared command
exit `1`; unknown or undefined configuration exits `2`; an absent `STATE.md` is a documented no-op
(exit `0`); a valid fixture passes the commit through the core hook and an invalid fixture blocks
it naming `tools/checks/qmeasure.py`; the check reads the staged index (`--staged`) and not the
working tree; the installer is additive, refuses a missing/unsupported core or a foreign file, and
leaves every core file byte-identical.
