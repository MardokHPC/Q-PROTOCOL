# checklist.md — self-check before delivery

Pass every point. If one fails, fix the document — not the checklist.

## Contract, before delivery

1. **§0 is not empty**: literature gate outcome and at least one correction to the initial idea with reason and consequence; if the core is already a theorem, the target is moved.
2. **The question is quoted verbatim**: quoted text, source with URL, access date, and one line on what would count as an answer.
3. **§2 has at least three real works with an identifier** (arXiv/DOI); for those used as a basis, a verbatim quote plus theorem/section; labels `[declared]`, `[deduced]`, `[not found]` are used and distinct; no "it is known that" without a source.
4. **§2.1** says what is already a theorem and what remains open for the proposed object.
5. **Target and non-target are explicit** in §5.
6. **§4 fixes definitions and normalizations**: signs, factors of 2, units, intervals, rounding.
7. **The thesis has exact quantifiers**; lemmas carry `C-xx` existing in `CLAIMS.md`, or are marked to create at M0.
8. **§6 separates the three levels** — proof (human or formal), certified computation, numerical evidence (never a proof) — and, where there is computation, has at least one negative test that must fail and an independent oracle.
9. **Every number** is a `STATE.md` data row (after M0) or "measured in P-xx" (before M0); no invented number, no "about".
10. **§7 has the complete M0** with exact commands in `<folder>` and the full `<Q-PROTOCOL>` path:
    `git init -b main` if needed, local `git config user.name` and `user.email`, `python
    <Q-PROTOCOL>/QMath/Qdinger/install.py . --name <project>` (no `--with-state` by default;
    `STATE.md` is created at the first measured number), `git config core.hooksPath tools/hooks`,
    `git add -A`, `git update-index --chmod=+x tools/hooks/pre-commit`, `git commit -m "M0:
    Qdinger-1"`, verification `python tools/check_memory.py` exits 0, `core.hooksPath` is
    `tools/hooks`, hook mode `100755`, and `python <Q-PROTOCOL>/QMath/OpenAimer/check_project.py .`
    prints 7/7; planned probes listed as `P-xx` with gate/kill/budget owned by `PROBES.md`, and at
    least one gate that changes the shape of the project; no duplicate PROBES table.
11. **§8 has real conventions, who wins on contradiction and responsibilities**; `history/` is tracked; nothing is copied from `QDINGER.md`.
12. **§9 has honest risks** including "already proved in the literature", "object too large / not certifiable", "proof with a hole"; **§10 has concrete prohibitions with a reason**, including publication, spending and registration.
13. **§11 is a copyable prompt** that includes the complete M0: `git init -b main` if needed, local `git config user.name` and `user.email`, `python <Q-PROTOCOL>/QMath/Qdinger/install.py . --name <project>` (no `--with-state` by default), `git config core.hooksPath tools/hooks`, `git add -A`, `git update-index --chmod=+x tools/hooks/pre-commit`, commit through the hook, `python tools/check_memory.py` exits 0, hook active and `100755`, and `python <Q-PROTOCOL>/QMath/OpenAimer/check_project.py .` 7/7.
14. **No "solves" or "proves" without `proved` in `CLAIMS.md`** (or the claim to create at M0).
15. **§13 is a frozen snapshot** (not updated after signing); **§14 has the exact heading `## §14 — Amendments`**, and every item has date, superseded section, artifact and "what does not change".
16. **Language follows §8**; zero superlatives (guideline, not an automatic requirement).
17. **The adversarial review names a real reviewer**: §0 reports the reviewer slug/name, the date and the three answers, or exactly `adversarial review not performed` when no reviewer subagent is available or installed; self-answers never count or pass as a review.
18. **§8.1 lists the project subagents**: a table of 2-5 subagents chosen from the framework's user scope (or fewer with the reason; if none, §0 says so), with invocable slug, role, why this project and where it is installed in user scope; at least one can perform the adversarial review; no agent file is in the repository; a public catalog appears only as an optional example, never as a dependency (no app, corpus index or local path).
19. **Agent definitions stay out of the repository**: the contract says that subagents live in the user scope of the framework (OpenCode: `~/.config/opencode/agents/<name>.md`), never in the project, that whoever clones the repository installs their own agents and may use another framework, and that the repository contains no agent definitions.

## After M0, verified by the session

20. **M0 state is green**: `PROJECT.json` valid; `git config --get core.hooksPath` is `tools/hooks`; `git ls-files -s tools/hooks/pre-commit` is `100755`; `python tools/check_memory.py` exits 0; `MATHhandoff.md` is ignored (`git check-ignore MATHhandoff.md`); `python <Q-PROTOCOL>/QMath/OpenAimer/check_project.py <folder>` prints 7/7; registries coherent; every status lives in `CLAIMS.md` and every number in `STATE.md` (`STATE.md` exists after the first measured number or with `--with-state`).
