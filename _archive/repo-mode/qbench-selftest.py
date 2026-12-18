#!/usr/bin/env python3
"""QBench-1 - test the extension in temporary folders, touching no real project.

Usage: python QBench/selftest.py [--keep]
Exit 0 if every check passes, 1 otherwise. --keep leaves the folder to look at.
The test folders are created under the system temporary directory (qbench-selftest-*).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
INSTALL = HERE / "install.py"
CORE_INSTALLERS = {
    "QBoy": REPO / "QDev" / "QBoy" / "install.py",
    "QMan": REPO / "QHPC" / "QMan" / "install.py",
    "Qdinger": REPO / "QMath" / "Qdinger" / "install.py",
}
PY = sys.executable
results = []

DECL = "docs/bench/qbench.json"
HASH_A = "a" * 64
HASH_B = "b" * 64
ENV_A = "ubuntu-24.04/python-3.12.4/cpu-x86_64"
ENV_B = "windows-11/python-3.12.4/cpu-x86_64"
BENCH_ID = "parse-throughput"


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))


def run(*arguments, cwd=None):
    return subprocess.run(
        (PY,) + arguments, cwd=cwd, capture_output=True, text=True, timeout=180
    )


def git(project, *arguments):
    return subprocess.run(
        (
            "git",
            "-c",
            "user.email=qbench@example.invalid",
            "-c",
            "user.name=QBench",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.autocrlf=false",
        )
        + arguments,
        cwd=str(project),
        capture_output=True,
        text=True,
        timeout=180,
    )


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(text)


def write_json(path, data):
    write_text(path, json.dumps(data, indent=2) + "\n")


def snapshot(root):
    data = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if path.is_file():
            data[relative.as_posix()] = path.read_bytes()
    return data


def make_repo(base, name, core):
    project = base / name
    project.mkdir(parents=True)
    git(project, "init", "-q", "-b", "main")
    result = run(str(CORE_INSTALLERS[core]), str(project), "--name", name)
    if result.returncode != 0:
        return project, result
    write_text(project / "VERSION", "0.1.0\n")
    return project, result


def remove_tree(path):
    def force(func, target, _exc):
        try:
            os.chmod(target, 0o700)
            func(target)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=force)
    else:
        shutil.rmtree(path, onerror=force)


def report(
    benchmark=BENCH_ID,
    value=10.0,
    input_sha256=HASH_A,
    schema="1",
    units="ms",
    environment=ENV_A,
    metric="p50_ms",
    protocol="QBench-1",
):
    return {
        "protocol": protocol,
        "benchmark": benchmark,
        "input_sha256": input_sha256,
        "schema": schema,
        "units": units,
        "environment": environment,
        "metric": metric,
        "value": value,
    }


def setup_bench(
    project,
    benchmark=BENCH_ID,
    baseline_value=10.0,
    candidate_value=9.0,
    threshold=10.0,
    direction="lower",
    baseline_updates=None,
    candidate_updates=None,
    comparison_updates=None,
    decl_updates=None,
    input_sha256=HASH_A,
    schema="1",
    units="ms",
    environment=ENV_A,
    metric="p50_ms",
    write_declaration=True,
):
    base_dir = Path("docs/bench") / benchmark
    baseline = report(
        benchmark=benchmark,
        value=baseline_value,
        input_sha256=input_sha256,
        schema=schema,
        units=units,
        environment=environment,
        metric=metric,
    )
    candidate = report(
        benchmark=benchmark,
        value=candidate_value,
        input_sha256=input_sha256,
        schema=schema,
        units=units,
        environment=environment,
        metric=metric,
    )
    if baseline_updates:
        baseline.update(baseline_updates)
    if candidate_updates:
        candidate.update(candidate_updates)
    if direction == "lower":
        regression = candidate_value > threshold
    else:
        regression = candidate_value < threshold
    comparison = {
        "protocol": "QBench-1",
        "benchmark": benchmark,
        "baseline": (base_dir / "baseline.json").as_posix(),
        "candidate": (base_dir / "candidate.json").as_posix(),
        "input_sha256": input_sha256,
        "schema": schema,
        "units": units,
        "environment": environment,
        "metric": metric,
        "baseline_value": baseline_value,
        "candidate_value": candidate_value,
        "delta": candidate_value - baseline_value,
        "threshold": threshold,
        "direction": direction,
        "verdict": "regression" if regression else "pass",
    }
    if comparison_updates:
        comparison.update(comparison_updates)
    write_json(project / base_dir / "baseline.json", baseline)
    write_json(project / base_dir / "candidate.json", candidate)
    write_json(project / base_dir / "comparison.json", comparison)
    entry = {
        "id": benchmark,
        "input_sha256": input_sha256,
        "schema": schema,
        "units": units,
        "environment": environment,
        "metric": metric,
        "direction": direction,
        "threshold": threshold,
        "baseline": (base_dir / "baseline.json").as_posix(),
        "candidate": (base_dir / "candidate.json").as_posix(),
        "comparison": (base_dir / "comparison.json").as_posix(),
    }
    if decl_updates:
        entry.update(decl_updates)
    if write_declaration:
        write_json(project / DECL, {"protocol": "QBench-1", "benchmarks": [entry]})


def qcheck(project, staged=False):
    arguments = [str(project / "tools/checks/qbench.py")]
    if staged:
        arguments.append("--staged")
    return run(*arguments, cwd=str(project))


def main():
    base = Path(tempfile.mkdtemp(prefix="qbench-selftest-"))

    # 1. install on a QBoy project: own files only, core byte-identical
    p1, core_result = make_repo(base, "qboy-project", "QBoy")
    before = snapshot(p1)
    result = run(str(INSTALL), str(p1))
    after = snapshot(p1)
    new_files = set(after) - set(before)
    unchanged = all(after.get(relative) == data for relative, data in before.items())
    check(
        "install: writes only docs/bench/qbench.json and the check, core byte-identical",
        core_result.returncode == 0
        and result.returncode == 0
        and new_files == {DECL, "tools/checks/qbench.py"}
        and unchanged
        and json.loads((p1 / DECL).read_text(encoding="utf-8")).get("protocol") == "QBench-1",
        result.stderr.strip()[-200:] if result.stderr.strip() else result.stdout.strip()[-200:],
    )
    check(
        "install: declaration has marker and empty list, check has marker",
        '"protocol": "QBench-1"' in (p1 / DECL).read_text(encoding="utf-8")
        and json.loads((p1 / DECL).read_text(encoding="utf-8"))["benchmarks"] == []
        and "# QBench-1" in (p1 / "tools/checks/qbench.py").read_text(encoding="utf-8")[:500],
    )
    empty_ok = qcheck(p1)
    check(
        "check: empty declaration exits 0",
        empty_ok.returncode == 0 and "qbench consistent" in empty_ok.stdout,
        empty_ok.stdout.strip()[-200:] + empty_ok.stderr.strip()[-200:],
    )
    check_source = (p1 / "tools/checks/qbench.py").read_text(encoding="utf-8")
    forbidden = ("socket", "urllib", "http.client", "requests", "eval(", "exec(")
    check(
        "check: no network module or dynamic execution in the check source",
        not any(token in check_source for token in forbidden),
    )

    # 2. additive second run
    before_again = snapshot(p1)
    second = run(str(INSTALL), str(p1))
    check(
        "additive: second run skips both files and changes nothing",
        second.returncode == 0
        and "skipped: docs/bench/qbench.json (exists)" in second.stdout
        and "skipped: tools/checks/qbench.py (exists)" in second.stdout
        and snapshot(p1) == before_again,
        second.stderr.strip()[-200:],
    )

    # 3. dry-run writes nothing
    dry, dry_core = make_repo(base, "dry-run", "QBoy")
    before_dry = snapshot(dry)
    dry_result = run(str(INSTALL), str(dry), "--dry-run")
    check(
        "dry-run: writes nothing",
        dry_core.returncode == 0
        and dry_result.returncode == 0
        and snapshot(dry) == before_dry
        and not (dry / DECL).exists(),
        dry_result.stderr.strip()[-200:],
    )

    # 4. refuses missing core, incomplete hook, foreign files and hardlinks
    empty = base / "no-core"
    empty.mkdir()
    no_core = run(str(INSTALL), str(empty))
    check(
        "refuses a folder without a memory core (exit 2, no writes)",
        no_core.returncode == 2 and not any(empty.iterdir()),
        no_core.stderr.strip()[-200:],
    )
    old = base / "old-hook"
    old.mkdir()
    git(old, "init", "-q", "-b", "main")
    run(str(CORE_INSTALLERS["QBoy"]), str(old), "--name", "old-hook")
    write_text(old / "tools" / "hooks" / "pre-commit", "#!/bin/sh\nexit 0\n")
    old_result = run(str(INSTALL), str(old))
    check(
        "refuses a core hook without the tools/checks dispatcher (exit 2, no writes)",
        old_result.returncode == 2 and not (old / DECL).exists(),
        old_result.stderr.strip()[-200:],
    )
    foreign, foreign_core = make_repo(base, "foreign", "QBoy")
    write_text(foreign / DECL, "# foreign declaration\n")
    foreign_result = run(str(INSTALL), str(foreign), "--force")
    check(
        "refuses a foreign declaration even with --force (exit 2, untouched)",
        foreign_core.returncode == 0
        and foreign_result.returncode == 2
        and (foreign / DECL).read_text(encoding="utf-8") == "# foreign declaration\n"
        and not (foreign / "tools/checks/qbench.py").exists(),
        foreign_result.stderr.strip()[-200:],
    )
    hard, hard_core = make_repo(base, "hardlink", "QBoy")
    external = base / "external-qbench.json"
    write_text(external, "KEEP\n")
    (hard / "docs/bench").mkdir(parents=True)
    try:
        os.link(str(external), str(hard / DECL))
        hard_result = run(str(INSTALL), str(hard))
        check(
            "refuses a hardlinked target (exit 3, nothing written)",
            hard_core.returncode == 0
            and hard_result.returncode == 3
            and external.read_text(encoding="utf-8") == "KEEP\n"
            and not (hard / "tools/checks/qbench.py").exists(),
            hard_result.stderr.strip()[-200:],
        )
    except OSError as exc:
        check("refuses a hardlinked target (exit 3, nothing written)", True, "skipped: %s" % exc)

    # 5. direct check: comparable reports pass, regression exits 1, identity mismatch exits 2
    setup_bench(p1, baseline_value=10.0, candidate_value=9.0, threshold=10.0, direction="lower")
    matched = qcheck(p1)
    check(
        "check: comparable reports under threshold exit 0",
        matched.returncode == 0 and "1 benchmark(s)" in matched.stdout,
        matched.stdout.strip()[-200:] + matched.stderr.strip()[-200:],
    )
    setup_bench(p1, baseline_value=10.0, candidate_value=10.0, threshold=10.0, direction="lower")
    at_threshold = qcheck(p1)
    check(
        "check: candidate equal to threshold exits 0",
        at_threshold.returncode == 0,
        at_threshold.stdout.strip()[-200:] + at_threshold.stderr.strip()[-200:],
    )
    setup_bench(
        p1,
        baseline_value=100.0,
        candidate_value=105.0,
        threshold=100.0,
        direction="higher",
        units="tok/s",
        metric="tokens_per_s",
    )
    higher_ok = qcheck(p1)
    check(
        "check: higher-is-better above threshold exits 0",
        higher_ok.returncode == 0,
        higher_ok.stdout.strip()[-200:] + higher_ok.stderr.strip()[-200:],
    )
    setup_bench(
        p1,
        baseline_value=100.0,
        candidate_value=95.0,
        threshold=100.0,
        direction="higher",
        units="tok/s",
        metric="tokens_per_s",
    )
    higher_bad = qcheck(p1)
    check(
        "check: higher-is-better below threshold exits 1",
        higher_bad.returncode == 1 and "regression" in higher_bad.stdout,
        higher_bad.stdout.strip()[-240:] + higher_bad.stderr.strip()[-120:],
    )
    setup_bench(p1, baseline_value=10.0, candidate_value=11.0, threshold=10.0, direction="lower")
    regression = qcheck(p1)
    check(
        "check: regression below threshold exits 1",
        regression.returncode == 1 and "regression" in regression.stdout and "FAIL" in regression.stdout,
        regression.stdout.strip()[-240:] + regression.stderr.strip()[-120:],
    )

    mismatch_cases = [
        ("different environment", {"candidate_updates": {"environment": ENV_B}}, "verdict unsupported"),
        ("different input hash", {"candidate_updates": {"input_sha256": HASH_B}}, "verdict unsupported"),
        ("different schema", {"candidate_updates": {"schema": "2"}}, "verdict unsupported"),
        ("different units", {"candidate_updates": {"units": "s"}}, "verdict unsupported"),
        ("different metric", {"candidate_updates": {"metric": "p99_ms"}}, "verdict unsupported"),
        (
            "baseline differs from declared environment",
            {"baseline_updates": {"environment": ENV_B}},
            "verdict unsupported",
        ),
        ("declared threshold missing", {"decl_updates": {"threshold": "ten"}}, "configuration error"),
        (
            "declared report path outside docs/bench",
            {"decl_updates": {"baseline": "baseline.json"}},
            "configuration error",
        ),
        (
            "declared input hash malformed",
            {"decl_updates": {"input_sha256": "abc"}},
            "configuration error",
        ),
    ]
    for name, kwargs, phrase in mismatch_cases:
        setup_bench(p1, baseline_value=10.0, candidate_value=9.0, threshold=10.0, **kwargs)
        got = qcheck(p1)
        check(
            "check: %s exits 2" % name,
            got.returncode == 2 and phrase in got.stderr,
            got.stdout.strip()[-160:] + got.stderr.strip()[-200:],
        )

    # 6. stale or missing artifacts
    setup_bench(
        p1,
        baseline_value=10.0,
        candidate_value=9.0,
        threshold=10.0,
        comparison_updates={"delta": 5.0},
    )
    stale = qcheck(p1)
    check(
        "check: stale comparison delta exits 1",
        stale.returncode == 1 and "does not match" in stale.stdout,
        stale.stdout.strip()[-240:],
    )
    setup_bench(
        p1,
        baseline_value=10.0,
        candidate_value=9.0,
        threshold=10.0,
        comparison_updates={"verdict": "regression"},
    )
    stale_verdict = qcheck(p1)
    check(
        "check: stale comparison verdict exits 1",
        stale_verdict.returncode == 1 and "verdict" in stale_verdict.stdout,
        stale_verdict.stdout.strip()[-240:],
    )
    setup_bench(
        p1,
        baseline_value=10.0,
        candidate_value=9.0,
        threshold=10.0,
        comparison_updates={"baseline": "docs/bench/other/baseline.json"},
    )
    stale_path = qcheck(p1)
    check(
        "check: stale comparison report path exits 1",
        stale_path.returncode == 1 and "report paths" in stale_path.stdout,
        stale_path.stdout.strip()[-240:],
    )
    setup_bench(p1, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    (p1 / "docs/bench" / BENCH_ID / "candidate.json").unlink()
    missing_report = qcheck(p1)
    check(
        "check: missing raw report exits 2",
        missing_report.returncode == 2 and "candidate.json" in missing_report.stderr,
        missing_report.stderr.strip()[-200:],
    )
    setup_bench(p1, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    (p1 / "docs/bench" / BENCH_ID / "comparison.json").unlink()
    missing_comparison = qcheck(p1)
    check(
        "check: missing comparison artifact exits 2",
        missing_comparison.returncode == 2 and "comparison.json" in missing_comparison.stderr,
        missing_comparison.stderr.strip()[-200:],
    )
    setup_bench(p1, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    write_text(p1 / "docs/bench" / BENCH_ID / "baseline.json", "{not json\n")
    bad_json = qcheck(p1)
    check(
        "check: malformed report JSON exits 2",
        bad_json.returncode == 2 and "not valid JSON" in bad_json.stderr,
        bad_json.stderr.strip()[-200:],
    )
    write_json(p1 / DECL, {"protocol": "QBench-1", "benchmarks": []})
    no_marker = qcheck(p1)
    check(
        "check: valid empty declaration with marker exits 0",
        no_marker.returncode == 0,
        no_marker.stdout.strip()[-200:] + no_marker.stderr.strip()[-200:],
    )
    write_json(p1 / DECL, {"protocol": "Other-1", "benchmarks": []})
    foreign_marker = qcheck(p1)
    check(
        "check: missing QBench marker is a configuration error (exit 2)",
        foreign_marker.returncode == 2 and "not a QBench-1 declaration" in foreign_marker.stderr,
        foreign_marker.stderr.strip()[-200:],
    )
    (p1 / DECL).unlink()
    missing_decl = qcheck(p1)
    check(
        "check: missing declaration is a configuration error (exit 2)",
        missing_decl.returncode == 2 and "qbench.json" in missing_decl.stderr,
        missing_decl.stderr.strip()[-200:],
    )

    # 7. QBoy + QBench full cycle through the hook
    cycle, cycle_core = make_repo(base, "cycle", "QBoy")
    qbench_cycle = run(str(INSTALL), str(cycle))
    git(cycle, "add", "-A")
    first = git(cycle, "commit", "-q", "-m", "install qbench")
    setup_bench(cycle, baseline_value=10.0, candidate_value=9.0, threshold=10.0, direction="lower")
    git(cycle, "add", "-A")
    valid_commit = git(cycle, "commit", "-q", "-m", "valid comparable benchmark")
    check(
        "cycle: QBoy + QBench valid fixture commits pass",
        cycle_core.returncode == 0
        and qbench_cycle.returncode == 0
        and first.returncode == 0
        and valid_commit.returncode == 0,
        (first.stderr + valid_commit.stderr).strip()[-240:],
    )
    setup_bench(cycle, baseline_value=10.0, candidate_value=11.0, threshold=10.0, direction="lower")
    git(cycle, "add", "-A")
    reg_commit = git(cycle, "commit", "-q", "-m", "regression fixture")
    reg_text = reg_commit.stdout + reg_commit.stderr
    check(
        "cycle: regression fixture blocks the commit with exit 1 naming tools/checks/qbench.py",
        reg_commit.returncode != 0
        and "tools/checks/qbench.py" in reg_text
        and "exit 1" in reg_text
        and "FAIL" in reg_text
        and "regression" in reg_text,
        reg_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    setup_bench(cycle, baseline_value=10.0, candidate_value=8.0, threshold=10.0, direction="lower")
    git(cycle, "add", "-A")
    recovered = git(cycle, "commit", "-q", "-m", "improved valid benchmark")
    check(
        "cycle: valid fixture commits again after reset",
        recovered.returncode == 0,
        (recovered.stdout + recovered.stderr).strip()[-240:],
    )
    setup_bench(
        cycle,
        baseline_value=10.0,
        candidate_value=9.0,
        threshold=10.0,
        candidate_updates={"environment": ENV_B},
    )
    git(cycle, "add", "-A")
    env_commit = git(cycle, "commit", "-q", "-m", "environment mismatch fixture")
    env_text = env_commit.stdout + env_commit.stderr
    check(
        "cycle: different environment blocks the commit with exit 2",
        env_commit.returncode != 0
        and "tools/checks/qbench.py" in env_text
        and "exit 2" in env_text
        and "verdict unsupported" in env_text,
        env_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    git(cycle, "checkout", "--", ".")
    input_setup = dict(candidate_updates={"input_sha256": HASH_B})
    setup_bench(cycle, baseline_value=10.0, candidate_value=9.0, threshold=10.0, **input_setup)
    git(cycle, "add", "-A")
    input_commit = git(cycle, "commit", "-q", "-m", "input hash mismatch fixture")
    input_text = input_commit.stdout + input_commit.stderr
    check(
        "cycle: different input hash blocks the commit with exit 2",
        input_commit.returncode != 0
        and "tools/checks/qbench.py" in input_text
        and "exit 2" in input_text,
        input_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    git(cycle, "checkout", "--", ".")

    # 8. staged semantics and removed declaration
    staged, staged_core = make_repo(base, "staged", "QBoy")
    run(str(INSTALL), str(staged))
    git(staged, "add", "-A")
    git(staged, "commit", "-q", "-m", "install qbench")
    setup_bench(staged, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    git(staged, "add", "-A")
    git(staged, "commit", "-q", "-m", "valid benchmark")
    saved_baseline = (staged / "docs/bench" / BENCH_ID / "baseline.json").read_text(encoding="utf-8")
    write_text(
        staged / "docs/bench" / BENCH_ID / "baseline.json",
        json.dumps(report(value=10.0, schema="2"), indent=2) + "\n",
    )
    git(staged, "add", "docs/bench")
    write_text(staged / "docs/bench" / BENCH_ID / "baseline.json", saved_baseline)
    staged_blocked = git(staged, "commit", "-q", "-m", "broken index")
    check(
        "staged: broken index + clean worktree is blocked",
        staged_blocked.returncode != 0
        and "tools/checks/qbench.py" in (staged_blocked.stdout + staged_blocked.stderr),
        (staged_blocked.stdout + staged_blocked.stderr).strip()[-240:],
    )
    git(staged, "reset", "-q")
    git(staged, "checkout", "--", ".")
    write_text(staged / "note.txt", "note\n")
    git(staged, "add", "note.txt")
    write_text(
        staged / "docs/bench" / BENCH_ID / "baseline.json",
        json.dumps(report(value=10.0, schema="2"), indent=2) + "\n",
    )
    allowed = git(staged, "commit", "-q", "-m", "clean index broken worktree")
    check(
        "staged: clean index + broken worktree is allowed",
        allowed.returncode == 0,
        (allowed.stdout + allowed.stderr).strip()[-240:],
    )
    git(staged, "checkout", "--", "docs/bench")
    git(staged, "rm", "-q", DECL)
    removed = git(staged, "commit", "-q", "-m", "remove declaration")
    check(
        "hook: removed declaration blocks the commit with exit 2",
        removed.returncode != 0
        and "tools/checks/qbench.py" in (removed.stdout + removed.stderr)
        and "configuration error" in (removed.stdout + removed.stderr),
        (removed.stdout + removed.stderr).strip()[-240:],
    )
    git(staged, "reset", "-q", "HEAD", DECL)
    git(staged, "checkout", "--", DECL)

    # 9. QMan core with QBench: byte-identical core, valid passes, regression blocks
    qman, qman_core = make_repo(base, "with-qman", "QMan")
    qman_before = snapshot(qman)
    qman_install = run(str(INSTALL), str(qman))
    qman_after = snapshot(qman)
    qman_unchanged = all(qman_after.get(rel) == data for rel, data in qman_before.items())
    git(qman, "add", "-A")
    qman_first = git(qman, "commit", "-q", "-m", "install qbench")
    setup_bench(qman, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    git(qman, "add", "-A")
    qman_valid = git(qman, "commit", "-q", "-m", "valid qman fixture")
    setup_bench(qman, baseline_value=10.0, candidate_value=12.0, threshold=10.0)
    git(qman, "add", "-A")
    qman_invalid = git(qman, "commit", "-q", "-m", "regression qman fixture")
    check(
        "QMan + QBench: install keeps core byte-identical, valid passes, regression blocks",
        qman_core.returncode == 0
        and qman_install.returncode == 0
        and qman_unchanged
        and qman_first.returncode == 0
        and qman_valid.returncode == 0
        and qman_invalid.returncode != 0
        and "tools/checks/qbench.py" in (qman_invalid.stdout + qman_invalid.stderr),
        (qman_valid.stderr + qman_invalid.stderr).strip()[-300:],
    )

    # 10. Qdinger core with QBench: byte-identical core, valid passes, regression blocks
    qdinger, qdinger_core = make_repo(base, "with-qdinger", "Qdinger")
    qdinger_before = snapshot(qdinger)
    qdinger_install = run(str(INSTALL), str(qdinger))
    qdinger_after = snapshot(qdinger)
    qdinger_unchanged = all(
        qdinger_after.get(rel) == data for rel, data in qdinger_before.items()
    )
    git(qdinger, "add", "-A")
    qdinger_first = git(qdinger, "commit", "-q", "-m", "install qbench")
    setup_bench(qdinger, baseline_value=10.0, candidate_value=9.0, threshold=10.0)
    git(qdinger, "add", "-A")
    qdinger_valid = git(qdinger, "commit", "-q", "-m", "valid qdinger fixture")
    setup_bench(qdinger, baseline_value=10.0, candidate_value=12.0, threshold=10.0)
    git(qdinger, "add", "-A")
    qdinger_invalid = git(qdinger, "commit", "-q", "-m", "regression qdinger fixture")
    check(
        "Qdinger + QBench: install keeps core byte-identical, valid passes, regression blocks",
        qdinger_core.returncode == 0
        and qdinger_install.returncode == 0
        and qdinger_unchanged
        and qdinger_first.returncode == 0
        and qdinger_valid.returncode == 0
        and qdinger_invalid.returncode != 0
        and "tools/checks/qbench.py" in (qdinger_invalid.stdout + qdinger_invalid.stderr),
        (qdinger_valid.stderr + qdinger_invalid.stderr).strip()[-300:],
    )

    width = max(len(name) for name, _, _ in results) + 2
    failed = 0
    for name, ok, detail in results:
        if not ok:
            failed += 1
        print("%s %-*s %s" % ("OK  " if ok else "FAIL", width, name, detail if not ok else ""))
    print()
    if "--keep" not in sys.argv:
        remove_tree(base)
        if base.exists():
            print("test folder not removed: %s" % base)
        else:
            print("test folder removed")
    else:
        print("test folder: %s" % base)
    if failed:
        print("%d checks failed" % failed)
        return 1
    print("QBench-1 consistent: %d checks out of %d" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
