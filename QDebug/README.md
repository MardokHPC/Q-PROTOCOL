# QDebug

Defect-cycle extension for software repositories that already have a memory core (`QBoy`, `QMan`
or `Qdinger`). One registry (`BUGS.md`), one rule, one deterministic check
(`tools/checks/qdebug.py`). It never duplicates `AGENTS.md`, `HANDOFF.md`, `PROJECT.json` or
`tools/check_memory.py`.

| file | owns |
|---|---|
| `QDEBUG.md` | protocol document: statuses, registry schema, extension contract, install, removal |
| `skeleton/BUGS.md` | installed registry template with the QDebug-1 marker and table header |
| `skeleton/tools/checks/qdebug.py` | installed check: exit 0 valid, 1 rule violated, 2 configuration error |
| `install.py` | additive installer for `BUGS.md` and `tools/checks/qdebug.py` |
| `selftest.py` | self-test in temporary folders, touching no real project |

## Commands

Run from the Q-PROTOCOL repository root:

```bash
python QDebug/install.py <folder> --name <project>    # install with a memory core already present
python QDebug/install.py <folder> --dry-run            # show without writing
python QDebug/selftest.py                              # self-test; touches no project
```

After installing, in the project folder:

```bash
python tools/checks/qdebug.py              # validate BUGS.md against the working tree
python tools/checks/qdebug.py --staged     # what the pre-commit hook runs
```

## Proof

`python QDebug/selftest.py` creates temporary git repositories with a memory core (QBoy, QMan and
Qdinger) plus QDebug, then proves: valid registries pass; an invalid registry (unresolved evidence
or regression pointer, bad status, missing required field) blocks the commit through the core hook
naming `tools/checks/qdebug.py`; the check reads the staged index (`--staged`) and not the working
tree; exit codes are 0/1/2; the installer is additive, refuses a missing core or a foreign file,
and leaves every core file byte-identical.

This repository itself has QDebug installed at the root: `BUGS.md` and `tools/checks/qdebug.py`
run on every commit after the core check.
