# AGENTS — Q-PROTOCOL

> Operating contract of the repository. Read at the start of every session. It does not say *what*
> we build (that has its own document): it says **where the truth lives**, **how we work** and
> **what must not be touched**.

Q-PROTOCOL holds the protocols of the Self Pedantic Environment: QDev (QBoy and MrNavigator) for
general software repositories, QHPC (QMan and MrContract) for GPU / HPC repositories, and QMath
(Qdinger and OpenAimer) for mathematical and theoretical research repositories. It is for the
people and agents who initialize, audit and maintain those repositories.

Scope: inside are the protocol documents, templates, checklists, installers, checks and
self-tests of the three families; outside are the projects that use them, QDesign, and any code
that is not part of a protocol.

---

## Where the truth lives (routing)

| need | file | note |
|---|---|---|
| **direction, decisions, standards** | `DEVhandoff.md` | if it exists it is gold: read it at session start, and it wins over any other document on decisions. Never duplicated here |
| **current state** | `HANDOFF.md` | one page, overwritten every session |
| **machine state** | `PROJECT.json` + `tools/check_memory.py` | verify, don't narrate |
| **measured numbers** | `STATE.md` | single source. A number that is not here does not exist |
| chronology | `history/YYYY-MM.md` | appended, never rewritten |
| protocol entry points | `QDev/README.md`, `QHPC/README.md`, `QMath/README.md` | commands and file map of each family |

<!-- DEVhandoff.md vs this file: the contract owns direction, this file owns routing and the
     session protocol. If they disagree on a decision, the contract wins. If they disagree on a
     number, STATE.md wins. One fact, one owner — that is the point of the split. -->

## Session protocol

1. **Start**: `git status -sb`, version, `DEVhandoff.md` if it exists, `HANDOFF.md`. That is enough.
2. **Before quoting a number**: it must be in `STATE.md` with date, source and configuration.
3. **Before measuring**: read the method (where the configuration lives) and the list of retired
   measurements, if there is one.
4. **End**: overwrite `HANDOFF.md`, run `tools/check_memory.py`, commit.

## Invariants (non-negotiable)

- **No personal data and no private environment in tracked files**: no machine path, username,
  personal email or private folder; commits use the repository's noreply identity.
- **Tracked documents are in English**: code, README, docs, templates, checklists, commit messages
  and every tracked document; local contracts follow the same rule and never ship.
- **Every protocol has a self-test**: a protocol change is not done until its self-test passes and
  all `check_project.py` scripts remain green on this repository.
- **One memory core per repository**: QBoy, QMan or Qdinger; specialist protocols are extensions
  and never a second memory core.
- **Agent definitions live in user scope**: subagents are installed in the framework's user folder
  (OpenCode: `~/.config/opencode/agents/<name>.md`), never inside a project repository; whoever
  clones a repository installs their own agents and may use another framework.
- **Installers are additive by default**: nothing is overwritten without `--force` or
  `--update-tools`; protocol code uses Python 3.8+ standard library and git only.

## How it is verified

```bash
python tools/check_memory.py                 # 0 = consistent, 1 = drift
python QDev/QBoy/selftest.py                 # QBoy self-test
python QHPC/QMan/selftest.py                 # QMan self-test
python QMath/Qdinger/selftest.py             # Qdinger self-test
python QDev/MrNavigator/check_project.py .   # 7 checks on this repository
python QHPC/MrContract/check_project.py .    # 7 checks on this repository
python QMath/OpenAimer/check_project.py .    # 7 checks on this repository
```

## Traps already paid for

- Skeleton `.gitignore` ignores `HANDOFF.md` -> `QDev/QBoy/skeleton/HANDOFF.md` and
  `QHPC/QMan/skeleton/HANDOFF.md` are ignored by the root rules -> force-add them with `git add -f`.
- Two memory protocols share `AGENTS.md`, `HANDOFF.md`, `PROJECT.json` and `tools/check_memory.py`
  -> they do not coexist in one repository root -> install one memory core and use extensions for
  the rest.
- `check_project.py` personal-data patterns matched their own source -> construct patterns from
  fragments so the source does not contain the literal paths -> keep the construction.
- Local-document patterns matched tracked skeleton `HANDOFF.md` templates -> the patterns apply at
  the repository root, while the declared `live_state` is still matched at its exact path.
- `core.hooksPath` does not travel with a clone -> after cloning run
  `git config core.hooksPath tools/hooks`; the executable bit travels.
- A tracked document that names `DEVhandoff.md` or `§` in protocol code is a protocol reference,
  not a pointer to a local file; project-facing READMEs name no unpublished local contract.

## Writing conventions

- **One fact, one owner.** Never two tables with the same numbers.
- **Nothing is deleted, things are moved**: chronology to `history/`, old files to `_archive/`.
- **Names do not carry versions**: a folder or a branch called `project-051` will end up holding
  version 0.6, and someone will work on it believing the opposite.
- **Language**: code, README, docs, commit messages and every tracked document are in English.
  The local contract follows the same rule and never ships.
- **Local documents never ship**: `DEVhandoff.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md` stay
  out of git (`.gitignore` enforces it).
- **Git identity is per repository**, never the global one: set `user.name` and `user.email` at init.
