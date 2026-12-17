# Q-PROTOCOL

Protocols for engineering and research repositories.

| family | for | protocols |
|---|---|---|
| [`QHPC/`](QHPC/) | GPU / HPC software repositories | `QMan` (memory protocol), `MrContract` (initial contract author) |
| [`QMath/`](QMath/) | mathematical and theoretical research repositories | `Qdinger` (memory protocol), `OpenAimer` (initial contract author) |

Each folder has its own `README.md` with entry points and commands. Run commands from this
repository root.

- `QMan` and `Qdinger` install a memory skeleton in a project (`AGENTS.md`, `PROJECT.json`,
  registries) with a pre-commit check; each has a self-test in a temporary folder.
- `MrContract` and `OpenAimer` write `MASTERHANDOFF.md`, the initial contract of a new project.
- Local documents never ship; tracked documents are in English.

Requirements: Python 3.8+ and git.
