# QBench — comparable benchmark artifacts and gate

> **QBench-1 · 17/12/2026.** One declaration, committed reports, one deterministic check.
> QBench is an extension: it needs one memory core (QBoy, QMan or Qdinger) in the same repository
> and owns only its own files under `docs/bench/` and `tools/checks/qbench.py`. It never duplicates
> or writes `AGENTS.md`, `HANDOFF.md`, `PROJECT.json`, `tools/check_memory.py`, `STATE.md` or the
> core pre-commit hook.

## The rule

**A benchmark number without its declaration and committed artifacts does not exist.** Every
measured benchmark declares its input identity, schema version, units, pinned environment, metric,
direction and threshold in `docs/bench/qbench.json`, and commits the raw reports it is compared on
plus the comparison artifact under `docs/bench/`. Two reports can be compared only when they
describe the same input, schema, units and environment: the same number on another environment is
another number.

QBench does not own the provenance of the rows of `STATE.md`; that belongs to QMeasure. QBench
does not run benchmarks, does not import project code and does not write any artifact. A separate
runner produces the reports and the comparison artifact; the hook and the check only validate them.

## Declaration — `docs/bench/qbench.json`

The declaration is a JSON object with the protocol marker and a list of benchmarks:

```json
{
  "protocol": "QBench-1",
  "benchmarks": [
    {
      "id": "parse-throughput",
      "input_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "schema": "1",
      "units": "ms",
      "environment": "ubuntu-24.04/python-3.12.4/cpu-x86_64",
      "metric": "p50_ms",
      "direction": "lower",
      "threshold": 12.0,
      "baseline": "docs/bench/parse-throughput/baseline.json",
      "candidate": "docs/bench/parse-throughput/candidate.json",
      "comparison": "docs/bench/parse-throughput/comparison.json"
    }
  ]
}
```

- `id`: lowercase slug (`[a-z0-9][a-z0-9._-]*`), unique within the declaration.
- `input_sha256`: lowercase SHA-256 (64 hex digits) of the benchmark input, the identity of the
  input. Two runs on another input are not comparable.
- `schema`: non-empty schema version of the measured payload.
- `units`: non-empty unit of the measured value.
- `environment`: non-empty pinned environment identifier (for example OS, runtime version, device
  or CPU model — whatever makes the number reproducible). Write the same string in the reports.
- `metric`: non-empty name of the measured quantity.
- `direction`: `lower` (lower is better, threshold is the maximum allowed value) or `higher` (higher
  is better, threshold is the minimum required value).
- `threshold`: finite number, the gate applied to the candidate value.
- `baseline`, `candidate`, `comparison`: distinct relative paths under `docs/bench/`, with no `..`,
  drive, link, junction, hardlink component or escape.

An empty `benchmarks` list is valid (the day-zero declaration). Every declared path must exist in
the working tree, or in the git index when the check runs with `--staged`.

## Raw report — `docs/bench/<id>/*.json`

A raw report is produced by the runner and committed. It is a JSON object:

```json
{
  "protocol": "QBench-1",
  "benchmark": "parse-throughput",
  "input_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "schema": "1",
  "units": "ms",
  "environment": "ubuntu-24.04/python-3.12.4/cpu-x86_64",
  "metric": "p50_ms",
  "value": 10.5
}
```

`value` is a finite number. The baseline and candidate reports must match the declaration and each
other on `input_sha256`, `schema`, `units`, `environment` and `metric`; otherwise the check exits
`2` because no verdict can be supported.

## Comparison artifact — `docs/bench/<id>/comparison.json`

The comparison artifact is committed beside the reports and records the verdict computed against
the threshold:

```json
{
  "protocol": "QBench-1",
  "benchmark": "parse-throughput",
  "baseline": "docs/bench/parse-throughput/baseline.json",
  "candidate": "docs/bench/parse-throughput/candidate.json",
  "input_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "schema": "1",
  "units": "ms",
  "environment": "ubuntu-24.04/python-3.12.4/cpu-x86_64",
  "metric": "p50_ms",
  "baseline_value": 10.5,
  "candidate_value": 11.5,
  "delta": 1.0,
  "threshold": 12.0,
  "direction": "lower",
  "verdict": "pass"
}
```

The check recomputes `delta`, the threshold gate and `verdict` (`pass` or `regression`) from the
reports and the declaration. A comparison artifact whose numbers, paths, direction or verdict do
not match is a rule violation (exit `1`); a comparison artifact with a different identity is an
unsupported comparison (exit `2`).

## The check

`tools/checks/qbench.py` is a deterministic local check using Python 3.8+ standard library and git
only; it uses no network, credentials or hardware and runs in the hook path. It reads only JSON
artifacts and the declaration and never executes a benchmark.

```bash
python tools/checks/qbench.py              # working tree
python tools/checks/qbench.py --staged     # git index, as the hook runs it
```

Exit codes follow the suite:

- `0`: the declaration is valid, every declared artifact exists, the compared reports share
  input/schema/units/environment and the candidate meets the threshold;
- `1`: regression against the declared threshold, or a comparison artifact that does not match the
  reports and the declaration (stale `delta`, `verdict`, `threshold`, `direction` or paths);
- `2`: no verdict can be supported: missing or invalid declaration, marker or JSON, missing report
  or comparison artifact, path outside `docs/bench/` or escaping/links, reports or comparison with a
  different input hash, schema, units, environment or metric, `--staged` outside the repository
  root.

Configuration errors are non-zero exits, never warnings.

## How to install

From the Q-PROTOCOL repository root:

```bash
python QBench/install.py <folder> [--force] [--dry-run]
```

Prerequisites: the folder already has a memory core (`QBoy-1`, `QMan-1` or `Qdinger-1`) and a
pre-commit hook with the extension dispatcher (use the core installer's `--update-tools` on an
older core).

- **additive**: writes only `docs/bench/qbench.json` and `tools/checks/qbench.py`; a second run
  skips both;
- `--force` overwrites only QBench-1 files (protocol marker in the declaration, `# QBench-1` in the
  check); a foreign declaration or check is refused and nothing is written;
- refuses a missing or incomplete memory core, or a core hook that does not run `tools/checks/*.py`,
  with exit `2` and no writes;
- symlinks, junctions, reparse points, hardlinked targets and escapes stop with exit `3` and
  nothing is written;
- `--dry-run` shows without writing;
- the installer never edits the core hook, `PROJECT.json`, `AGENTS.md`, `HANDOFF.md`,
  `tools/check_memory.py` or the `.gitignore`; the core hook already runs `tools/checks/*.py`.

The folder is ready when the hook is active (`git config core.hooksPath` prints `tools/hooks`; after
a clone run `git config core.hooksPath tools/hooks`).

## The workflow in practice

1. Install QBench; commit the empty declaration (`benchmarks: []` passes).
2. A separate runner produces the baseline and candidate raw reports and the comparison artifact
   under `docs/bench/<id>/`, pinned to the declared input hash, schema, units and environment.
3. Add the benchmark entry to `docs/bench/qbench.json` pointing at those artifacts; stage
   declaration, reports and comparison and commit. The hook validates that the artifacts are
   comparable and that the candidate meets the threshold; a regression blocks the commit with
   exit `1`, a non-comparable comparison blocks it with exit `2`.
4. Update the numbers in `STATE.md` only through the project's own provenance protocol (QMeasure,
   when installed); QBench does not touch `STATE.md`.

The pre-commit hook validates artifacts and configuration only. It never runs a heavy benchmark;
the runner that produces reports stays outside the hook path.

## Removing QBench

Delete `docs/bench/qbench.json`, the QBench reports/comparison artifacts if no longer needed, and
`tools/checks/qbench.py`. Nothing in the core's state files changes, and the core hook no longer
runs the check.

## What QBench is not

- It is not a benchmark runner, profiling tool or CI service.
- It is not a second memory core and does not own version, branch, live state or `STATE.md` rows.
- It does not prove that a measurement was taken honestly or that the environment string is true;
  it makes the declaration, comparability and threshold gate mechanical.
- It does not require any service, network access, credential or dependency beyond Python 3.8+ and
  git.

QBench-1 — 17/12/2026.
