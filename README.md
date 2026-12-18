# Q-PROTOCOL

Q-PROTOCOL is the public source repository of `qp` and of the protocols it executes (QDev, QHPC, QMath, and the extensions QDebug, QMeasure, QBench). It is not itself an installation of a protocol: cloning this repository installs nothing in it and no protocol layer is tracked here.

## The stealth model

`qp` is installed once per user or machine from a Q-PROTOCOL checkout:

```bash
python install_qp.py
qp --version
```

It requires no package manager and no PyPI; it writes nothing until it is invoked in a repository.
With `uv` or `pipx` instead, run `uv tool install .` or `pipx install .` from the checkout; the
command is `qp` either way.

The installer also writes the **Q-PROTOCOL auto-discovery rule** to the user configs of OpenCode
(`~/.config/opencode/AGENTS.md`), Claude Code (`~/.claude/CLAUDE.md`) and Cursor
(`~/.cursor/rules/q-protocol-auto-discovery.mdc`): a marked block that tells the agent to read
`QAGENTS.md` when it exists at the repository root. It is additive and idempotent;
`--no-agent-rules` skips it and `--rules-only` applies only the rules.

In a clone, `qp init qdev|qhpc|qmath` creates a local, private layer in the working tree with Q-prefixed files: the working contract `QAGENTS.md`, the declaration `QPROJECT.json`, the live state `QHANDOFF.md` and `QVERSION` only when the project has no tracked `VERSION` (QMath also installs its registries `QCLAIMS.md`, `QNEGATIVES.md`, `QPROBES.md`). Run `qp init` with no family in a terminal to pick interactively: it shows `1 qdev`, `2 qhpc`, `3 qmath`, then the compatible sub-protocols (`1 qdebug`, `2 qmeasure`, `3 qbench`; `q` installs all compatible, `0` none, `x` cancels; comma-separated numbers work). Passing the family skips the menu; agents and scripts should pass it (`--interactive` forces the menu). The contract author writes the family contract (`QDEVhandoff.md`, `QHPChandoff.md` or `QMATHhandoff.md`), and `QSTATE.md` is not created by init: it appears with the first measurement. The layer is excluded from git through a marked block in `<git-common-dir>/info/exclude`, the file-name mapping is stored per worktree, and the hook lives in `<git-common-dir>/qprotocol/hooks` with an absolute local `core.hooksPath`.

Nothing enters git: no protocol file is tracked or committed, the repository keeps only the project's files, and the layer is not repo memory and gives no guarantee to collaborators or other clones. A pre-commit hook runs `qp check --staged` and blocks a commit that violates the declared state; bypassing it is a local choice. `qp verify` checks the installation, and `qp status`, `qp restore` and `qp uninstall` maintain or remove the layer.

Existing hooks are chained, never disabled: `qp init` proxies every standard Git hook to what Git would run without qp, runs its own staged check after the delegate `pre-commit` succeeds, and `qp uninstall` restores the previous setup. If another tool overwrites `core.hooksPath`, `qp verify` reports the failure and rerunning `qp init <family>` re-chains.

## Three doors: pick one family

| type of repository | family: core + contract author | Q contract file | start here |
|---|---|---|---|
| general software | QDev: QBoy + MrNavigator | `QDEVhandoff.md` | [QDev/README.md](QDev/README.md) |
| GPU / HPC software | QHPC: QMan + MrContract | `QHPChandoff.md` | [QHPC/README.md](QHPC/README.md) |
| mathematical and theoretical research | QMath: Qdinger + OpenAimer | `QMATHhandoff.md` | [QMath/README.md](QMath/README.md) |

Each family README is its front door: install `qp`, run `qp init <family>` in the clone, then paste the contract prompt into your agent. For a new project run `git init -b main` and set the local git identity before `qp init`; on an existing clone go straight to `qp init`. The contract author writes only the contract file and stops; after the user's go the main session runs `qp verify`, and commits are the project's own, made through the pre-commit hook when there is something to commit (never a protocol commit).

## Why the Q prefix

Every file of the local layer starts with `Q`: `QAGENTS.md`, `QPROJECT.json`, `QHANDOFF.md`, `QDEVhandoff.md` / `QHPChandoff.md` / `QMATHhandoff.md`, `QVERSION` (only when the project has no tracked `VERSION`), `QSTATE.md`, `QCLAIMS.md`, `QNEGATIVES.md`, `QPROBES.md`, `QBUGS.md`, `QMEASURE.json`, `Qbench/...`. The prefix avoids clashes with files a project already has (for example its own `VERSION`, its own bug list or state notes), which are never touched or renamed, and with future upstream files. A taken name gets another `Q`, and the resolved mapping is recorded per worktree; ownership is validated by the protocol marker, not by the name.

## Extensions after the core

Installed only after a core exists, on request with `qp add qdebug|qmeasure|qbench [--dry-run]`:

| extension | role | local files | compatible cores |
|---|---|---|---|
| [QDebug](QDebug/README.md) | defect cycle | `QBUGS.md` | QDev, QHPC, QMath |
| [QMeasure](QMeasure/README.md) | measurement provenance | `QMEASURE.json` (validates `QSTATE.md` rows) | QDev, QHPC (not QMath) |
| [QBench](QBench/README.md) | local benchmark declaration and coherence check | `Qbench/qbench.json`, `Qbench/<id>/{baseline,candidate,comparison}.json` | QDev, QHPC, QMath |

`qp` enforces compatibility and executes every installed extension check in `qp check`.

## Requirements and licence

Python 3.8+ standard library and git. No network, no package manager, no third-party dependency; checks never run your tests or benchmarks.

Licence: MIT (`LICENSE`).
