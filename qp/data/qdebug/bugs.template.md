# QBUGS — {{PROJECT}}
<!-- QDebug-1 -->

> Registry of defects. **A defect without status and evidence does not exist.**
> Statuses: `open` · `reproduced` · `closed`. IDs `B-xx`, unique, never reused; rows appended.
> `open` → symptom and date; reproduction, evidence and regression may be `—`.
> `reproduced` → reproduction (command or pointer) and evidence (`path[:line]`) required; the
> evidence pointer must resolve to a non-empty line.
> `closed` → reproduction, evidence and regression (`path[:line]`) required; evidence and regression
> must both resolve. `date`: ISO date of the last status change. No `|` inside cells.
> The pre-commit hook loads `qp check --staged`, so pointers resolve in the staged index; without
> `--staged` they resolve in the working tree. `QBUGS.md` is local and never staged or tracked.

| id | symptom | status | reproduction | evidence | regression | date |
|---|---|---|---|---|---|---|
