# template.md — skeleton of `DEVhandoff.md`

Skeleton of `DEVhandoff.md` for the QDev suite. When a better one comes out, replace this file:
do not append sections.

General rule: **every section must be able to make someone go wrong if it is missing.** If a section
has no consequences, do not write it — a short, true document beats a long, decorative one.

Typical length: 400-600 lines. Under 300 something is missing; over 900 it is prose.

---

```markdown
# DEVhandoff — `<project>`

> Project direction. Read it in full before touching anything. It contains: objective, decisions
> already taken (do not reopen them without reason), architecture, semantics, milestones with hours,
> criteria of "done", standards, risks. **It is updated**: when a decision changes, the section is
> corrected and §0 records what changed and why. Last update: <YYYY-MM-DD> (<what changed>).
```

## §0 — What changed from the initial idea

**The section that distinguishes a handoff from a filled-in template.** 3-5 corrections, each with
the reason and the consequence if it had not been made. An empty §0 means you did not look enough:
every handoff finds something to correct (an incumbent that already did the work, an unreachable
target, a double source of truth).

If it is the first handoff of a new project, this is also where the assumptions made in its place and
the things you do not know about the domain go.

**Adversarial review.** Reviewer: `<slug or name>`; date: `<YYYY-MM-DD>`; verdict:
`<(1) which existing tool makes the pitch false, (2) which technical statement is wrong or
unverified, (3) which section is decorative and could disappear>`. If no reviewer subagent was
available or installed, write `adversarial review not performed`.

## §1 — Context

Reference repos with absolute paths (structure and tone, not code), development machine with runtime,
toolchain and services, work in parallel (what not to touch), state of the folder. If the folder
already has code, **say it with the tag and the number of commits verified with git**.

## §2 — Product objective

Pitch in a blockquote (4-6 lines, concrete). Then:

- **§2.1 the real gap** — table `what you want → tool` with the incumbents, and one line on what your
  product is NOT. Here goes the incumbent that could dismantle you: declaring it yourself is worth
  more than hiding it.
- **who looks for it** — the concrete audience, not "developers".
- **portfolio note** — what the repo demonstrates (competence, method) and which number demonstrates it.

## §3 — Decisions already taken (binding)

Numbered list. Each with: the decision, the reason, and what would have had to be redone without it.
They must be things a new session could question and must not. 8-13 items. The stack (language,
framework, storage, runtime) is decided here, not assumed later.

## §4 — Planned architecture

Commentated component tree (every file one line on what it contains), then the public API and/or CLI
in a code block with the essential comments. The split decisions (language, framework, storage,
processes, libraries) go here with their reason.

## §5 — The technical core

The part that wins or loses the project: algorithms, data model, state transitions, semantics,
assumptions, invariants, failure modes. Numbered subsections. Here you also say **what is impossible
to know** and why: the limits of observability are part of the project, not footnotes.

## §6 — Verification strategy (non-negotiable)

How you prove it works: unit, integration and end-to-end tests, fixtures and fakes, what runs without
network or services and what needs a live service, which numbers are committed artifacts, which exit
codes are tested at the boundaries. The principle of the suite: the part that requires external
services or hardware is small and declared; everything else runs on a free runner.

## §7 — Milestones

Table: `# | milestone | hours | Done when`. It must produce **a total** and **a publishable MVP** with
its subtotal. Explicit progress rule: no milestone is closed with red tests or unmeasured numbers. At
least one milestone is a *gate*: if it fails, the project changes shape.

The first row is always **M0 — install the protocol** (~15 min). Run it in `<folder>`; `<Q-PROTOCOL>`
is the path to the Q-PROTOCOL checkout, so the installer and checker work from any current
directory. M0 does not pass `--with-state`: `STATE.md` is created at the first measured number (or
explicitly later with `--with-state`).

```bash
cd <folder>
git init -b main                       # only if the folder is not a git repository
git config user.name "<Name>"
git config user.email "<id>+<handle>@users.noreply.github.com>"
python <Q-PROTOCOL>/QDev/QBoy/install.py . --name <project>
python -c "from pathlib import Path; Path('VERSION').write_text('0.1.0\n', encoding='utf-8', newline='\n')"  # only if VERSION is missing
git config core.hooksPath tools/hooks
git add -A
git update-index --chmod=+x tools/hooks/pre-commit
git commit -m "M0: QBoy-1"
python tools/check_memory.py
git config --get core.hooksPath
git ls-files -s tools/hooks/pre-commit
python <Q-PROTOCOL>/QDev/MrNavigator/check_project.py .
```

Verification: `python tools/check_memory.py` exits 0 with no `WARN version`, `git config --get
core.hooksPath` prints `tools/hooks`, `git ls-files -s tools/hooks/pre-commit` starts with `100755`,
and `python <Q-PROTOCOL>/QDev/MrNavigator/check_project.py .` prints `protocol consistent: 7 checks
out of 7`. If M0 does not pass, no code is written: it is the cost that avoids redoing everything at
M5.

## §8 — Quality standards

**Here go the values, not pointers.** A table with the source of every row:

| convention | value | source |
|---|---|---|
| repo language | English (code, README, docs, commits, tracked documents) | `<repo>/README.md:1` |
| contract language | English (never published) | `suite.md` |
| git author | `<Name> <<id>+<handle>@users.noreply.github.com>` | `<repo>` — `git log -1 --format="%an <%ae>"` |
| local files | `DEVhandoff.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md` | `<repo>/.gitignore` |
| runtime / lockfile | `<runtime and version>`; `<lockfile>` | `<repo>/<manifest>:<line>` |
| format / lint | `<command>` | `<repo>/<config>:<line>` |
| type check | `<command or not used>` | `<repo>/<config>:<line>` |
| tests | `<command>` | `<repo>/<file>:<line>` |
| CI | `<OS + runtime versions>` | `<repo>/.github/workflows/ci.yml:<line>` |
| gate exit codes | `0/1/2` | `<repo>/README.md:<line>` |

Rows you do not find in the files are not invented: write "not declared" and flag it in §0.

Then, in short prose: who owns these rules (`AGENTS.md`, installed by QBoy, makes them executable at
the start of the session) and the conflict resolution rule — the contract wins on decisions, `STATE.md`
on numbers, `AGENTS.md` on routing.

**Agent definitions stay outside the repository.** Subagents live in the user scope of the
framework, never inside the project: in OpenCode, `~/.config/opencode/agents/<name>.md`. Whoever
clones the repository installs their own agents and may use another framework; the repository
contains no agent definitions.

### §8.1 — Project subagents

> **Note.** Before writing this contract, look at the subagents available in the user scope of the
> framework (OpenCode: `~/.config/opencode/agents/*.md`; another framework: its user-scope agents
> folder). Read their `name` and `description`; do not copy or install anything into the
> repository. Propose 2-5 subagents suited to this project. If fewer are available, list those and
> say why; if none is available, state it in §0. The table is a proposal: the contract proposes,
> the user installs. No agent file lives in the repository, and the table is not closed: if a
> subagent is needed later, a row is added.

| slug (invocable) | role | why this project | where it is installed (user scope: OpenCode `~/.config/opencode/agents/<slug>.md`) |
|---|---|---|---|
| `<slug>` | `<role>` | `<reason>` | `~/.config/opencode/agents/<slug>.md` |

**Invocable:** `<slug>`, `<slug>`.

At least one proposed subagent can perform the adversarial review (`reviewer`, `Reality Checker` or
an available equivalent). A public catalog (for example Agency Agents or another) may be cited only
as an optional example, never as a dependency and never with an app, corpus index or local path.

## §9 — Risks and mitigations

Table `risk | probability | mitigation`. The probabilities must be honest: if the risk that kills the
project is "high", write it. A risk closed during a spike stays in the table with "closed" and the
number that closed it.

## §10 — What NOT to do

List of concrete prohibitions, each with the reason in one line. They are the things a new session,
full of good will, would do to "improve" the project and instead ruins it (scope creep, rewrites,
dependencies, premature optimizations, PRs).

## §11 — Startup prompt for the new session

Copyable block with: **M0 as the first step** using the exact commands of §7 (in `<folder>`:
`git init -b main` if needed, local `user.name` and noreply `user.email`, `python
<Q-PROTOCOL>/QDev/QBoy/install.py . --name <project>`, create `VERSION` with the declared version if
missing, `git config core.hooksPath tools/hooks`, `git add -A`, `git update-index --chmod=+x
tools/hooks/pre-commit`, `git commit -m "M0: QBoy-1"`, then verify `python tools/check_memory.py`
exits 0, `core.hooksPath` is `tools/hooks`, hook mode `100755`, and `python
<Q-PROTOCOL>/QDev/MrNavigator/check_project.py .` prints 7/7), then read the DEVhandoff, the first
action (usually the spike), the stop criterion, the constraints in one line, the repos not to touch.
Whoever pastes that block must be able to start without opening other files.

## §12 — Relation to the suite

State verified with git (tags and release artifacts of the repos involved), what each one offers, and
the rule: no dependency in the library. If there is no relation, say so in one line instead of
inventing one.

## §13 — Current state

Checklist: what is decided (ticked), what is not done yet (empty), and the most important line —
whether the project has code or is only a document. This block is updated together with the document:
it is not a photo of day zero, it is the state of now.
