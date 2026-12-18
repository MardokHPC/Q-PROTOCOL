# QMath

## Who it is for / when not

For mathematical and theoretical research repositories. Qdinger (memory core) comes first; OpenAimer
writes the contract after it. When not: general software repositories use QDev; GPU / HPC
repositories use QHPC.

## Start here

Paste this into your agent:

```text
Read the QMath family spec at QMath/OpenAimer/OpenAimer.md from the Q-PROTOCOL checkout (ask me for its path if you cannot find it; the spec is read-only). Follow its method and write the contract for: <2-3 sentences: the question, or the state of an existing research repository>. Project folder: <folder>. Write ONLY the contract (no git, no commit, no code); stop and report in <=10 lines the contract path and the 2-3 heaviest decisions; wait for my explicit go. After my go, the main session (not the contract author) executes the M0 block written in the contract: git init -b main if needed, local git identity, core installer, core.hooksPath tools/hooks, git add -A, git update-index --chmod=+x tools/hooks/pre-commit, first commit through the hook, verification. If any command fails, stop and report the command and the error.
```

## What comes back

`MATHhandoff.md`, the repository started at M0 (Qdinger installed), and a report of at most 10 lines.

## Existing repository

For an existing repository the installers are additive, and `--dry-run` lists what would be created or skipped.

## Extensions after the core

Install these only after Qdinger is installed, on request:

- **QDebug** — defect cycle (`BUGS.md`): `python QDebug/install.py <folder> --name <project>`
- **QBench** — comparable benchmark declaration and gate (`docs/bench/qbench.json`): `python QBench/install.py <folder>`
- **QMeasure** is not available for QMath: Qdinger validates its own `STATE.md` rows, and QMeasure refuses a Qdinger-1 core.

## Manual commands (maintainers/agents)

Run from the Q-PROTOCOL checkout; paths are relative to it.

```bash
python QMath/Qdinger/install.py <folder> --name <project>               # install Qdinger
python QMath/Qdinger/install.py <folder> --name <project> --with-state  # also create STATE.md (default: no; STATE.md starts at the first measured number)
python QMath/Qdinger/install.py <folder> --name <project> --dry-run     # show what would be created or skipped
python QMath/Qdinger/install.py <folder> --update-tools                 # update only tools/check_memory.py and tools/hooks/pre-commit
python QMath/Qdinger/selftest.py                                        # Qdinger self-test; touches no project
python QMath/OpenAimer/check_project.py <folder> [--author-email EMAIL] [--json]  # check an installed project
```

Qdinger is the core and is installed first; OpenAimer writes only the contract and does not install
anything. The installer writes the Qdinger core only; extensions are separate installers under
`tools/checks/`. `--update-tools` updates only the core checker and hook and never touches the
contract, `AGENTS.md`, `HANDOFF.md`, registries or extensions.
