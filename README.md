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
