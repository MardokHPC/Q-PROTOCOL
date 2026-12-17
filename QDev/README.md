# QDev

Protocols for general software repositories.

| folder | protocol | entry point |
|---|---|---|
| `QMan/` | memory protocol of a software repo: files, state and measured numbers | `QMan/QMAN.md` |
| `MrContract/` | author of the initial contract (`MASTERHANDOFF.md`) of a new project | `MrContract/MrContract.md` |

## Commands

Run from the Q-PROTOCOL repository root.

```bash
python QDev/QMan/install.py <folder> --name <project>    # install QMan in a project
python QDev/QMan/selftest.py                              # QMan self-test; touches no project
python QDev/MrContract/check_project.py <folder> [--author-email EMAIL] [--json]
```

`check_project.py` runs seven mechanical checks on a project with QMan installed: git author
consistency, local documents out of git, personal data, tracked file language, state check, active
hook, clean tree. It needs a git repository; without `--author-email` it uses the repository-local
`user.email`.

`QDev/MrContract/suite.md` is stack-agnostic: the stack of each project is a decision of its
`MASTERHANDOFF.md` (§3), and its values go in §8. The GPU / HPC conventions live in `QHPC/MrContract/`.
