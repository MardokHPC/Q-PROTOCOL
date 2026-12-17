# QDebug — the defect cycle of a software repo

> **QDebug-1 · 17/12/2026.** One registry, one rule, one automatic check.
> QDebug is an extension: it needs one memory core (QBoy, QMan or Qdinger) in the same repository
> and owns only its own files. It never duplicates or writes `AGENTS.md`, `HANDOFF.md`,
> `PROJECT.json`, `tools/check_memory.py`, the registries of Qdinger or the core pre-commit hook.

## The rule

**A defect without status and evidence does not exist.** Every defect lives in `BUGS.md` with an
ID, a status and the evidence that status promises: reproduction, evidence/test, state, closure
with a regression test.

| status | meaning | required fields |
|---|---|---|
| `open` | reported, not reproduced yet | `symptom` and `date`; `reproduction`, `evidence`, `regression` may be `—` |
| `reproduced` | reproduced with a visible test or artifact | `reproduction` (command or `path[:line]`) and `evidence` (`path[:line]`); `regression` may be `—` |
| `closed` | fix verified by a regression test | `reproduction`, `evidence` and `regression` (`path[:line]`); both pointers resolve |

The registry table is fixed:

```text
| id | symptom | status | reproduction | evidence | regression | date |
```

- `id`: `B-xx` (two or more digits), unique, never reused; rows are appended at the bottom.
- `status`: one of `open`, `reproduced`, `closed`.
- `date`: ISO date (`YYYY-MM-DD`) of the last status change.
- `reproduction`: the command or pointer that shows the defect; not `—` from `reproduced` on.
- `evidence`: a `path[:line]` pointer to a test or artifact; required from `reproduced` on.
- `regression`: a `path[:line]` pointer to the regression test; required when `closed`.
- No `|` inside table cells. Pointers are relative to the repository root, with no `..`, drive,
  symlink/junction/hardlink component or escape.
- The pre-commit hook runs `tools/checks/qdebug.py --staged`, so pointers resolve in the git index
  of the commit; run the check without `--staged` to resolve them in the working tree.

## The check

`tools/checks/qdebug.py` is a deterministic local check using Python 3.8+ standard library and git
only; it uses no network, credentials or hardware and runs in the hook path.

```bash
python tools/checks/qdebug.py              # working tree
python tools/checks/qdebug.py --staged     # git index, as the hook runs it
```

Exit codes follow the suite:

- `0`: `BUGS.md` is a valid registry and every required pointer resolves;
- `1`: a rule is violated (bad ID, duplicate ID, invalid status, malformed row, bad date, missing
  required field, unresolved or out-of-range pointer);
- `2`: no verdict can be supported (missing `BUGS.md`, missing QDebug marker or table, `--staged`
  outside the repository root, unreadable configuration); configuration errors never warn.

It checks the registry skeleton and the existence of the cited lines: it does not run the
reproduction command, does not execute tests and does not prove that a bug is fixed. The test run
remains the project's own evidence; the check makes the evidence pointer and the cycle mechanical.

## How to install

From the Q-PROTOCOL repository root:

```bash
python QDebug/install.py <folder> --name <project> [--force] [--dry-run]
```

Prerequisites: the folder already has a memory core (`QBoy-1`, `QMan-1` or `Qdinger-1`) and a
pre-commit hook with the extension dispatcher (use the core installer's `--update-tools` on an
older core).

- **additive**: writes only `BUGS.md` and `tools/checks/qdebug.py`; a second run skips both;
- `--force` overwrites only QDebug-1 files (marker `<!-- QDebug-1 -->` in `BUGS.md`, `# QDebug-1`
  in the check); a foreign `BUGS.md` or check is refused and nothing is written;
- refuses a missing or incomplete memory core, or a core hook that does not run `tools/checks/*.py`,
  with exit `2` and no writes;
- symlinks, junctions, reparse points, hardlinked targets and escapes stop with exit `3` and
  nothing is written;
- `--dry-run` shows without writing;
- the installer never edits the core hook, `PROJECT.json`, `AGENTS.md`, `HANDOFF.md`,
  `tools/check_memory.py` or the `.gitignore`; the core hook already runs `tools/checks/*.py`.

The folder is ready when the hook is active (`git config core.hooksPath` prints `tools/hooks`; after
a clone run `git config core.hooksPath tools/hooks`). A project without `tools/checks/` is
unchanged; the core hook treats an absent directory as a no-op.

## The cycle in practice

1. Add an `open` row in `BUGS.md` with the symptom and date; stage and commit.
2. Reproduce the defect and add a test or artifact that shows it; change the row to `reproduced`
   with the reproduction command and `evidence` as `path[:line]`; stage both and commit. The hook
   blocks the commit if the evidence pointer does not resolve in the staged index.
3. Fix the defect and add a regression test; change the row to `closed` and point `regression` at
   the regression test; stage and commit. The hook blocks a `closed` row without a resolving
   regression pointer.

If a later commit removes or breaks a cited line, the hook blocks it until `BUGS.md` is updated.

## Removing QDebug

Delete `BUGS.md` and `tools/checks/qdebug.py`. Nothing in the core's state files changes, and the
core hook returns to its no-op for an absent `tools/checks/`.

## What QDebug is not

- It is not a test runner, issue tracker, diary or changelog.
- It is not a second memory core and does not own version, branch, live state or measured numbers.
- It does not prove the truth of a symptom, the quality of a test or the correctness of a fix.
- It does not require any service, network access, credential or dependency beyond Python 3.8+ and
  git.

QDebug-1 — 17/12/2026.
