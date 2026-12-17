# QDev

General software edition of the Self Pedantic Environment.

Protocols for general software repositories.

| folder | protocol | entry point |
|---|---|---|
| `QBoy/` | memory protocol of a software repo: files, state and measured numbers | `QBoy/QBOY.md` |
| `MrNavigator/` | author of the initial contract (`DEVhandoff.md`) of a new project | `MrNavigator/MrNavigator.md` |

## Commands

Run from the Q-PROTOCOL repository root.

```bash
python QDev/QBoy/install.py <folder> --name <project>    # install QBoy in a project
python QDev/QBoy/selftest.py                              # QBoy self-test; touches no project
python QDev/MrNavigator/check_project.py <folder> [--author-email EMAIL] [--json]
```

`check_project.py` runs seven mechanical checks on a project with QBoy installed: git author
consistency, local documents out of git, personal data, tracked file language, state check, active
hook, clean tree. It needs a git repository; without `--author-email` it uses the repository-local
`user.email`.

`QDev/MrNavigator/suite.md` is stack-agnostic: the stack of each project is a decision of its
`DEVhandoff.md` (§3), and its values go in §8. The GPU / HPC conventions live in `QHPC/MrContract/`.

Specialist protocols are extensions under `tools/checks/*.py`: the core hook runs the staged memory
check first and then each extension in sorted name order; an absent directory is a no-op. See
`QBoy/QBOY.md` for the extension contract. The first extension is QDebug:
`python QDebug/install.py <folder> --name <project>` on a project with QBoy installed (see
`QDebug/README.md` and `QDebug/QDEBUG.md`).

Agent definitions are installed in user scope, never inside a project repository: for OpenCode,
`~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own agents and may
use another framework; the project repository contains no agent definitions.
