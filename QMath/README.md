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
`Qdinger/QDINGER.md` for the extension contract. The first extension is QDebug:
`python QDebug/install.py <folder> --name <project>` on a project with Qdinger installed (see
`QDebug/README.md` and `QDebug/QDEBUG.md`).

Agent definitions are installed in user scope, never inside a project repository: for OpenCode,
`~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own agents and may
use another framework; the project repository contains no agent definitions.
