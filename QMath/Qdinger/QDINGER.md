# Qdinger — the memory protocol of a research repo

> **Qdinger-1 · 16/12/2026.** Five rules, three registries, one automatic check.
> It depends on no other document: a project can use Qdinger alone, beside an initial
> contract, or on a repo that has already started. Qdinger names and changes nothing
> that is not its own.

## The five rules

1. **One fact, one owner.** Every piece of information has one file that owns it; the others
   point to it. A fact duplicated in two places has no owner: only a random winner.
2. **A claim without status and source does not exist.** Every proposition lives in `CLAIMS.md`
   with one of the five statuses and a resolvable source; a number without date, source and
   configuration lives only in `STATE.md`. A mention elsewhere is a quotation, not a source.
3. **`HANDOFF.md` is overwritten, not told.** One page: where we are, what is open, the next three
   moves. Chronology goes to `history/`, appended, never rewritten.
4. **The automatic check beats memory — and checks only the skeleton.** `PROJECT.json` declares,
   `tools/check_memory.py` compares, the `pre-commit` runs `--staged` on the git index. It does not
   claim to verify the truth of a proof or a source.
5. **Nothing is deleted; what dies stays on the record.** Chronology in `history/`, refutations
   and dead routes in `NEGATIVES.md`, probes in `PROBES.md`, old files in `_archive/`.

## Files and who owns what

| file | owns | when | git |
|---|---|---|---|
| `AGENTS.md` (or `QDINGER.md` if AGENTS.md is foreign, declared in `agents`) | routing, session protocol, invariants, traps | almost never | yes |
| `MATHhandoff.md` (if it exists) | direction, decisions, standards; §14 amendments | written by the contract; then §14 only | **no** (local, ignored) |
| `HANDOFF.md` (or the `live_state` path) | live state: where we are, open, next 3 | end of session, overwritten | **no** (local, ignored) |
| `PROJECT.json` | machine state: `protocol`, `project`, `live_state`, `agents` only | installer | yes |
| `CLAIMS.md` | claim registry (`C-xx`, claim, status, date, source) | whoever changes a status | yes |
| `NEGATIVES.md` | negative registry (`N-xx`, what died, evidence, why it died, date) | when something dies | yes |
| `PROBES.md` | probe registry (`P-xx`, question, claim, gate, kill, budget, status, outcome) | pre-registration and closure | yes |
| `STATE.md` | measured numbers, table `what | value | date | source | configuration` | with `--with-state` or at the first measurement | yes |
| `history/YYYY-MM.md` | chronology, appended, never rewritten | end of session | yes |
| `tools/check_memory.py`, `tools/hooks/pre-commit` | check and block | installer / `--update-tools` | yes |

`STATE.md` is not born on its own: it appears with `--with-state` or on the day of the first
measurement. Every data row needs an ISO date, a value containing a digit, a source and a
configuration; a pointer `STATE.md:line` must name a data row, never the header.

**`MATHhandoff.md` is gold.** If it exists, it is the first document to read: it says what we
build, with which conventions and in what order. Qdinger does not duplicate, write or declare it;
it lives as a local ignored file. A clean clone without `MATHhandoff.md` and without the
ignored live state stays green; `MATHhandoff.md` must never be tracked in git (the verifier
fails if it is). On contradiction the contract wins on decisions and scope (unless a more recent
§14); numbers stay with `STATE.md`, claim status with `CLAIMS.md`, machine facts with
`PROJECT.json` + `check_memory.py`.

## How to install

From the Q-PROTOCOL repository root:

```bash
python QMath/Qdinger/install.py <folder> --name <project> [--with-state]
```

- **additive**: creates only gaps; never overwrites a foreign `AGENTS.md` (no exact ownership
  marker), even with `--force`: the skeleton goes to `QDINGER.md` and `agents` declares it;
- **`.gitignore`** is created or the local-document block is appended; the block includes
  `MATHhandoff.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md` and the effective `live_state`,
  respects the existing line endings and is idempotent through its Qdinger marker; changing
  `live_state` with `--force` adds the new path to the existing block while the old file stays;
- **`.gitattributes`** is created or updated additively with `tools/hooks/* text eol=lf`, so the
  hook stays LF across checkouts even with `core.autocrlf=true`;
- `--with-state` also creates `STATE.md`; `--dry-run` shows without writing;
- `--live-state FILE` must be a relative path inside the folder, with no `..`, drive, leading
  slash, symlink/junction component or hardlink target, no component ending with a dot or space,
  no `.git` component, not starting with `!` or `#`, and not a reserved name (`PROJECT.json`, `CLAIMS.md`,
  `NEGATIVES.md`, `PROBES.md`, `STATE.md`, `.gitignore`, `.gitattributes`, `AGENTS.md`,
  `QDINGER.md`, `MATHhandoff.md`), nor under `tools/` or `history/`; invalid values stop with
  exit 2 and no writes. Without `--force`, a different `--live-state` from the declared one stops
  with exit 2;
- a second run without `--name` or `--live-state` reuses the values in `PROJECT.json`;
- if the folder declares another protocol in `PROJECT.json` and no Qdinger `PROJECT.json` exists,
  it stops with exit 2 without writing; `--force`
  is the only way to replace protocol files. It rewrites protocol skeletons (registries included),
  except an existing `live_state` file and `history/*.md` (left untouched), and never overwrites a
  foreign file (no exact ownership marker) or a file reached through a link/junction/hardlink;
- in the git root it sets `core.hooksPath tools/hooks` (if unset), never overwrites a different
  existing value, and adds `tools/hooks/pre-commit` with index mode 100755; inside a parent repo
  it leaves the parent configuration alone; with no git it prints the full M0 git sequence;
  after a clone, rerun `git config core.hooksPath tools/hooks` (config does not travel with the
  clone; the executable bit does);
- `--update-tools` needs an existing valid `PROJECT.json`; it copies only `tools/check_memory.py`
  and `tools/hooks/pre-commit` when the target is absent or carries the protocol marker, updates
  `.gitattributes` additively for the LF hook rule, skips a foreign target and never touches
  registries, `HANDOFF.md` or `AGENTS.md`; use it to update the checker and hook, not `--force`.

The hook runs `python tools/check_memory.py --staged` from the repo root on the git index, then
every extension check in `tools/checks/*.py` on the same index; the staged mode refuses to run from
a subfolder of a parent repository.

## The three ways to use it

| scenario | what changes |
|---|---|
| **Qdinger alone** | `AGENTS.md` holds routing, protocol and invariants. It is the default: nothing else is needed |
| **Qdinger + initial contract (OpenAimer)** | `MATHhandoff.md` is gold and lives outside git: direction, decisions, standards. `AGENTS.md` points to it and does not copy it; registries hold statuses, numbers and negatives. The contract is never declared in `PROJECT.json` |
| **already-started project** | `--dry-run` shows the gaps; installation writes only those. An existing live state is kept with `--live-state` or read from `PROJECT.json` |

## Extensions (`tools/checks/`)

Qdinger is the single memory core of a repository; specialist protocols are extensions, never a
second core. The pre-commit hook is the only entry point: it first runs `python
tools/check_memory.py --staged` on the git index, then, if `tools/checks/` exists, every
`tools/checks/*.py` in sorted name order with `--staged`, from the repository root and with the same
Python 3 interpreter. Any non-zero exit from the core or from an extension blocks the commit and
names the failing script; an absent or empty `tools/checks/` directory is a no-op. The core check
stays first and unchanged.

An extension:

- owns only its own namespaced files and never `AGENTS.md`, `HANDOFF.md`, `PROJECT.json`,
  `CLAIMS.md`, `NEGATIVES.md`, `PROBES.md`, `STATE.md` or `tools/check_memory.py`;
- puts its check at `tools/checks/<name>.py` with exit `0` pass, `1` violated rule or threshold, `2`
  verdict that cannot be supported; configuration errors are non-zero and never warnings;
- never writes the core's state files or registries from the hook;
- runs in the hook without network, credentials or hardware, using Python 3.8+ standard library and
  git only.

## Maintenance

- **Version and fields.** `PROJECT.json` has no fields beyond the four listed above (extra
  fields are ignored by the verifier); its `protocol` is `Qdinger-1`.
- **Ownership marker by file type.** Markdown skeletons require only `<!-- Qdinger-1 -->` on its
  own line in their header; `tools/check_memory.py` and `tools/hooks/pre-commit` require only
  `# Qdinger-1` (a Markdown titled `# Qdinger-1`, or a script carrying only the HTML marker, is
  foreign). For upgrades, legacy v2 script headers starting with `# Qdinger-1 -` or
  `"""Qdinger-1 -` are recognised by `--update-tools` and `--force`. A file without the expected
  marker is foreign: `--force` never overwrites it, a foreign `AGENTS.md` sends the skeleton to
  `QDINGER.md` (exit 2 if `QDINGER.md` is foreign too), and a declared `AGENTS.md` that has lost
  its marker stops with exit 2 unless `--force` rewrites the declaration.
- **Links and hardlinks.** Every path that will be written is checked: a symlink, junction or
  reparse link (Windows symlink/mount point), a path outside the folder, or a hardlinked file
  stops with exit 3 and nothing is written; a hardlinked `PROJECT.json` is refused even when only
  read. Paths skipped by the run (for example an existing `.gitignore` block already present) are
  not rejected. The selected `live_state` path (including the default `HANDOFF.md`) is validated
  before any write and a link/junction or escape stops with exit 2; the verifier reads project
  files only inside the folder and fails on a symlink/junction component or hardlinked file in
  both default and `--staged` modes.
- **One `tools/check_memory.py` only.** It is copied unchanged by the installer and updated with
  `--update-tools`; per-project overrides do not exist.
- **The template tests itself**: `python QMath/Qdinger/selftest.py` mounts a temporary
  folder under the system temporary directory (`qdinger-selftest-*`) and touches no project;
  `--keep` leaves it.
- The verifier checks the format of `ext:` identifiers (`arXiv:id`, `DOI:10.x/y`, `http(s) URL`)
  and that internal pointers resolve to tracked, non-empty content; it does not check that a
  source exists online and a green run is not mathematical truth. The literature gate does that.
- Registries are not filled for bureaucracy: rows are added before running probes and when
  something dies. A probe without gate, kill and budget does not pass the verifier.

## What Qdinger is not

- It is not a project contract and does not say what to build: that, if needed, is `MATHhandoff.md`.
- It is not a diary or a changelog: chronology has `history/`, decisions the contract.
- It does not prove that a proof, a source, a number or a status is true: it checks the skeleton
  and its references; a green verifier is not mathematical truth. It cannot tell whether a
  valid-looking source exists online, only that `ext:` has a valid format.
- It is not a software protocol: no hour milestones, MVP, release, tag, CI, README, badge,
  manifest, Docker, CHANGELOG or licence.
- It does not require any notes system or service, nor git beyond any repo, nor Python beyond 3.8.
- It touches nothing outside the folder where it is installed.

Qdinger-1 — 16/12/2026.
