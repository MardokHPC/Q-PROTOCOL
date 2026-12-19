#!/usr/bin/env python3
"""QDebug-1 - test the extension in temporary folders, touching no real project.

Usage: python QDebug/selftest.py [--keep]
Exit 0 if every check passes, 1 otherwise. --keep leaves the folder to look at.
The test folders are created under the system temporary directory (qdebug-selftest-*).
"""

from __future__ import annotations

import datetime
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
results = []

MARKER = "<!-- QDebug-1 -->"
HEADER = "| id | symptom | status | reproduction | evidence | regression | date |\n" "|---|---|---|---|---|---|---|\n"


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
            "user.email=qdebug@example.invalid",
            "-c",
            "user.name=QDebug",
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


def registry(project, rows=None):
    rows = rows or []
    return (
        "# BUGS — %s\n\n%s\n\n> Registry of defects.\n\n%s%s"
        % (project, MARKER, HEADER, "".join(rows))
    )


def bug_row(
    bug_id,
    symptom="crash on empty input",
    status="open",
    reproduction="—",
    evidence="—",
    regression="—",
    date=None,
):
    return "| %s | %s | %s | %s | %s | %s | %s |\n" % (
        bug_id,
        symptom,
        status,
        reproduction,
        evidence,
        regression,
        date or TODAY,
    )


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
    base = Path(tempfile.mkdtemp(prefix="qdebug-selftest-"))

    # 1. install on a QBoy project: own files only, core byte-identical
    p1, core_result = make_repo(base, "qboy-project", "QBoy")
    before = snapshot(p1)
    result = run(str(INSTALL), str(p1))
    after = snapshot(p1)
    new_files = set(after) - set(before)
    unchanged = all(after.get(relative) == data for relative, data in before.items())
    check(
        "install: writes only BUGS.md and the check, core byte-identical",
        core_result.returncode == 0
        and result.returncode == 0
        and new_files == {"BUGS.md", "tools/checks/qdebug.py"}
        and unchanged
        and "qboy-project" in (p1 / "BUGS.md").read_text(encoding="utf-8"),
        result.stderr.strip()[-200:] if result.stderr.strip() else result.stdout.strip()[-200:],
    )
    bugs_text = (p1 / "BUGS.md").read_text(encoding="utf-8")
    check(
        "install: registry has marker and table header, check has marker",
        MARKER in bugs_text
        and "| id | symptom | status | reproduction | evidence | regression | date |" in bugs_text
        and "# QDebug-1" in (p1 / "tools/checks/qdebug.py").read_text(encoding="utf-8")[:200],
    )

    # 2. additive second run
    before_again = snapshot(p1)
    second = run(str(INSTALL), str(p1))
    check(
        "additive: second run skips both files and changes nothing",
        second.returncode == 0
        and "skipped: BUGS.md (exists)" in second.stdout
        and "skipped: tools/checks/qdebug.py (exists)" in second.stdout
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
        and not (dry / "BUGS.md").exists(),
        dry_result.stderr.strip()[-200:],
    )

    # 4. refuses missing core, incomplete hook and foreign files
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
    (old / "tools" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    old_result = run(str(INSTALL), str(old))
    check(
        "refuses a core hook without the tools/checks dispatcher (exit 2, no writes)",
        old_result.returncode == 2 and not (old / "BUGS.md").exists(),
        old_result.stderr.strip()[-200:],
    )
    foreign, foreign_core = make_repo(base, "foreign", "QBoy")
    write_file(foreign / "BUGS.md", "# foreign registry\n")
    foreign_result = run(str(INSTALL), str(foreign), "--force")
    check(
        "refuses a foreign BUGS.md even with --force (exit 2, untouched)",
        foreign_core.returncode == 0
        and foreign_result.returncode == 2
        and (foreign / "BUGS.md").read_text(encoding="utf-8") == "# foreign registry\n"
        and not (foreign / "tools" / "checks" / "qdebug.py").exists(),
        foreign_result.stderr.strip()[-200:],
    )
    hard, hard_core = make_repo(base, "hardlink", "QBoy")
    external = base / "external-bugs.md"
    write_file(external, "KEEP\n")
    try:
        os.link(str(external), str(hard / "BUGS.md"))
        hard_result = run(str(INSTALL), str(hard))
        check(
            "refuses a hardlinked target (exit 3, nothing written)",
            hard_core.returncode == 0
            and hard_result.returncode == 3
            and external.read_text(encoding="utf-8") == "KEEP\n"
            and not (hard / "tools" / "checks" / "qdebug.py").exists(),
            hard_result.stderr.strip()[-200:],
        )
    except OSError as exc:
        check("refuses a hardlinked target (exit 3, nothing written)", True, "skipped: %s" % exc)

    # 5. direct check: exit codes 0/1/2 and schema rules
    valid = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: valid empty registry exits 0",
        valid.returncode == 0 and "qdebug consistent" in valid.stdout,
        valid.stdout.strip()[-200:],
    )
    write_file(p1 / "BUGS.md", registry("qboy-project", [bug_row("B-01")]))
    open_ok = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: open row with placeholders exits 0",
        open_ok.returncode == 0,
        open_ok.stdout.strip()[-200:],
    )
    invalid_cases = [
        ("invented status exits 1", [bug_row("B-01", status="triaged")]),
        ("duplicate id exits 1", [bug_row("B-01"), bug_row("B-01", symptom="other")]),
        ("bad date exits 1", [bug_row("B-01", date="17/12/2026")]),
        ("bad id exits 1", [bug_row("BUG-1")]),
        (
            "reproduced without evidence exits 1",
            [bug_row("B-01", status="reproduced", reproduction="python repro.py")],
        ),
        (
            "closed without regression exits 1",
            [
                bug_row(
                    "B-01",
                    status="closed",
                    reproduction="python repro.py",
                    evidence="tests/test_bug.py:1",
                )
            ],
        ),
        (
            "missing evidence file exits 1",
            [
                bug_row(
                    "B-01",
                    status="reproduced",
                    reproduction="python repro.py",
                    evidence="tests/missing.py:1",
                )
            ],
        ),
        (
            "evidence line out of range exits 1",
            [
                bug_row(
                    "B-01",
                    status="reproduced",
                    reproduction="python repro.py",
                    evidence="tests/test_bug.py:99",
                )
            ],
        ),
    ]
    write_file(p1 / "tests" / "test_bug.py", "def test_bug():\n    assert True\n")
    for name, rows in invalid_cases:
        write_file(p1 / "BUGS.md", registry("qboy-project", rows))
        got = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
        check("check: %s" % name, got.returncode == 1 and "FAIL" in got.stdout, got.stdout.strip()[-200:])
    write_file(
        p1 / "BUGS.md",
        registry(
            "qboy-project",
            [
                bug_row(
                    "B-01",
                    status="reproduced",
                    reproduction="python repro.py",
                    evidence="tests/test_bug.py:1",
                )
            ],
        ),
    )
    reproduced_ok = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: reproduced row with resolving evidence exits 0",
        reproduced_ok.returncode == 0,
        reproduced_ok.stdout.strip()[-200:],
    )
    write_file(
        p1 / "BUGS.md",
        registry(
            "qboy-project",
            [
                bug_row(
                    "B-01",
                    status="closed",
                    reproduction="python repro.py",
                    evidence="tests/test_bug.py:1",
                    regression="tests/test_bug.py:2",
                )
            ],
        ),
    )
    closed_ok = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: closed row with resolving regression exits 0",
        closed_ok.returncode == 0,
        closed_ok.stdout.strip()[-200:],
    )
    write_file(p1 / "BUGS.md", "# BUGS\n\n%s\n\n%s" % (HEADER, bug_row("B-01")))
    no_marker = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: missing QDebug marker is a configuration error (exit 2)",
        no_marker.returncode == 2 and "configuration error" in no_marker.stderr,
        no_marker.stderr.strip()[-200:],
    )
    (p1 / "BUGS.md").unlink()
    missing = run(str(p1 / "tools/checks/qdebug.py"), cwd=str(p1))
    check(
        "check: missing BUGS.md is a configuration error (exit 2)",
        missing.returncode == 2 and "BUGS.md" in missing.stderr,
        missing.stderr.strip()[-200:],
    )

    # 6. QBoy + QDebug full cycle through the hook (valid fixture passes)
    cycle, cycle_core = make_repo(base, "cycle", "QBoy")
    qdebug_cycle = run(str(INSTALL), str(cycle))
    write_file(cycle / "tests" / "test_bug.py", "def test_bug():\n    assert True\n")
    write_file(
        cycle / "BUGS.md",
        registry("cycle", [bug_row("B-01", symptom="empty input crashes")]),
    )
    git(cycle, "add", "-A")
    first = git(cycle, "commit", "-q", "-m", "open defect")
    write_file(
        cycle / "BUGS.md",
        registry(
            "cycle",
            [
                bug_row(
                    "B-01",
                    symptom="empty input crashes",
                    status="reproduced",
                    reproduction="python -m pytest tests/test_bug.py",
                    evidence="tests/test_bug.py:1",
                )
            ],
        ),
    )
    git(cycle, "add", "BUGS.md")
    second = git(cycle, "commit", "-q", "-m", "reproduce defect")
    write_file(
        cycle / "BUGS.md",
        registry(
            "cycle",
            [
                bug_row(
                    "B-01",
                    symptom="empty input crashes",
                    status="closed",
                    reproduction="python -m pytest tests/test_bug.py",
                    evidence="tests/test_bug.py:1",
                    regression="tests/test_bug.py:2",
                )
            ],
        ),
    )
    git(cycle, "add", "BUGS.md")
    third = git(cycle, "commit", "-q", "-m", "close with regression")
    check(
        "cycle: QBoy + QDebug valid open -> reproduced -> closed commits pass",
        cycle_core.returncode == 0
        and qdebug_cycle.returncode == 0
        and first.returncode == 0
        and second.returncode == 0
        and third.returncode == 0,
        (first.stderr + second.stderr + third.stderr).strip()[-240:],
    )

    # 7. invalid fixture blocks the commit and names the failing script
    write_file(
        cycle / "BUGS.md",
        registry(
            "cycle",
            [
                bug_row(
                    "B-02",
                    symptom="regression pointer missing",
                    status="closed",
                    reproduction="python repro.py",
                    evidence="tests/test_bug.py:1",
                    regression="tests/missing.py:1",
                )
            ],
        ),
    )
    git(cycle, "add", "BUGS.md")
    blocked = git(cycle, "commit", "-q", "-m", "invalid fixture")
    blocked_text = blocked.stdout + blocked.stderr
    check(
        "invalid fixture blocks the commit and names tools/checks/qdebug.py",
        blocked.returncode != 0
        and "tools/checks/qdebug.py" in blocked_text
        and "commit blocked" in blocked_text
        and "FAIL" in blocked_text,
        blocked_text.strip()[-300:],
    )
    git(cycle, "reset", "-q")
    git(cycle, "checkout", "--", "BUGS.md")

    # 8. staged semantics: broken index + clean worktree blocked; clean index + broken worktree allowed
    valid_text = (cycle / "BUGS.md").read_text(encoding="utf-8")
    write_file(cycle / "BUGS.md", registry("cycle", [bug_row("B-03", status="triaged")]))
    git(cycle, "add", "BUGS.md")
    write_file(cycle / "BUGS.md", valid_text)
    staged_blocked = git(cycle, "commit", "-q", "-m", "broken index")
    check(
        "staged: broken index + clean worktree is blocked",
        staged_blocked.returncode != 0
        and "tools/checks/qdebug.py" in (staged_blocked.stdout + staged_blocked.stderr),
        (staged_blocked.stdout + staged_blocked.stderr).strip()[-240:],
    )
    git(cycle, "reset", "-q")
    write_file(
        cycle / "BUGS.md",
        registry(
            "cycle",
            [
                bug_row("B-01", symptom="empty input crashes", status="closed", reproduction="python -m pytest tests/test_bug.py", evidence="tests/test_bug.py:1", regression="tests/test_bug.py:2"),
                bug_row("B-03", symptom="staged valid row"),
            ],
        ),
    )
    git(cycle, "add", "BUGS.md")
    write_file(cycle / "BUGS.md", registry("cycle", [bug_row("B-04", status="triaged")]))
    allowed = git(cycle, "commit", "-q", "-m", "clean index broken worktree")
    git(cycle, "checkout", "--", "BUGS.md")
    check(
        "staged: clean index + broken worktree is allowed",
        allowed.returncode == 0,
        (allowed.stdout + allowed.stderr).strip()[-240:],
    )

    # 9. missing BUGS.md in the index blocks the commit with exit 2
    git(cycle, "rm", "-q", "BUGS.md")
    removed = git(cycle, "commit", "-q", "-m", "remove registry")
    check(
        "hook: removed BUGS.md blocks the commit",
        removed.returncode != 0
        and "tools/checks/qdebug.py" in (removed.stdout + removed.stderr)
        and "configuration error" in (removed.stdout + removed.stderr),
        (removed.stdout + removed.stderr).strip()[-240:],
    )
    git(cycle, "reset", "-q", "HEAD", "BUGS.md")
    git(cycle, "checkout", "--", "BUGS.md")

    # 10. common extension: QMan and Qdinger cores with QDebug
    for core in ("QMan", "Qdinger"):
        project, core_installed = make_repo(base, "with-%s" % core.lower(), core)
        core_before = snapshot(project)
        installed = run(str(INSTALL), str(project))
        core_after = snapshot(project)
        unchanged = all(core_after.get(rel) == data for rel, data in core_before.items())
        write_file(project / "tests" / "test_bug.py", "def test_bug():\n    assert True\n")
        write_file(
            project / "BUGS.md",
            registry(
                "with-%s" % core.lower(),
                [
                    bug_row(
                        "B-01",
                        status="closed",
                        reproduction="python -m pytest tests/test_bug.py",
                        evidence="tests/test_bug.py:1",
                        regression="tests/test_bug.py:2",
                    )
                ],
            ),
        )
        git(project, "add", "-A")
        valid_commit = git(project, "commit", "-q", "-m", "valid %s fixture" % core)
        write_file(
            project / "BUGS.md",
            registry(
                "with-%s" % core.lower(),
                [bug_row("B-02", status="closed", reproduction="python repro.py", evidence="tests/test_bug.py:1")],
            ),
        )
        git(project, "add", "BUGS.md")
        invalid_commit = git(project, "commit", "-q", "-m", "invalid %s fixture" % core)
        check(
            "%s + QDebug: install keeps core byte-identical, valid passes, invalid blocks" % core,
            core_installed.returncode == 0
            and installed.returncode == 0
            and unchanged
            and valid_commit.returncode == 0
            and invalid_commit.returncode != 0
            and "tools/checks/qdebug.py" in (invalid_commit.stdout + invalid_commit.stderr),
            (valid_commit.stderr + invalid_commit.stderr).strip()[-300:],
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
    print("QDebug-1 consistent: %d checks out of %d" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
