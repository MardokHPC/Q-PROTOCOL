# QMan — the memory protocol of a software repo

> **QMan-1 · 22/11/2026.** Five rules, four files, one automatic check.
> It depends on no other document: a project can use QMan alone, beside an initial contract, or on a
> repository that has already started. QMan names and changes nothing that is not its own.

## The five rules

1. **One fact, one owner.** Every piece of information has one file that owns it. The others point
   to it. That is how drift starts: the same table in five places, and the oldest wins because
   nobody knows which one is true.
2. **A number without date, source and configuration is not quoted.** If it is not in `STATE.md`
   with those three elements, it does not exist. Measure it, or say it is not there.
3. **`HANDOFF.md` is overwritten, not a diary.** One page: where we are, what is open, the next
   three moves. Chronology goes to `history/`.
4. **The automatic check beats memory.** If a fact can be checked with a command, check it:
   `PROJECT.json` declares the state, `tools/check_memory.py` compares it with reality, the
   `pre-commit` runs it by itself.
5. **Nothing is deleted; things are moved.** Chronology to `history/`, retired measurements to a
   blacklist, old files to `_archive/`.

## Files and who owns what

| file | owns | when it is written |
|---|---|---|
| `AGENTS.md` (or the name in `"agents"`) | routing, session protocol, invariants, traps | almost never: it is the operating contract |
| `HPChandoff.md` (if it exists) | **direction, decisions, project standards** | when a decision changes: it is updated, and §0 says what changed |
| `HANDOFF.md` | live state: version, done, open, next 3 moves | **at every end of session, overwritten** |
| `PROJECT.json` | machine state: version, branch, release commit, tag, manifest, image | at every release |
| `STATE.md` | measured numbers | when a number is born to defend |
| `history/YYYY-MM.md` | chronology | appended, never rewritten |
| optional notes file (if you use one) | decisions and lessons | when a decision is born |

`STATE.md` **is not born with the project**: it appears the day the first measurement exists. An
empty numbers file is the first decorative thing one writes and the last one updated.

**`HPChandoff.md` is gold.** If it exists, it is the first document to read: it says what we
build, with which conventions and in what order. QMan does not duplicate it and does not write it —
it is not QMan's — but it puts it at the top of the routing and in the session protocol. On
contradiction it wins on decisions; numbers stay with `STATE.md`. One fact, one owner: even when
the fact is big.

## How to install

From the repository root:

```bash
python QHPC/QMan/install.py <folder> --name <project>
```

- **additive**: overwrites nothing that exists; prints what it created and what it skipped;
- **`.gitignore`**: creates it if missing; if it exists, **appends** the block of local documents
  (`HPChandoff.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md`) without touching the project's rules;
- **`.gitattributes`**: creates it or appends the hook rule (`tools/hooks/* text eol=lf`), so the hook
  stays LF across checkouts even with `core.autocrlf=true`;
- if `AGENTS.md` already exists, the skeleton goes to **`QMAN.md`** and `PROJECT.json` declares it in
  `"agents"`: the project's file is not touched and the operating contract exists anyway;
- `--dry-run` shows without writing;
- `--live-state HANDOFF.md` writes the live state at that path: a relative path inside the folder, not
  a reserved name or under `tools/` or `history/`;
- `--force` overwrites existing files, and is the only way to do so;
- `--with-state` also creates `STATE.md`;
- `--version`, `--branch` so they are not guessed;
- `--update-tools` needs an existing valid `PROJECT.json`; it copies only `tools/check_memory.py` and
  `tools/hooks/pre-commit`, updates `.gitattributes` and never touches the other files; use it to
  update the checker and the hook, not `--force`;
- if the folder is the root of a git repo, the installer sets `core.hooksPath` (unless another value is
  already set) and puts the hook in the index with mode 100755; inside a parent repo it leaves the
  parent alone; if it is not a repo, it prints the command to run when it becomes one. After a clone,
  rerun `git config core.hooksPath tools/hooks` (config does not travel with the clone; the executable
  bit does).
- The hook runs `python tools/check_memory.py --staged` from the repo root on the git index, then
  every extension check in `tools/checks/*.py` on the same index; if no working Python 3 is found
  (`python3`, `python`, `py -3`) it blocks the commit.

## The three ways to use it

| scenario | what changes |
|---|---|
| **QMan alone** | `AGENTS.md` also holds the invariants. It is the default: nothing else is needed |
| **QMan + an initial contract** | the contract is gold and lives outside git: `AGENTS.md` points to it in one line and does not copy it. The only possible overlap is the invariants: whoever owns them writes them. The decision belongs to the project, not the protocol |
| **already-started project** | `--dry-run` shows the gaps; the installation writes only those. If the state already lives in another file, `--live-state` points there and nobody renames anything |

## Extensions (`tools/checks/`)

QMan is the single memory core of a repository; specialist protocols are extensions, never a second
core. The pre-commit hook is the only entry point: it first runs `python tools/check_memory.py
--staged` on the git index, then, if `tools/checks/` exists, every `tools/checks/*.py` in sorted name
order with `--staged`, from the repository root and with the same Python 3 interpreter. Any non-zero
exit from the core or from an extension blocks the commit and names the failing script; an absent or
empty `tools/checks/` directory is a no-op. The core check stays first and unchanged.

An extension:

- owns only its own namespaced files and never `AGENTS.md`, `HANDOFF.md`, `PROJECT.json` or
  `tools/check_memory.py`;
- puts its check at `tools/checks/<name>.py` with exit `0` pass, `1` violated rule or threshold, `2`
  verdict that cannot be supported; configuration errors are non-zero and never warnings;
- never writes the core's state files from the hook;
- runs in the hook without network, credentials or hardware, using Python 3.8+ standard library and
  git only.

## Maintenance

- The protocol has a **version** (`QMan-1`) and projects declare it in `PROJECT.json`:
  that is how you know which are behind without guessing.
- **One `tools/check_memory.py` only.** If every project has a modified copy, at the first bug five
  get fixed. The file is copied unchanged; the differences are declared in the JSON.
- **The template tests itself**: `python QHPC/QMan/selftest.py` mounts its cases in a temporary
  folder and touches no project. `--keep` leaves the folder to look at.
- If the method changes, change it here and bump the version. No exceptions are appended.

## What QMan is not

- It is not a project contract and it does not say what to build.
- It is not a diary and not a changelog: those have their own files.
- It does not require any notes system, nor git beyond any repo, nor Python beyond 3.8.
- It does not touch anything outside the folder in which it is installed.
