# QMath

Research edition of the Self Pedantic Environment.

Protocols for mathematical and theoretical research repositories.

| folder | protocol | entry point |
|---|---|---|
| `OpenAimer/` | author of the initial contract (`MATHhandoff.md`) of a research project: skeleton, checklist, agent | `OpenAimer/OpenAimer.md`, `OpenAimer/template.md`, `OpenAimer/checklist.md` |
| `Qdinger/` | memory protocol of a research repo: claims, negatives, probes, numbers | `Qdinger/QDINGER.md` |

## Commands

Run from the Q-PROTOCOL repository root.

```bash
python QMath/Qdinger/install.py <folder> --name <project> [--with-state]    # install Qdinger
python QMath/Qdinger/selftest.py                                            # Qdinger self-test
```

Specialist protocols are extensions under `tools/checks/*.py`: the core hook runs the staged memory
check first and then each extension in sorted name order; an absent directory is a no-op. See
`Qdinger/QDINGER.md` for the extension contract. A QMath project with Qdinger installed can add:

- **QDebug** — defect cycle (`BUGS.md`): `python QDebug/install.py <folder> --name <project>`; see
  `QDebug/README.md` and `QDebug/QDEBUG.md`.
- **QBench** — comparable benchmark declaration and gate (`docs/bench/qbench.json`):
  `python QBench/install.py <folder>`; see `QBench/README.md` and `QBench/QBENCH.md`.

QMeasure is not available for Qdinger: Qdinger already validates its own `STATE.md` rows (five-column
schema `what | value | date | source | configuration`), and the QMeasure installer refuses a
Qdinger-1 core.

Agent definitions are installed in user scope, never inside a project repository: for OpenCode,
`~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own agents and may
use another framework; the project repository contains no agent definitions. OpenAimer inspects the
subagents available in user scope and lists the 2-5 chosen for the project in `§8.1` of the
contract (or fewer with the reason; none is stated in `§0`), and the adversarial review calls a real
reviewer subagent named in the contract, or `§0` records `adversarial review not performed`.
