# Q-PROTOCOL

**Self Pedantic Environment** — protocols for general software, GPU/HPC software and research
repositories.

| family | for | protocols |
|---|---|---|
| [`QDev/`](QDev/) | general software repositories | `QBoy` (memory protocol), `MrNavigator` (initial contract author) |
| [`QHPC/`](QHPC/) | GPU / HPC software repositories | `QMan` (memory protocol), `MrContract` (initial contract author) |
| [`QMath/`](QMath/) | mathematical and theoretical research repositories | `Qdinger` (memory protocol), `OpenAimer` (initial contract author) |

QDev and QHPC are two editions of the same engine: QDev calls its pair `QBoy` + `MrNavigator`;
QHPC calls them `QMan` + `MrContract`. The difference is the conventions in each `suite.md`
(stack-agnostic vs GPU/HPC).

Each family writes its own contract file: `DEVhandoff.md` (QDev), `HPChandoff.md` (QHPC),
`MATHhandoff.md` (QMath).

Each folder has its own `README.md` with entry points and commands. Run commands from this
repository root.

## Specialist protocols (extensions)

A specialist protocol is an extension of any memory core (`QBoy`, `QMan` or `Qdinger`): it owns its
own files, ships one check under `tools/checks/` and never duplicates `AGENTS.md`, `HANDOFF.md`,
`PROJECT.json` or `tools/check_memory.py`. The core pre-commit hook runs the staged memory check
first, then every `tools/checks/*.py` in sorted name order.

| folder | for | entry point |
|---|---|---|
| [`QDebug/`](QDebug/) | defect cycle in a software repo: reproduction, evidence/test, status, closure with a regression test | `QDebug/QDEBUG.md`, `QDebug/README.md` |

```bash
python QDebug/install.py <folder> --name <project>   # needs QBoy, QMan or Qdinger already installed
python QDebug/selftest.py                             # QDebug self-test; touches no project
python <project>/tools/checks/qdebug.py [--staged]    # defect registry check: 0 valid, 1 violated, 2 config
```

`QDebug` is installed in this repository too: `BUGS.md` and `tools/checks/qdebug.py` run on every
commit. Its self-test proves in temporary git repositories that a valid registry passes through the
core hook, an invalid fixture blocks the commit naming `tools/checks/qdebug.py`, and the installer
leaves every core file byte-identical.

- `QBoy` (QDev), `QMan` (QHPC) and `Qdinger` install a memory skeleton in a project (`AGENTS.md`,
  `PROJECT.json`, registries) with a pre-commit check; each has a self-test in a temporary folder.
- `MrNavigator` (QDev), `MrContract` (QHPC) and `OpenAimer` (QMath) write the initial contract of a
  new project.
- Subagents are installed in the user scope of the framework, never inside a project repository:
  for OpenCode, `~/.config/opencode/agents/<name>.md`. Whoever clones a project installs their own
  agents and may use another framework; the project repository contains no agent definitions.
- Specialist protocols are extensions: one memory core per repository, extra checks under
  `tools/checks/*.py` run by the core pre-commit hook after the staged memory check, in sorted name
  order; an absent directory is a no-op.
- Local documents never ship; tracked documents are in English.

Requirements: Python 3.8+ and git.
