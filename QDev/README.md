# QDev

## Who it is for / when not

For general software repositories that want one memory core and a written contract before code.
When not: GPU / HPC repositories use QHPC; mathematical and theoretical research repositories use
QMath.

## Start here

Paste this into your agent:

```text
Read the QDev family spec at QDev/MrNavigator/MrNavigator.md from the Q-PROTOCOL checkout (ask me for its path if you cannot find it; the spec is read-only). Follow its method and write the contract for: <2-3 sentences: the idea, or the state of an existing repository>. Project folder: <folder>. Write ONLY the contract (no git, no commit, no code); stop and report in <=10 lines the contract path and the 2-3 heaviest decisions; wait for my explicit go. After my go, the main session (not the contract author) executes the M0 block written in the contract: git init -b main if needed, local git identity, core installer, core.hooksPath tools/hooks, git add -A, git update-index --chmod=+x tools/hooks/pre-commit, first commit through the hook, verification. If any command fails, stop and report the command and the error.
```

## What comes back

`DEVhandoff.md`, the repository started at M0, and a report of at most 10 lines.

## Existing repository

For an existing repository the installers are additive, and `--dry-run` lists what would be created or skipped.

## Extensions after the core

Install these only after QBoy is installed, on request:

- **QDebug** — defect cycle (`BUGS.md`): `python QDebug/install.py <folder> --name <project>`
- **QMeasure** — provenance of `STATE.md` rows (`QMEASURE.json`): `python QMeasure/install.py <folder> --name <project>`
- **QBench** — comparable benchmark declaration and gate (`docs/bench/qbench.json`): `python QBench/install.py <folder>`

## Manual commands (maintainers/agents)

Run from the Q-PROTOCOL checkout; paths are relative to it.

```bash
python QDev/QBoy/install.py <folder> --name <project>               # install QBoy
python QDev/QBoy/install.py <folder> --name <project> --with-state  # also create STATE.md (default: no; STATE.md starts at the first measured number)
python QDev/QBoy/install.py <folder> --name <project> --dry-run     # show what would be created or skipped
python QDev/QBoy/install.py <folder> --update-tools                 # update only tools/check_memory.py and tools/hooks/pre-commit
python QDev/QBoy/selftest.py                                        # QBoy self-test; touches no project
python QDev/MrNavigator/check_project.py <folder> [--author-email EMAIL] [--json]  # check an installed project
```

The installer writes the QBoy core only; extensions are separate installers under `tools/checks/`.
`--update-tools` updates only the core checker and hook and never touches the contract, `AGENTS.md`,
`HANDOFF.md` or extensions.
