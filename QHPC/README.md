# QHPC

GPU / HPC software edition of the Self Pedantic Environment.

Protocols for GPU / HPC software repositories.

| folder | protocol | entry point |
|---|---|---|
| `QMan/` | memory protocol of a software repo: files, state and measured numbers | `QMan/QMAN.md` |
| `MrContract/` | author of the initial contract (`HPChandoff.md`) of a new project | `MrContract/MrContract.md` |

## Commands

Run from the Q-PROTOCOL repository root.

```bash
python QHPC/QMan/install.py <folder> --name <project>    # install QMan in a project
python QHPC/QMan/selftest.py                              # QMan self-test; touches no project
python QHPC/MrContract/check_project.py <folder> [--author-email EMAIL] [--json]
```

`check_project.py` runs seven mechanical checks on a project with QMan installed: git author
consistency, local documents out of git, personal data, tracked file language, state check, active
hook, clean tree. It needs a git repository; without `--author-email` it uses the repository-local
`user.email`.

Specialist protocols are extensions under `tools/checks/*.py`: the core hook runs the staged memory
check first and then each extension in sorted name order; an absent directory is a no-op. See
`QMan/QMAN.md` for the extension contract. A QHPC project with QMan installed can add:

- **QDebug** — defect cycle (`BUGS.md`): `python QDebug/install.py <folder> --name <project>`; see
  `QDebug/README.md` and `QDebug/QDEBUG.md`.
- **QMeasure** — provenance of `STATE.md` rows (`QMEASURE.json`): `python QMeasure/install.py <folder>
  --name <project>`; see `QMeasure/README.md` and `QMeasure/QMEASURE.md`. It validates the fixed
  five-column table `what | value | date | source | configuration`.
- **QBench** — comparable benchmark declaration and gate (`docs/bench/qbench.json`):
  `python QBench/install.py <folder>`; see `QBench/README.md` and `QBench/QBENCH.md`.

Agent definitions are installed in user scope, never inside a project repository: for OpenCode,
`~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own agents and may
use another framework; the project repository contains no agent definitions. MrContract inspects
the subagents available in user scope and lists the 2-5 chosen for the project in `§8.1` of the
contract (or fewer with the reason; none is stated in `§0`), and the adversarial review calls a real
reviewer subagent named in the contract, or `§0` records `adversarial review not performed`.
