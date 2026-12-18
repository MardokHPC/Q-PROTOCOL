# Q-PROTOCOL

Protocols for repositories maintained with AI agents: three independent protocols, chosen by the type of repository.

| type of repository | family (core + author, contract file) | start here |
|---|---|---|
| general software | QDev: QBoy + MrNavigator, `DEVhandoff.md` | [QDev/README.md](QDev/README.md) |
| GPU / HPC software | QHPC: QMan + MrContract, `HPChandoff.md` | [QHPC/README.md](QHPC/README.md) |
| mathematical and theoretical research | QMath: Qdinger + OpenAimer, `MATHhandoff.md` | [QMath/README.md](QMath/README.md) |

Optional extensions after the core: QDebug, QMeasure, QBench; each family page lists the ones it supports.

Every family README is its front door: paste the prompt at the top into your agent.

This repository is itself maintained with QDev: `AGENTS.md`, `PROJECT.json`, `BUGS.md`, `history/` and `tools/` are its internal state, not files the protocols install in a project.

Requirements: Python 3.8+ standard library and git. Licence: MIT (`LICENSE`).
