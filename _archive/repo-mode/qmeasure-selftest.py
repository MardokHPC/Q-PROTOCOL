#!/usr/bin/env python3
"""QMeasure-1 - test the extension in temporary folders, touching no real project.

Usage: python QMeasure/selftest.py [--keep]
Exit 0 if every check passes, 1 otherwise. --keep leaves the folder to look at.
The test folders are created under the system temporary directory (qmeasure-selftest-*).
"""

from __future__ import annotations

import datetime
import hashlib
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
TODAY = datetime.date.today().isoformat()
PROTOCOL = "QMeasure-1"
HEADER = (
    "| what | value | date | source | configuration |\n"
    "|---|---|---|---|---|\n"
)
ARTIFACT_TEXT = "benchmark run 1\nthroughput 121.4 GFLOP/s\n"
ARTIFACT_HASH = hashlib.sha256(ARTIFACT_TEXT.encode("utf-8")).hexdigest()
DEFAULT_CONFIG = {
    "cpu-py314": "Windows x64, Python 3.14.8, CPU only, commit fixture"
}
DEFAULT_COMMANDS = {"pytest": "python -m pytest -q"}
results = []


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
            "user.email=qmeasure@example.invalid",
            "-c",
            "user.name=QMeasure",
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


def write_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(text)


def config_text(configs=None, commands=None, protocol=PROTOCOL):
    data = {
        "protocol": protocol,
        "configurations": DEFAULT_CONFIG if configs is None else configs,
        "commands": DEFAULT_COMMANDS if commands is None else commands,
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def state_text(rows):
    return (
        "# STATE — fixture\n\n"
        "## What is measured\n\n"
        "%s%s" % (HEADER, "".join(rows))
    )


def measure_row(
    what="throughput",
    value="121.4 GFLOP/s",
    date=None,
    source=None,
    configuration="cpu-py314",
):
    if date is None:
        date = TODAY
    if source is None:
        source = "docs/bench/run.txt#sha256=%s" % ARTIFACT_HASH
    return "| %s | %s | %s | %s | %s |\n" % (
        what,
        value,
        date,
        source,
        configuration,
    )


def valid_rows():
    return [
        measure_row(),
        measure_row(
            what="test suite wall time",
            value="12.3 s",
            source="cmd:pytest",
        ),
    ]


def write_valid(project):
    write_file(project / "QMEASURE.json", config_text())
    write_file(project / "docs" / "bench" / "run.txt", ARTIFACT_TEXT)
    write_file(project / "STATE.md", state_text(valid_rows()))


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
    if core in ("QBoy", "QMan"):
        write_file(project / "VERSION", "0.1.0\n")
    else:
        write_file(
            project / "CLAIMS.md",
            "# CLAIMS\n\n"
            "| id | claim | status | date | source | notes |\n"
            "|---|---|---|---|---|---|\n"
            "| C-01 | baseline claim | open | %s | — | |\n" % TODAY,
        )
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


def main():
    base = Path(tempfile.mkdtemp(prefix="qmeasure-selftest-"))

    # 1. install on a QBoy project: own files only, core byte-identical, no STATE.md created
    p1, core_result = make_repo(base, "qboy-project", "QBoy")
    before = snapshot(p1)
    result = run(str(INSTALL), str(p1), "--name", "qboy-project")
    after = snapshot(p1)
    new_files = set(after) - set(before)
    unchanged = all(after.get(relative) == data for relative, data in before.items())
    check(
        "install: writes only QMEASURE.json and the check, core byte-identical, no STATE.md",
        core_result.returncode == 0
        and result.returncode == 0
        and new_files == {"QMEASURE.json", "tools/checks/qmeasure.py"}
        and unchanged
        and not (p1 / "STATE.md").exists(),
        result.stderr.strip()[-200:] if result.stderr.strip() else result.stdout.strip()[-200:],
    )
    config_installed = json.loads((p1 / "QMEASURE.json").read_text(encoding="utf-8"))
    check(
        "install: QMEASURE.json has protocol marker, check has marker",
        config_installed.get("protocol") == PROTOCOL
        and "configurations" in config_installed
        and "commands" in config_installed
        and "# QMeasure-1" in (p1 / "tools/checks/qmeasure.py").read_text(encoding="utf-8")[:200],
    )

    # 2. additive second run
    before_again = snapshot(p1)
    second = run(str(INSTALL), str(p1))
    check(
        "additive: second run skips both files and changes nothing",
        second.returncode == 0
        and "skipped: QMEASURE.json (exists)" in second.stdout
        and "skipped: tools/checks/qmeasure.py (exists)" in second.stdout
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
        and not (dry / "QMEASURE.json").exists(),
        dry_result.stderr.strip()[-200:],
    )

    # 4. refuses missing core, Qdinger core, incomplete hook and foreign files
    empty = base / "no-core"
    empty.mkdir()
    no_core = run(str(INSTALL), str(empty))
    check(
        "refuses a folder without a memory core (exit 2, no writes)",
        no_core.returncode == 2 and not any(empty.iterdir()),
        no_core.stderr.strip()[-200:],
    )
    qdinger, qdinger_core = make_repo(base, "qdinger-core", "Qdinger")
    qdinger_result = run(str(INSTALL), str(qdinger))
    check(
        "refuses a Qdinger-1 core (out of scope, exit 2, no writes)",
        qdinger_core.returncode == 0
        and qdinger_result.returncode == 2
        and "Qdinger-1" in qdinger_result.stderr
        and not (qdinger / "QMEASURE.json").exists(),
        qdinger_result.stderr.strip()[-200:],
    )
    old = base / "old-hook"
    old.mkdir()
    git(old, "init", "-q", "-b", "main")
    run(str(CORE_INSTALLERS["QBoy"]), str(old), "--name", "old-hook")
    (old / "tools" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    old_result = run(str(INSTALL), str(old))
    check(
        "refuses a core hook without the tools/checks dispatcher (exit 2, no writes)",
        old_result.returncode == 2 and not (old / "QMEASURE.json").exists(),
        old_result.stderr.strip()[-200:],
    )
    foreign, foreign_core = make_repo(base, "foreign", "QBoy")
    write_file(foreign / "QMEASURE.json", "# foreign configuration\n")
    foreign_result = run(str(INSTALL), str(foreign), "--force")
    check(
        "refuses a foreign QMEASURE.json even with --force (exit 2, untouched)",
        foreign_core.returncode == 0
        and foreign_result.returncode == 2
        and (foreign / "QMEASURE.json").read_text(encoding="utf-8")
        == "# foreign configuration\n"
        and not (foreign / "tools" / "checks" / "qmeasure.py").exists(),
        foreign_result.stderr.strip()[-200:],
    )
    hard, hard_core = make_repo(base, "hardlink", "QBoy")
    external = base / "external-qmeasure.json"
    write_file(external, "KEEP\n")
    try:
        os.link(str(external), str(hard / "QMEASURE.json"))
        hard_result = run(str(INSTALL), str(hard))
        check(
            "refuses a hardlinked target (exit 3, nothing written)",
            hard_core.returncode == 0
            and hard_result.returncode == 3
            and external.read_text(encoding="utf-8") == "KEEP\n"
            and not (hard / "tools" / "checks" / "qmeasure.py").exists(),
            hard_result.stderr.strip()[-200:],
        )
    except OSError as exc:
        check("refuses a hardlinked target (exit 3, nothing written)", True, "skipped: %s" % exc)

    # 5. direct check: absent STATE.md is a documented no-op
    qmeasure = str(p1 / "tools/checks/qmeasure.py")
    absent = run(qmeasure, cwd=str(p1))
    check(
        "check: absent STATE.md exits 0 (no measurements yet)",
        absent.returncode == 0 and "STATE.md is absent" in absent.stdout,
        (absent.stdout + absent.stderr).strip()[-200:],
    )

    # 6. direct check: valid table (hashed artifact + declared command) exits 0
    write_valid(p1)
    valid = run(qmeasure, cwd=str(p1))
    check(
        "check: valid table with artifact hash and declared command exits 0",
        valid.returncode == 0 and "qmeasure consistent" in valid.stdout and "(2 row(s))" in valid.stdout,
        (valid.stdout + valid.stderr).strip()[-200:],
    )

    # 7. direct check: rule violations exit 1
    invalid_cases = [
        ("bad date exits 1", [measure_row(date="17/12/2026")]),
        ("empty source exits 1", [measure_row(source="")]),
        ("placeholder source exits 1", [measure_row(source="—")]),
        ("value without digit exits 1", [measure_row(value="fast")]),
        ("empty what exits 1", [measure_row(what="")]),
        ("wrong cell count exits 1", ["| throughput | 1.0 | %s | docs/bench/run.txt |\n" % TODAY]),
        ("source without hash exits 1", [measure_row(source="docs/bench/run.txt")]),
        (
            "artifact outside docs/bench exits 1",
            [measure_row(source="docs/notbench.txt#sha256=%s" % ARTIFACT_HASH)],
        ),
        (
            "missing artifact file exits 1",
            [measure_row(source="docs/bench/missing.txt#sha256=%s" % ARTIFACT_HASH)],
        ),
        ("undeclared command exits 1", [measure_row(source="cmd:missing")]),
        ("empty command id exits 1", [measure_row(source="cmd:")]),
    ]
    write_file(p1 / "docs" / "notbench.txt", ARTIFACT_TEXT)
    for name, rows in invalid_cases:
        write_file(p1 / "STATE.md", state_text(rows))
        got = run(qmeasure, cwd=str(p1))
        check(
            "check: %s" % name,
            got.returncode == 1 and "FAIL" in got.stdout,
            (got.stdout + got.stderr).strip()[-200:],
        )

    # 8. direct check: missing table and zero rows exit 1
    write_file(
        p1 / "STATE.md",
        "# STATE\n\n| what | value | date | machine | how | where the raw data is |\n"
        "|---|---|---|---|---|---|\n"
        "| throughput | 121.4 | %s | cpu | bench | docs/bench/run.txt |\n" % TODAY,
    )
    old_table = run(qmeasure, cwd=str(p1))
    check(
        "check: existing STATE.md without fixed table exits 1",
        old_table.returncode == 1 and "no table with header" in old_table.stdout,
        (old_table.stdout + old_table.stderr).strip()[-200:],
    )
    write_file(p1 / "STATE.md", state_text([]))
    zero_rows = run(qmeasure, cwd=str(p1))
    check(
        "check: table with zero data rows exits 1",
        zero_rows.returncode == 1 and "no data rows" in zero_rows.stdout,
        (zero_rows.stdout + zero_rows.stderr).strip()[-200:],
    )

    # 9. direct check: altered artifact hash and missing artifact exit 1
    write_valid(p1)
    write_file(p1 / "docs" / "bench" / "run.txt", "benchmark run 2\naltered\n")
    altered = run(qmeasure, cwd=str(p1))
    check(
        "check: altered artifact hash exits 1",
        altered.returncode == 1 and "sha256 differs" in altered.stdout,
        (altered.stdout + altered.stderr).strip()[-200:],
    )
    write_file(p1 / "docs" / "bench" / "run.txt", "")
    empty_artifact = run(qmeasure, cwd=str(p1))
    check(
        "check: empty artifact exits 1",
        empty_artifact.returncode == 1 and "is empty" in empty_artifact.stdout,
        (empty_artifact.stdout + empty_artifact.stderr).strip()[-200:],
    )

    # 10. direct check: configuration failures exit 2
    write_valid(p1)
    write_file(p1 / "STATE.md", state_text([measure_row(configuration="unknown-config")]))
    unknown_config = run(qmeasure, cwd=str(p1))
    check(
        "check: unknown configuration exits 2",
        unknown_config.returncode == 2
        and "configuration error" in unknown_config.stderr
        and "unknown-config" in unknown_config.stderr,
        (unknown_config.stdout + unknown_config.stderr).strip()[-240:],
    )
    write_file(p1 / "STATE.md", state_text([measure_row(configuration="")]))
    empty_config_cell = run(qmeasure, cwd=str(p1))
    check(
        "check: missing configuration identifier in row exits 2",
        empty_config_cell.returncode == 2
        and "configuration error" in empty_config_cell.stderr,
        (empty_config_cell.stdout + empty_config_cell.stderr).strip()[-240:],
    )
    write_valid(p1)
    write_file(p1 / "QMEASURE.json", config_text(configs={"cpu-py314": ""}))
    empty_definition = run(qmeasure, cwd=str(p1))
    check(
        "check: empty configuration definition exits 2",
        empty_definition.returncode == 2
        and "has no definition" in empty_definition.stderr,
        (empty_definition.stdout + empty_definition.stderr).strip()[-240:],
    )
    write_file(p1 / "QMEASURE.json", config_text(protocol="Other-1"))
    bad_marker = run(qmeasure, cwd=str(p1))
    check(
        "check: QMEASURE.json without QMeasure-1 marker exits 2",
        bad_marker.returncode == 2 and "configuration error" in bad_marker.stderr,
        (bad_marker.stdout + bad_marker.stderr).strip()[-240:],
    )
    (p1 / "QMEASURE.json").unlink()
    missing_config = run(qmeasure, cwd=str(p1))
    check(
        "check: missing QMEASURE.json exits 2",
        missing_config.returncode == 2 and "QMEASURE.json" in missing_config.stderr,
        (missing_config.stdout + missing_config.stderr).strip()[-240:],
    )
    write_valid(p1)

    # 11. QBoy + QMeasure: valid fixture passes through the hook, invalid fixtures block
    cycle, cycle_core = make_repo(base, "cycle", "QBoy")
    qmeasure_cycle = run(str(INSTALL), str(cycle))
    write_valid(cycle)
    git(cycle, "add", "-A")
    first = git(cycle, "commit", "-q", "-m", "valid measurement fixture")
    check(
        "cycle: QBoy + QMeasure valid fixture commits pass through the hook",
        cycle_core.returncode == 0
        and qmeasure_cycle.returncode == 0
        and first.returncode == 0,
        (first.stdout + first.stderr).strip()[-240:],
    )

    write_file(
        cycle / "STATE.md",
        state_text([measure_row(date="17/12/2026")]),
    )
    git(cycle, "add", "STATE.md")
    blocked = git(cycle, "commit", "-q", "-m", "bad date fixture")
    blocked_text = blocked.stdout + blocked.stderr
    check(
        "hook: invalid fixture (bad date) blocks the commit and names tools/checks/qmeasure.py",
        blocked.returncode != 0
        and "tools/checks/qmeasure.py" in blocked_text
        and "commit blocked" in blocked_text
        and "FAIL" in blocked_text,
        blocked_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    git(cycle, "checkout", "--", "STATE.md")

    write_file(cycle / "docs" / "bench" / "run.txt", "benchmark run 2\naltered\n")
    git(cycle, "add", "docs/bench/run.txt")
    altered_commit = git(cycle, "commit", "-q", "-m", "changed artifact fixture")
    altered_text = altered_commit.stdout + altered_commit.stderr
    check(
        "hook: changed artifact blocks the commit naming tools/checks/qmeasure.py",
        altered_commit.returncode != 0
        and "tools/checks/qmeasure.py" in altered_text
        and "sha256 differs" in altered_text,
        altered_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    git(cycle, "checkout", "--", "docs/bench/run.txt")

    # 12. staged semantics: index valid + broken worktree passes --staged; working check fails
    write_file(cycle / "STATE.md", state_text([measure_row(date="17/12/2026")]))
    staged_ok = run(
        str(cycle / "tools/checks/qmeasure.py"), "--staged", cwd=str(cycle)
    )
    working_bad = run(str(cycle / "tools/checks/qmeasure.py"), cwd=str(cycle))
    git(cycle, "checkout", "--", "STATE.md")
    check(
        "staged: --staged reads the index, not a broken working tree",
        staged_ok.returncode == 0
        and working_bad.returncode == 1
        and "FAIL" in working_bad.stdout,
        (staged_ok.stdout + staged_ok.stderr + working_bad.stdout).strip()[-240:],
    )

    # 13. QMan + QMeasure: install keeps core byte-identical, valid passes, invalid blocks
    qman, qman_core = make_repo(base, "with-qman", "QMan")
    core_before = snapshot(qman)
    qman_installed = run(str(INSTALL), str(qman))
    core_after = snapshot(qman)
    unchanged = all(core_after.get(rel) == data for rel, data in core_before.items())
    write_valid(qman)
    git(qman, "add", "-A")
    qman_valid = git(qman, "commit", "-q", "-m", "valid QMan fixture")
    write_file(
        qman / "STATE.md",
        state_text([measure_row(configuration="unknown-config")]),
    )
    git(qman, "add", "STATE.md")
    qman_invalid = git(qman, "commit", "-q", "-m", "invalid QMan fixture")
    qman_invalid_text = qman_invalid.stdout + qman_invalid.stderr
    check(
        "QMan + QMeasure: install keeps core byte-identical, valid passes, invalid blocks",
        qman_core.returncode == 0
        and qman_installed.returncode == 0
        and unchanged
        and qman_valid.returncode == 0
        and qman_invalid.returncode != 0
        and "tools/checks/qmeasure.py" in qman_invalid_text,
        (qman_valid.stderr + qman_invalid_text).strip()[-300:],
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
    print("QMeasure-1 consistent: %d checks out of %d" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
