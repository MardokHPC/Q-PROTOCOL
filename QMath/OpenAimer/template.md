# template.md — skeleton of `MATHhandoff.md` for OpenAimer

Structure of the initial contract of a mathematical or theoretical research project, aligned with
Qdinger-1. OpenAimer writes one `MATHhandoff.md` per project; this file is the skeleton it follows.
When a better one comes out, replace this file: do not append sections.

General rule: **every section must be able to make someone go wrong if it is missing.** If a
section has no consequences, do not write it. Sections are numbered §0–§14 and none are added.
The placeholder is everything between `<...>`; blockquote notes are compilation instructions and
do not remain in the delivered document.

---

```markdown
# MATHhandoff — `<project>`

> Initial contract of the research project. Read it in full before touching anything.
> It contains: what changed from the initial idea, the exact question, the state of the art with
> sources, the decisions already taken (do not reopen them without reason), the definitions, the
> technical core, the verification criteria, the probes with gate and kill, the standards, the
> risks, the prohibitions. **The body is not rewritten**: a decision that changes is added in §14,
> dated, citing the superseded section and the artifact that motivated it. Local document, never
> published. Created `<YYYY-MM-DD>`.

## §0 — What changed from the initial idea

> **Note.** Mandatory, never empty. The literature gate (§2) has already been done: its outcome
> goes here. If the core of the question is already a theorem, state it and move the target; if
> it remains open, say what in the idea was corrected.

**Literature gate outcome.** `<already a theorem → how the question moves / open → with which sources>`.

**Corrections.** `<3–5 items, each: what the idea said → what is true → reason with source → consequence
if it were not corrected>`.

**Assumptions made in the reader's place.** `<...>`

**What is not known, stated.** `<...>`

**Written adversarial review.** Reviewer: `<slug or name>`; date: `<YYYY-MM-DD>`; answers:
`<(1) which work makes the thesis false? (2) which statement is wrong or unverified? (3) which
section is decorative, or which probe has no kill?>`. If no reviewer subagent was available or
installed, write `adversarial review not performed`.

## §1 — Context and exact question

> **Note.** The question is quoted **verbatim** from the primary source, in quotation marks, with
> URL and access date: not a summary. Then one line on what would count as an answer. Repo and
> folder state is checked with git, not remembered.

**Question, verbatim.** Source: `<URL>`, accessed on `<YYYY-MM-DD>`.

> "<verbatim text of the question>"

**What would count as an answer.** `<proof, counterexample, ... with the quantifiers>`.

**Reference projects and repos.**

| repo | tag | HEAD | HEAD author | state |
|---|---|---|---|---|
| `<path>` | `<tag>` | `<hash>` | `<name <email>>` | `<clean, n commits>` |

**This folder, checked on `<YYYY-MM-DD>`.** `<git status, branch, commit; Qdinger installed or not;
what already exists: only documents or also proofs/computations>`.

**Machine, if computation is needed.** `<OS, CPU, RAM, optional GPU and toolkit, versions; what is not
installed>`.

**Parallel work.** `<what runs, who else touches what, what must not be touched>`.

## §2 — State of the art with sources

> **Note.** It is not "who else does it": it is the literature that decides whether the question
> makes sense. At least 3 real works with an identifier (arXiv/DOI), each with what it proves and
> what it **does not** prove. For every work used as a basis, give a **verbatim quote** and the
> precise point (theorem, section, equation). Every statement carries a label: `[declared]` the
> source says it, `[deduced]` it is your inference with the step, `[not found]` it is a negative
> search (not proof of absence).

| work | year | arXiv/DOI | what it proves | what it does not prove | consequence |
|---|---|---|---|---|---|
| `<authors, short title>` | `<YYYY>` | `<arXiv:... or DOI>` | `<...>` | `<...>` | `<...>` |

`<Quotes with theorem/section for the works used as a basis. If a work is already the theorem
that closes the question, it is the first row and changes §0 and §5.>`

### §2.1 — What is already a theorem, what remains open

Already a theorem: `<what>` — `[declared]`, `<source>`. Open: `<what remains>` — `[not found]`, `<source>`.

## §3 — Decisions already taken (binding)

> **Note.** 6–12 numbered items. Each: decision, reason, redo test ("without this, what would have
> been redone?"). These are things a new session could question and must not.

1. **`<decision>`.** `<reason>`. Redo test: `<without this, what gets redone>`.
2. **`<decision>`.** ...

## §4 — Definitions, conventions and normalizations

> **Note.** Here the language is fixed: exact definitions, signs, factors of 2, units, intervals,
> rounding. If the same object allows two conventions, the difference is stated here, not in a footnote.

| symbol or term | exact definition | convention (sign, factor, unit) |
|---|---|---|
| `<symbol>` | `<...>` | `<...>` |

**Rounding and display.** `<printed decimals are display; the value is ...>`.
**Invariants by definition.** `<...>`.

## §5 — The technical core

> **Note.** The part that wins or loses the project: thesis with exact quantifiers, reductions,
> candidate lemmas, what is not observable. Target and non-target explicit and code in `CLAIMS.md` at M0.

**5.1 — Thesis, with exact quantifiers.** `(for every ... there exists ... such that ...)`.

**5.2 — Reductions.** `<what reduces to what; what remains after the reduction>`.

**5.3 — Candidate lemmas.** A lemma not yet a claim is written here and created in `CLAIMS.md` at M0.

| lemma | C-xx | depends on |
|---|---|---|
| `<...>` | `<C-xx>` | `<...>` |

**5.4 — What is not observable.** `<limits of observability; what no measurement can say>`.

**5.5 — Target / non-target.** Target: `<...>`. Non-target: `<...>`.

## §6 — Verification criteria

> **Note.** Three separate levels that are not exchanged: **proof** (human or formal), **certified
> computation** (intervals, exhaustive, independent checker), **numerical evidence** (never a proof).
> Tolerances are explicit. Where there is computation, at least one negative test must fail and an
> independent oracle is required. Every measured number lives in `STATE.md` (after M0) as
> `STATE.md:line`, or is marked "measured in P-xx" before M0; the command is there to reproduce it.

| level | what counts as verification | what is not enough | artifact or command |
|---|---|---|---|
| proof (human or formal) | `<...>` | `<...>` | `<...>` |
| certified computation | `<intervals, exhaustive, independent checker>` | `<...>` | `<...>` |
| numerical evidence | `<...>` | `<never a proof>` | `<...>` |

**Tolerances.** `<...>`.

**Negative tests (where there is computation; they must fail).**
- `<input or instance that must be rejected>` → expected `<outcome>`, command `<...>`.

**Independent oracle (where there is computation).** `<second method that shares no code with the first>`.

**Committed artifacts.**

| artifact | what it proves | command that reproduces it | hash or exit code |
|---|---|---|---|
| `<path>` | `<...>` | `<...>` | `<...>` |

## §7 — Probes, gates and kill criteria (instead of hours)

> **Note.** Instead of hours: probes. Every probe has a **gate**, a **kill** and a **budget**
> (measurable: runs, size, machine time), all owned by `PROBES.md`. At least one gate, if it fails,
> changes the shape of the project. No estimate in hours as progress.

**M0 — install Qdinger.**

Run in `<folder>`; `<Q-PROTOCOL>` is the path to the Q-PROTOCOL checkout, so the installer and
checker work from any current directory. M0 does not pass `--with-state`: `STATE.md` is created at
the first measured number (or explicitly later with `--with-state`).

```bash
cd <folder>
git init -b main                       # only if the folder is not a git repository
git config user.name "<Name>"
git config user.email "<email>"
python <Q-PROTOCOL>/QMath/Qdinger/install.py . --name <project>
git config core.hooksPath tools/hooks
git add -A
git update-index --chmod=+x tools/hooks/pre-commit
git commit -m "M0: Qdinger-1"
python tools/check_memory.py
git config --get core.hooksPath
git ls-files -s tools/hooks/pre-commit
python <Q-PROTOCOL>/QMath/OpenAimer/check_project.py .
```

Verification: `python tools/check_memory.py` exits 0, `git config --get core.hooksPath` prints
`tools/hooks`, `git ls-files -s tools/hooks/pre-commit` starts with `100755`, and `python
<Q-PROTOCOL>/QMath/OpenAimer/check_project.py .` prints `protocol consistent: 7 checks out of 7`. If
M0 does not pass, nothing else is written.
After a clone, rerun `git config core.hooksPath tools/hooks`: the config does not travel with the
clone, the executable bit does.

**Planned probes (one line each; gate, kill, budget, status and outcome live in `PROBES.md`):**
- `P-01 — <one-line question>`
- `<...>`

Register each `P-xx` row in `PROBES.md` before running; closure follows `PROBES.md`.

**Gate that changes the shape of the project.** `<which probe; if it fails, the question or route becomes ...>`.

## §8 — Standards, language and responsibilities

> **Note.** Only the real conventions of this project, not a copy of the protocol.

- Language of this document: `<English (default) or the language fixed by the project>`.
- Language of repo files and commands: `<...>`.
- Local documents, never tracked: `MATHhandoff.md` and the project's `live_state` path (`HANDOFF.md` by default); `history/` is tracked.
- Agent definitions live in the user scope of the framework, never inside the repository: in OpenCode, `~/.config/opencode/agents/<name>.md`. Whoever clones the repository installs their own agents and may use another framework; the repository contains no agent definitions. The subagents proposed for this project are listed in §8.1.
- Other convention: `<...>`.

**Who wins on contradiction.** `MATHhandoff.md` (and its most recent §14) on decisions and scope;
`CLAIMS.md` on claim status; `STATE.md` on numbers; `NEGATIVES.md` on what is dead; `AGENTS.md` (or `QDINGER.md`) on
routing and session; `PROJECT.json` + `tools/check_memory.py` on machine facts. Fix the non-owner
file, never the owner.

**Responsibilities.** `<who changes a status in CLAIMS.md, who closes a probe in PROBES.md, who adds a row in NEGATIVES.md>`.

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

> **Note.** Honest probabilities. These must appear: "already proved in the literature", "object
> too large / not certifiable", "proof with a hole". A closed risk stays in the table with "closed"
> and the probe that closed it.

| risk | probability | mitigation |
|---|---|---|
| already proved in the literature | `<high / medium / low>` | `<...>` |
| object too large or not certifiable | `<...>` | `<...>` |
| proof with a hole | `<...>` | `<...>` |
| `<other>` | `<...>` | `<...>` |

## §10 — What NOT to do

> **Note.** Concrete prohibitions, each with its reason in one line. They must include publication,
> spending and registration without explicit consent from the project owner.

1. **No publication** (arXiv, journals, posts, public repos) without explicit consent from the project owner. Reason: `<...>`.
2. **No spending** (paid services, rental capacity, APIs) without explicit consent from the project owner. Reason: `<...>`.
3. **No registration** to sites or services without explicit consent from the project owner. Reason: `<...>`.
4. **`<project-specific prohibition>`.** Reason: `<...>`.
5. ...

## §11 — Startup prompt for the new session

> **Note.** Copyable block: whoever pastes it starts without opening other files. It contains M0,
> the first probe, the stop criterion, the constraints in one line, the projects not to touch.

~~~text
You are the research session for <project>. Read MATHhandoff.md in full.
M0: in <folder> run `python <Q-PROTOCOL>/QMath/Qdinger/install.py . --name <project>` from the Q-PROTOCOL checkout (use its full path; it works from any cwd). If the folder is not a git repo: `git init -b main`. Set local `git config user.name "<Name>"` and `git config user.email "<email>"`, then `git config core.hooksPath tools/hooks`, `git add -A`, `git update-index --chmod=+x tools/hooks/pre-commit`, `git commit -m "M0: Qdinger-1"` through the hook.
Verify `python tools/check_memory.py` exits 0, `git config --get core.hooksPath` is `tools/hooks`, `git ls-files -s tools/hooks/pre-commit` starts with `100755`, and `python <Q-PROTOCOL>/QMath/OpenAimer/check_project.py .` prints 7/7. If M0 does not pass, stop and report the command and the error.
After a clone, rerun `git config core.hooksPath tools/hooks` (config does not travel, the exec bit does).
First probe: P-01 — <probe>. Stop criterion: <gate or kill of P-01>.
Constraints: no publication, spending or registration without consent; no number outside STATE.md.
Do not touch: <projects and folders>.
~~~

## §12 — Relation to the suite and sibling projects

No dependency on sibling projects; `<...>`.

## §13 — Current state

At signing (`<YYYY-MM-DD>`): only documents / `<artifacts>`.
Live state: `HANDOFF.md` or the project's `live_state` path. Not updated after signing.

## §14 — Amendments

> **Note.** The body above is not rewritten. Each item: date, superseded section, artifact (line of
> `STATE.md`, `P-xx`, `N-xx`, commit), what changed and **what does not change**. If there are none,
> one line says so.

No amendments.

<!-- or:
### <YYYY-MM-DD> — §<x> superseded: <title>

<What changed, with the artifact that motivates it.>

**What does not change.** <...>
-->
```
