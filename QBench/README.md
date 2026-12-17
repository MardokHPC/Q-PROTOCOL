# QBench

Comparable benchmark artifact and gate extension for software repositories that already have a
memory core (`QBoy`, `QMan` or `Qdinger`). One declaration (`docs/bench/qbench.json`), committed
raw/comparison artifacts under `docs/bench/`, one deterministic check (`tools/checks/qbench.py`).
It never duplicates `AGENTS.md`, `HANDOFF.md`, `PROJECT.json` or `tools/check_memory.py`, and it
never runs a benchmark in the hook (the runner stays separate).

| file | owns |
|---|---|
| `QBENCH.md` | protocol document: declaration, report and comparison schema, exit codes, install, removal |
| `skeleton/docs/bench/qbench.json` | installed declaration template with the QBench-1 marker and empty benchmark list |
| `skeleton/tools/checks/qbench.py` | installed check: exit 0 conforming, 1 regression or rule violated, 2 configuration error or unsupported comparison |
| `install.py` | additive installer for `docs/bench/qbench.json` and `tools/checks/qbench.py` |
| `selftest.py` | self-test in temporary folders, touching no real project |

## Commands

Run from the Q-PROTOCOL repository root:

```bash
python QBench/install.py <folder>          # install with a memory core already present
python QBench/install.py <folder> --dry-run  # show without writing
python QBench/selftest.py                  # self-test; touches no project
```

After installing, in the project folder:

```bash
python tools/checks/qbench.py              # validate declaration and artifacts in the working tree
python tools/checks/qbench.py --staged     # what the pre-commit hook runs
```

## Proof

`python QBench/selftest.py` creates temporary git repositories with a memory core (QBoy and QMan)
plus QBench, then proves: a valid comparable benchmark passes; a regression against the declared
threshold exits `1`; reports with a different environment, input hash, schema or units exit `2`;
mismatched declaration and stale comparison artifacts are caught; the check reads the staged index
(`--staged`) and not the working tree; valid fixtures commit through the core hook, invalid ones
block the commit naming `tools/checks/qbench.py`; the installer is additive, refuses a missing core
or a foreign file, and leaves every core file byte-identical.
