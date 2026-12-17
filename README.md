# Q-PROTOCOL

Protocols for general software, GPU/HPC software and research repositories.

| family | for | protocols |
|---|---|---|
| [`QDev/`](QDev/) | general software repositories | `QMan` (memory protocol), `MrContract` (initial contract author) |
| [`QHPC/`](QHPC/) | GPU / HPC software repositories | `QMan` (memory protocol), `MrContract` (initial contract author) |
| [`QMath/`](QMath/) | mathematical and theoretical research repositories | `Qdinger` (memory protocol), `OpenAimer` (initial contract author) |

QDev and QHPC use the same `QMan` memory protocol and the same `MrContract` agent; the difference is
the conventions in each `MrContract/suite.md` (stack-agnostic vs GPU/HPC).

Each folder has its own `README.md` with entry points and commands. Run commands from this
repository root.

- `QMan` (QDev and QHPC) and `Qdinger` install a memory skeleton in a project (`AGENTS.md`,
  `PROJECT.json`, registries) with a pre-commit check; each has a self-test in a temporary folder.
- `MrContract` and `OpenAimer` write `MASTERHANDOFF.md`, the initial contract of a new project.
- Local documents never ship; tracked documents are in English.

Requirements: Python 3.8+ and git.
