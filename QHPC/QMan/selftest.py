#!/usr/bin/env python3
"""QMan - test the template on a temporary folder, touching no project.

Usage: python QHPC/QMan/selftest.py [--keep]
Exit 0 if every check passes, 1 otherwise. --keep leaves the folder to look at.
The test folder is created under the system temporary directory (qman-selftest-*).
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
INSTALL = HERE / "install.py"
PY = sys.executable
HAS_GIT = shutil.which("git") is not None
results = []


def run(*arguments, cwd=None):
    return subprocess.run(
        (PY,) + arguments, cwd=cwd, capture_output=True, text=True, timeout=180
    )


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))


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
    base = Path(tempfile.mkdtemp(prefix="qman-selftest-"))

    # 1. installation in an empty folder
    project = base / "project-a"
    result = run(str(INSTALL), str(project), "--name", "project-a")
    expected = [
        "AGENTS.md",
        "HANDOFF.md",
        "PROJECT.json",
        "tools/check_memory.py",
        "tools/hooks/pre-commit",
        ".gitignore",
    ]
    check(
        "installation",
        result.returncode == 0 and all((project / f).is_file() for f in expected),
        result.stderr.strip(),
    )
    check("history created", any((project / "history").glob("*.md")))
    agents_text = (project / "AGENTS.md").read_text(encoding="utf-8")
    check(
        "skeleton is in English",
        "Session protocol" in agents_text and "Protocollo di sessione" not in agents_text,
    )
    check(
        "the contract is gold in the routing",
        "MASTERHANDOFF.md" in agents_text and "gold" in agents_text,
    )
    ignore = (project / ".gitignore").read_text(encoding="utf-8")
    check(
        "local documents do not ship",
        all(
            pattern in ignore
            for pattern in ("MASTERHANDOFF.md", "HANDOFF.md", "*_REVIEW.md", "PLAN_*.md")
        ),
    )

    # 2. verification on a day-zero project: passes, with warnings
    verify = run(str(project / "tools/check_memory.py"), cwd=str(project))
    check(
        "day zero verification",
        verify.returncode == 0,
        verify.stdout.strip().splitlines()[-1] if verify.stdout else "",
    )
    check("it flags the missing version", "WARN version" in verify.stdout)

    # 3. additive installation: a second run rewrites nothing and creates no twins
    declared = (project / "PROJECT.json").read_bytes()
    result = run(str(INSTALL), str(project), "--name", "other-name")
    ignore_after = (project / ".gitignore").read_text(encoding="utf-8")
    check(
        "additive",
        result.returncode == 0 and (project / "PROJECT.json").read_bytes() == declared,
    )
    check("it says so", "skipped: PROJECT.json" in result.stdout)
    check(
        "second run is a no-op: no twin contract, no duplicate gitignore block",
        result.returncode == 0
        and not (project / "QMAN.md").exists()
        and ignore_after.count("MASTERHANDOFF.md") == 1
        and ignore_after.count("QMan: local documents do not ship") == 1,
    )

    # 4. drift: the declared version does not match -> exit 1
    (project / "VERSION").write_text("0.1.0\n", encoding="utf-8")
    state = json.loads((project / "PROJECT.json").read_text(encoding="utf-8"))
    state["version"] = "9.9.9"
    (project / "PROJECT.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    verify = run(str(project / "tools/check_memory.py"), cwd=str(project))
    check(
        "drift blocked",
        verify.returncode == 1,
        verify.stdout.strip().splitlines()[-1] if verify.stdout else "",
    )

    # 5. live state with another name
    other = base / "project-b"
    result = run(
        str(INSTALL),
        str(other),
        "--name",
        "project-b",
        "--live-state",
        "CURRENT-STATE.md",
        "--with-state",
    )
    declared = (
        json.loads((other / "PROJECT.json").read_text(encoding="utf-8"))
        if (other / "PROJECT.json").is_file()
        else {}
    )
    check(
        "custom live state",
        result.returncode == 0
        and declared.get("live_state") == "CURRENT-STATE.md"
        and not (other / "HANDOFF.md").exists()
        and (other / "CURRENT-STATE.md").is_file()
        and (other / "STATE.md").is_file()
        and "CURRENT-STATE.md" in (other / ".gitignore").read_text(encoding="utf-8"),
        result.stderr.strip(),
    )

    # 6. name already taken: writes the alternative and declares it, without touching the file
    taken = base / "project-c"
    taken.mkdir(parents=True)
    original = "# project AGENTS.md: do not touch\n"
    (taken / "AGENTS.md").write_text(original, encoding="utf-8")
    result = run(str(INSTALL), str(taken), "--name", "project-c")
    declared = (
        json.loads((taken / "PROJECT.json").read_text(encoding="utf-8"))
        if (taken / "PROJECT.json").is_file()
        else {}
    )
    check(
        "name taken: alternative declared",
        result.returncode == 0
        and (taken / "QMAN.md").is_file()
        and (taken / "AGENTS.md").read_text(encoding="utf-8") == original
        and declared.get("agents") == "QMAN.md",
        result.stderr.strip(),
    )
    verify = run(str(taken / "tools/check_memory.py"), cwd=str(taken))
    check(
        "the alternative does not make the check fail",
        verify.returncode == 0,
        verify.stdout.strip().splitlines()[-1] if verify.stdout else "",
    )

    # 7. dry run writes nothing and creates no destination folder
    dry = base / "project-dry-run"
    result = run(str(INSTALL), str(dry), "--name", "project-dry-run", "--dry-run")
    check(
        "dry run writes nothing",
        result.returncode == 0 and not dry.exists(),
        result.stderr.strip(),
    )

    # 8. declared tag and release commit: the check compares them with git.
    #    Without this case the branch comparing the tag never ran, and a call to
    #    row() with one argument less could stay standing.
    if not HAS_GIT:
        check("tag and release commit", True, "skipped: git not available")
        check("tag on another commit blocked", True, "skipped: git not available")
    else:
        released = base / "project-released"
        run(str(INSTALL), str(released), "--name", "project-released")
        (released / "VERSION").write_text("0.1.0\n", encoding="utf-8")

        def git_test(*arguments):
            return subprocess.run(
                ("git", "-c", "user.email=qman@example.invalid", "-c", "user.name=QMan") + arguments,
                cwd=str(released),
                capture_output=True,
                text=True,
                timeout=120,
            )

        git_test("init", "-b", "main")
        git_test("add", "-A")
        git_test("commit", "-m", "first commit")
        git_test("tag", "-a", "v0.1.0", "-m", "0.1.0")
        head = git_test("rev-parse", "HEAD").stdout.strip()
        declared = json.loads((released / "PROJECT.json").read_text(encoding="utf-8"))
        declared["tag"] = "v0.1.0"
        declared["release_commit"] = head
        (released / "PROJECT.json").write_text(
            json.dumps(declared, indent=2) + "\n", encoding="utf-8"
        )

        verify = run(str(released / "tools/check_memory.py"), cwd=str(released))
        check(
            "tag and release commit",
            verify.returncode == 0 and "tag v0.1.0" in verify.stdout,
            verify.stdout.strip().splitlines()[-1] if verify.stdout else verify.stderr.strip(),
        )

        # 9. the tag pointing to another commit is a blocking failure. The second
        #    commit leaves the tag on the first: both exist, and only the comparison
        #    between the two notices.
        (released / "read.md").write_text("second commit\n", encoding="utf-8")
        git_test("add", "-A")
        git_test("commit", "-m", "second commit")
        declared["release_commit"] = git_test("rev-parse", "HEAD").stdout.strip()
        (released / "PROJECT.json").write_text(
            json.dumps(declared, indent=2) + "\n", encoding="utf-8"
        )
        verify = run(str(released / "tools/check_memory.py"), cwd=str(released))
        check(
            "tag on another commit blocked",
            verify.returncode == 1 and "FAIL tag v0.1.0" in verify.stdout,
            verify.stdout.strip().splitlines()[-1] if verify.stdout else verify.stderr.strip(),
        )

    # 10. existing .gitignore: the block is appended, the project content stays
    with_ignore = base / "project-d"
    with_ignore.mkdir(parents=True)
    (with_ignore / ".gitignore").write_text("build/\n*.log\n", encoding="utf-8")
    result = run(str(INSTALL), str(with_ignore), "--name", "project-d")
    ignore = (with_ignore / ".gitignore").read_text(encoding="utf-8")
    check(
        "existing gitignore: block appended",
        result.returncode == 0
        and "build/" in ignore
        and "*.log" in ignore
        and "MASTERHANDOFF.md" in ignore,
        result.stderr.strip(),
    )

    # 11. the first commit with the hook already active must pass: on day zero the
    #     branch does not exist yet, and a blocking check there would make the
    #     project uncommittable.
    if not HAS_GIT:
        check("the first commit passes with the hook active", True, "skipped: git not available")
        check("drift commit blocked by the hook", True, "skipped: git not available")
    else:
        first = base / "project-first-commit"
        first.mkdir(parents=True)
        subprocess.run(
            ("git", "init", "-q", "-b", "main"),
            cwd=str(first),
            capture_output=True,
            timeout=120,
        )
        run(str(INSTALL), str(first), "--name", "project-first-commit")
        (first / "VERSION").write_text("0.1.0\n", encoding="utf-8")
        subprocess.run(
            ("git", "-c", "user.email=qman@example.invalid", "-c", "user.name=QMan", "add", "-A"),
            cwd=str(first),
            capture_output=True,
            timeout=120,
        )
        commit = subprocess.run(
            (
                "git",
                "-c",
                "user.email=qman@example.invalid",
                "-c",
                "user.name=QMan",
                "commit",
                "-q",
                "-m",
                "first",
            ),
            cwd=str(first),
            capture_output=True,
            text=True,
            timeout=180,
        )
        check(
            "the first commit passes with the hook active",
            commit.returncode == 0,
            (commit.stderr or "").strip()[-200:],
        )
        (first / "VERSION").write_text("9.9.9\n", encoding="utf-8")
        subprocess.run(
            ("git", "-c", "user.email=qman@example.invalid", "-c", "user.name=QMan", "add", "-A"),
            cwd=str(first),
            capture_output=True,
            timeout=120,
        )
        blocked = subprocess.run(
            (
                "git",
                "-c",
                "user.email=qman@example.invalid",
                "-c",
                "user.name=QMan",
                "commit",
                "-q",
                "-m",
                "drift",
            ),
            cwd=str(first),
            capture_output=True,
            text=True,
            timeout=180,
        )
        check(
            "drift commit blocked by the hook",
            blocked.returncode != 0 and "commit blocked" in (blocked.stderr or ""),
            (blocked.stderr or "").strip()[-200:],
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
    print("template consistent: %d checks out of %d" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
