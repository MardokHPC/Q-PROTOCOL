# AGENTS — {{PROJECT}}

> Operating contract of the repository. Read at the start of every session. It does not say *what*
> we build (that has its own document): it says **where the truth lives**, **how we work** and
> **what must not be touched**.

{{BRIEF_DESCRIPTION}}

Scope: <to fill in — what is inside and what is outside, in one line>.

---

## Where the truth lives (routing)

| need | file | note |
|---|---|---|
| **direction, decisions, standards** | `MASTERHANDOFF.md` | if it exists it is gold: read it at session start, and it wins over any other document on decisions. Never duplicated here |
| **current state** | `{{LIVE_STATE}}` | one page, overwritten every session |
| **machine state** | `PROJECT.json` + `tools/check_memory.py` | verify, don't narrate |
| **measured numbers** | `STATE.md` | single source. A number that is not here does not exist |
| what changed | `CHANGELOG.md` | <to fill in or delete the row> |
| what comes next | `ROADMAP.md` | <to fill in or delete the row> |
| chronology | `history/YYYY-MM.md` | appended, never rewritten |
| decisions and lessons | a notes file outside the repo, if you use one | <to fill in or delete the row> |

<!-- MASTERHANDOFF.md vs this file: the contract owns direction, this file owns routing and the
     session protocol. If they disagree on a decision, the contract wins. If they disagree on a
     number, STATE.md wins. One fact, one owner — that is the point of the split. -->

## Session protocol

1. **Start**: `git status -sb`, version, `MASTERHANDOFF.md` if it exists, `{{LIVE_STATE}}`. That is enough.
2. **Before quoting a number**: it must be in `STATE.md` with date, source and configuration.
3. **Before measuring**: read the method (where the configuration lives) and the list of retired
   measurements, if there is one.
4. **End**: overwrite `{{LIVE_STATE}}`, run `tools/check_memory.py`, commit.

## Invariants (non-negotiable)

<!-- The real ones: things that, if violated, invalidate work already done or data already produced.
     If they are written in another document (the contract), this section is a pointer, not a copy. -->

- <to fill in>
- <to fill in>

## How it is verified

```bash
python tools/check_memory.py     # 0 = consistent, 1 = drift
```

<!-- Add the commands that prove the project does what it says: build, test, hash of an artifact,
     an environment check. Three lines, not twenty. -->

## Traps already paid for

<!-- Only things that really cost time. One line each: symptom -> cause -> fix. -->

- <to fill in>

## Writing conventions

- **One fact, one owner.** Never two tables with the same numbers.
- **Nothing is deleted, things are moved**: chronology to `history/`, old files to `_archive/`.
- **Names do not carry versions**: a folder or a branch called `project-051` will end up holding
  version 0.6, and someone will work on it believing the opposite.
- **Language**: code, README, docs, commit messages and every tracked document are in English.
  The local contract follows the same rule and never ships.
- **Local documents never ship**: `MASTERHANDOFF.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md` stay
  out of git (`.gitignore` enforces it).
- **Git identity is per repository**, never the global one: set `user.name` and `user.email` at init.
