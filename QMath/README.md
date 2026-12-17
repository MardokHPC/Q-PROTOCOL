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

Agent definitions are installed in user scope, never inside a project repository: for OpenCode,
`~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own agents and may
use another framework; the project repository contains no agent definitions.
