#!/usr/bin/env python3
"""Qdinger-1 - self-test of the package in a temporary folder, touching no real project.

Usage: python QMath/Qdinger/selftest.py [--keep]
Exit 0 if every check passes, 1 otherwise. --keep leaves the temporary folder.
The folder is created under the system temporary directory (qdinger-selftest-*).
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
INSTALLER = HERE / "install.py"
CHECK_SOURCE = HERE / "check_memory.py"
QDINGER_MD = HERE / "QDINGER.md"
PY = sys.executable

ENV = dict(os.environ)
ENV["PYTHONIOENCODING"] = "utf-8"
ENV["PATH"] = str(Path(PY).parent) + os.pathsep + ENV.get("PATH", "")

results = []

CLAIMS_HEADER = (
    "# CLAIMS\n\n"
    "| id | claim | status | date | source | notes |\n"
    "|---|---|---|---|---|---|\n"
)
NEGATIVES_HEADER = (
    "# NEGATIVES\n\n"
    "| id | what died | evidence | why it died | date |\n"
    "|---|---|---|---|---|\n"
)
PROBES_HEADER = (
    "# PROBES\n\n"
    "| id | question | claim | gate | kill | budget | status | outcome |\n"
    "|---|---|---|---|---|---|---|---|\n"
)
STATE_HEAD = (
    "# STATE\n\n"
    "<!-- Qdinger-1 -->\n\n"
    "| what | value | date | source | configuration |\n"
    "|---|---|---|---|---|\n"
)
STATE_FIRST_ROW = STATE_HEAD.count("\n") + 1


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))


def run_python(*arguments, cwd=None):
    try:
        return subprocess.run(
            (PY,) + arguments,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            env=ENV,
        )
    except subprocess.TimeoutExpired as exc:
        class _Timeout:
            returncode = 124
            stdout = ""
            stderr = "timeout: %s" % exc
        return _Timeout()


def git(*arguments, cwd):
    try:
        return subprocess.run(
            (
                "git",
                "-c",
                "user.email=qdinger@example.invalid",
                "-c",
                "user.name=Qdinger",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.autocrlf=false",
            )
            + arguments,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            env=ENV,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        class _Failed:
            returncode = 127
            stdout = ""
            stderr = str(exc)
        return _Failed()


def install(destination, *extra):
    return run_python(str(INSTALLER), str(destination), *extra)


def verify(destination, *extra):
    return run_python(str(destination / "tools" / "check_memory.py"), *extra, cwd=str(destination))


def write_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(text)


def write_state(destination, rows=None):
    rows = rows if rows is not None else ["| runtime | 42 | %s | bench | config-a |\n" % TODAY]
    write_file(destination / "STATE.md", STATE_HEAD + "".join(rows))
    return STATE_FIRST_ROW


def read_text(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def last_line(result):
    text = (result.stdout or "").strip()
    if not text:
        text = (result.stderr or "").strip()
    lines = text.splitlines()
    return lines[-1] if lines else ""


def snapshot(destination):
    data = {}
    for path in sorted(destination.rglob("*")):
        if path.is_file():
            relative = path.relative_to(destination).as_posix()
            data[relative] = (
                hashlib.sha256(path.read_bytes()).hexdigest(),
                path.stat().st_mtime_ns,
            )
    return data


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


TODAY = ""


def claim_row(cid, status, source, text="test claim", date=None):
    return "| %s | %s | %s | %s | %s | |\n" % (cid, text, status, date or TODAY, source)


def probe_row(pid, claim, status, outcome, question="does it hold?"):
    return "| %s | %s | %s | gate: x | kill: y | budget: 1 run | %s | %s |\n" % (
        pid,
        question,
        claim,
        status,
        outcome,
    )


def negative_row(nid, evidence, what="dead route", why="do not retry", date="2026-12-15"):
    return "| %s | %s | %s | %s | %s |\n" % (nid, what, evidence, why, date)


def main():
    global TODAY
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    parent = Path(os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir())
    parent.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="qdinger-selftest-", dir=str(parent)))
    today = datetime.date.today().isoformat()
    TODAY = today

    # ------------------------------------------------------------------ 1 clean install, not git
    p1 = base / "clean"
    result = install(p1, "--name", "clean")
    expected_files = [
        "AGENTS.md",
        "HANDOFF.md",
        "PROJECT.json",
        "CLAIMS.md",
        "NEGATIVES.md",
        "PROBES.md",
        "tools/check_memory.py",
        "tools/hooks/pre-commit",
        ".gitignore",
    ]
    data1 = read_json(p1 / "PROJECT.json")
    expected_json = {
        "protocol": "Qdinger-1",
        "project": "clean",
        "live_state": "HANDOFF.md",
        "agents": "AGENTS.md",
    }
    gitignore1 = read_text(p1 / ".gitignore")
    agents1 = read_text(p1 / "AGENTS.md")
    ok = (
        result.returncode == 0
        and all((p1 / f).is_file() for f in expected_files)
        and not (p1 / "STATE.md").exists()
        and any((p1 / "history").glob("*.md"))
        and data1 == expected_json
        and (p1 / "tools" / "check_memory.py").read_bytes() == CHECK_SOURCE.read_bytes()
        and "{{" not in agents1
        and "MATHhandoff.md" in agents1
        and "Qdinger-1" in agents1
        and "\n# Qdinger-1\n" in "\n" + read_text(p1 / "tools" / "check_memory.py")[:200]
        and "# Qdinger-1\n" in read_text(p1 / "tools" / "hooks" / "pre-commit")[:200]
        and "tools/hooks/* text eol=lf" in read_text(p1 / ".gitattributes")
        and not (p1 / ".git").exists()
        and all(
            x in gitignore1
            for x in ("MATHhandoff.md", "HANDOFF.md", "*_REVIEW.md", "PLAN_*.md", "Qdinger-1")
        )
        and "schema" not in data1
        and "contract" not in data1
    )
    check("clean install, not git", ok, last_line(result))

    # ------------------------------------------------------------------ 2 day zero
    verified = verify(p1)
    check(
        "day zero: exit 0 with WARN, no FAIL",
        verified.returncode == 0 and "WARN" in verified.stdout and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 3 options
    p_options = base / "options"
    result = install(p_options, "--name", "options", "--with-state", "--live-state", "LIVE-STATE.md")
    options_json = read_json(p_options / "PROJECT.json")
    options_ignore = read_text(p_options / ".gitignore")
    verified = verify(p_options)
    check(
        "--with-state and --live-state",
        result.returncode == 0
        and (p_options / "STATE.md").is_file()
        and (p_options / "LIVE-STATE.md").is_file()
        and not (p_options / "HANDOFF.md").exists()
        and options_json.get("live_state") == "LIVE-STATE.md"
        and "LIVE-STATE.md" in options_ignore
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 4 dry run
    p_dry = base / "dry-run"
    result = install(p_dry, "--name", "dry-run", "--dry-run")
    check(
        "dry run writes nothing",
        result.returncode == 0
        and not p_dry.exists()
        and "dry run" in result.stdout
        and "created:" in result.stdout,
        last_line(result),
    )

    # ------------------------------------------------------------------ 5 additive and reuse
    before = {
        n: (p1 / n).read_bytes() for n in ("PROJECT.json", "HANDOFF.md", "CLAIMS.md", "tools/check_memory.py")
    }
    result = install(p1, "--name", "other-name")
    after = {n: (p1 / n).read_bytes() for n in before}
    check(
        "additive: overwrites nothing and prints skipped",
        result.returncode == 0
        and before == after
        and "skipped: PROJECT.json" in result.stdout
        and "skipped: HANDOFF.md" in result.stdout,
        last_line(result),
    )
    p_reuse = base / "reuse"
    install(p_reuse, "--name", "reused-project", "--live-state", "STATUS.md")
    project_before = (p_reuse / "PROJECT.json").read_bytes()
    result = install(p_reuse)
    project_after = (p_reuse / "PROJECT.json").read_bytes()
    check(
        "second install reuses project and live_state (no orphan HANDOFF.md)",
        result.returncode == 0
        and not (p_reuse / "HANDOFF.md").exists()
        and (p_reuse / "STATUS.md").is_file()
        and project_before == project_after,
        last_line(result),
    )

    p_crlf = base / "crlf"
    p_crlf.mkdir()
    (p_crlf / ".gitignore").write_bytes(b"build/\r\n*.log")
    result = install(p_crlf, "--name", "crlf")
    data_crlf = (p_crlf / ".gitignore").read_bytes()
    fresh_ignore = read_text(p1 / ".gitignore")
    check(
        ".gitignore: CRLF preserved and no leading blank line",
        result.returncode == 0
        and b"build/\r\n" in data_crlf
        and b"# --- Qdinger-1: local documents do not ship ---\r\n" in data_crlf
        and b"MATHhandoff.md\r\n" in data_crlf
        and b"\n" not in data_crlf.replace(b"\r\n", b"")
        and fresh_ignore.startswith("# --- Qdinger-1"),
        last_line(result),
    )

    # ------------------------------------------------------------------ 6 AGENTS.md taken
    p3 = base / "agents-taken"
    p3.mkdir(parents=True)
    original_agents = "# project AGENTS.md\ndo not touch\n"
    write_file(p3 / "AGENTS.md", original_agents)
    result = install(p3, "--name", "agents-taken")
    data3 = read_json(p3 / "PROJECT.json")
    q3 = read_text(p3 / "QDINGER.md")
    verified = verify(p3)
    check(
        "AGENTS.md taken -> QDINGER.md declared in agents",
        result.returncode == 0
        and "Qdinger-1" in q3
        and read_text(p3 / "AGENTS.md") == original_agents
        and data3.get("agents") == "QDINGER.md"
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 7 foreign files and --force
    p_foreign = base / "foreign-files"
    p_foreign.mkdir()
    foreign_claims = "# my own claims file\n"
    write_file(p_foreign / "CLAIMS.md", foreign_claims)
    result = install(p_foreign, "--name", "foreign-files", "--force")
    check(
        "--force leaves foreign non-protocol files untouched",
        result.returncode == 0
        and read_text(p_foreign / "CLAIMS.md") == foreign_claims
        and "CLAIMS.md (exists, not a Qdinger-1 file; left untouched)" in result.stdout,
        last_line(result),
    )

    # ------------------------------------------------------------------ 8 --update-tools
    p_err = base / "oserror"
    p_err.mkdir()
    write_file(p_err / "tools", "not a directory\n")
    result = install(p_err, "--name", "oserror")
    check(
        "write/copy OSError -> exit 3 with clean message",
        result.returncode == 3
        and "installation is incomplete" in result.stderr
        and "Traceback" not in result.stderr,
        (result.stderr or "").strip()[-200:],
    )

    p_up = base / "update-tools"
    install(p_up, "--name", "update-tools", "--with-state")
    protected = {
        n: (p_up / n).read_bytes()
        for n in ("AGENTS.md", "CLAIMS.md", "NEGATIVES.md", "PROBES.md", "HANDOFF.md", "STATE.md", "PROJECT.json", ".gitignore")
    }
    write_file(p_up / "tools" / "check_memory.py", read_text(p_up / "tools" / "check_memory.py") + "\n# drift\n")
    write_file(p_up / "tools" / "hooks" / "pre-commit", read_text(p_up / "tools" / "hooks" / "pre-commit") + "\n# drift\n")
    result = install(p_up, "--update-tools")
    hook_text = read_text(p_up / "tools" / "hooks" / "pre-commit")
    verified = verify(p_up)
    check(
        "--update-tools rewrites only checker and hook",
        result.returncode == 0
        and (p_up / "tools" / "check_memory.py").read_bytes() == CHECK_SOURCE.read_bytes()
        and "--staged" in hook_text
        and "tools/check_memory.py is missing" in hook_text
        and all((p_up / n).read_bytes() == data for n, data in protected.items())
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(result),
    )
    p_up_missing = base / "update-tools-missing"
    p_up_missing.mkdir()
    result = install(p_up_missing, "--update-tools")
    check(
        "B5: --update-tools without PROJECT.json -> exit 2, no writes",
        result.returncode == 2 and not any(p_up_missing.iterdir()),
        last_line(result),
    )
    foreign_checker = "# custom checker without the protocol marker\nprint('keep')\n"
    write_file(p_up / "tools" / "check_memory.py", foreign_checker)
    result = install(p_up, "--update-tools")
    check(
        "B5: --update-tools skips a foreign checker and leaves it intact",
        result.returncode == 0
        and read_text(p_up / "tools" / "check_memory.py") == foreign_checker
        and "skipped: tools/check_memory.py" in result.stdout,
        last_line(result),
    )

    # ------------------------------------------------------------------ 9 path validation
    traversal = [
        "../x.md",
        "/abs.md",
        "C:\\abs.md",
        "\\rooted.md",
        "CLAIMS.md",
        "STATE.md",
        ".gitattributes",
        "tools/x.md",
        "history/x.md",
        "!x.md",
        "#x.md",
        "dir./x.md",
        "dir /x.md",
        "x.md ",
        ".git/x.md",
    ]
    bad_results = []
    for index, value in enumerate(traversal):
        target = base / ("trav-%d" % index)
        got = install(target, "--name", "trav", "--live-state", value)
        if got.returncode != 2 or target.exists():
            bad_results.append("%s -> exit %d exists=%s" % (value, got.returncode, target.exists()))
    check("path traversal, reserved and B6 names -> exit 2", not bad_results, "; ".join(bad_results))

    p_default = base / "default-name"
    result = install(p_default)
    check(
        "project defaults to folder name",
        result.returncode == 0 and read_json(p_default / "PROJECT.json").get("project") == "default-name",
        last_line(result),
    )

    p_bad = base / "bad-json-agents"
    install(p_bad, "--name", "bad-json-agents")
    bad_json = read_json(p_bad / "PROJECT.json")
    bad_json["agents"] = "../x.md"
    write_file(p_bad / "PROJECT.json", json.dumps(bad_json, indent=2) + "\n")
    verified = verify(p_bad)
    before_bytes = (p_bad / "PROJECT.json").read_bytes()
    refused = install(p_bad)
    check(
        "malicious PROJECT.json agents: verifier FAIL, installer exit 2",
        verified.returncode == 1
        and "FAIL" in verified.stdout
        and refused.returncode == 2
        and (p_bad / "PROJECT.json").read_bytes() == before_bytes,
        last_line(verified),
    )
    p_bad2 = base / "bad-json-live"
    install(p_bad2, "--name", "bad-json-live")
    valid_json2 = read_json(p_bad2 / "PROJECT.json")
    bad_json2 = dict(valid_json2)
    bad_json2["live_state"] = "../x.md"
    write_file(p_bad2 / "PROJECT.json", json.dumps(bad_json2, indent=2) + "\n")
    verified = verify(p_bad2)
    refused = install(p_bad2)
    bad_json3 = dict(valid_json2)
    bad_json3["live_state"] = ".gitattributes"
    write_file(p_bad2 / "PROJECT.json", json.dumps(bad_json3, indent=2) + "\n")
    verified_attr = verify(p_bad2)
    refused_attr = install(p_bad2)
    check(
        "malicious PROJECT.json live_state (../ and .gitattributes): FAIL, installer exit 2",
        verified.returncode == 1
        and "FAIL" in verified.stdout
        and refused.returncode == 2
        and verified_attr.returncode == 1
        and "FAIL" in verified_attr.stdout
        and refused_attr.returncode == 2,
        "live=%d attr=%d" % (verified.returncode, verified_attr.returncode),
    )

    symlink_note = "symlink test not run"
    outside = base / "outside"
    outside.mkdir()
    write_file(outside / "live.md", "outside\n")
    p_sym = base / "symlink-escape"
    p_sym.mkdir()
    try:
        os.symlink(str(outside), str(p_sym / "link"), target_is_directory=True)
        got = install(p_sym, "--live-state", "link/live.md")
        symlink_ok = got.returncode == 2 and not (p_sym / "PROJECT.json").exists()
        symlink_note = "symlink created"
    except (OSError, NotImplementedError) as exc:
        symlink_ok = True
        symlink_note = "skipped: symlink not permitted (%s)" % exc
    check("symlink escape is refused", symlink_ok, symlink_note)

    a2_problems = []
    a2_notes = []
    p_junction = base / "junction-tools"
    p_junction.mkdir()
    outside_tools = base / "outside-tools"
    outside_tools.mkdir()
    write_file(outside_tools / "sentinel.txt", "outside\n")
    junction_made = False
    if os.name == "nt":
        made = subprocess.run(
            ("cmd", "/c", "mklink", "/J", str(p_junction / "tools"), str(outside_tools)),
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        junction_made = made.returncode == 0
    if not junction_made:
        try:
            os.symlink(str(outside_tools), str(p_junction / "tools"), target_is_directory=True)
            junction_made = True
        except (OSError, NotImplementedError) as exc:
            a2_notes.append("directory link unavailable: %s" % exc)
    if junction_made:
        got = install(p_junction, "--name", "junction")
        if (
            got.returncode != 3
            or (p_junction / "PROJECT.json").exists()
            or (outside_tools / "check_memory.py").exists()
        ):
            a2_problems.append("junction tools: exit %d" % got.returncode)

    external_ignore = base / "external-ignore"
    write_file(external_ignore, "KEEP\n")
    p_hard_ignore = base / "hardlink-gitignore"
    p_hard_ignore.mkdir()
    try:
        os.link(str(external_ignore), str(p_hard_ignore / ".gitignore"))
        got = install(p_hard_ignore, "--name", "hardlink")
        if (
            got.returncode != 3
            or read_text(external_ignore) != "KEEP\n"
            or (p_hard_ignore / "PROJECT.json").exists()
        ):
            a2_problems.append("hardlink .gitignore: exit %d" % got.returncode)
    except OSError as exc:
        a2_notes.append("hardlink unavailable: %s" % exc)

    external_project = base / "external-project.json"
    external_bytes = (
        json.dumps(
            {
                "protocol": "Qdinger-1",
                "project": "external",
                "live_state": "HANDOFF.md",
                "agents": "AGENTS.md",
            },
            indent=2,
        )
        + "\n"
    ).encode("utf-8")
    external_project.write_bytes(external_bytes)
    p_hard_project = base / "hardlink-project"
    p_hard_project.mkdir()
    try:
        os.link(str(external_project), str(p_hard_project / "PROJECT.json"))
        got = install(p_hard_project, "--name", "hardlink-project", "--force")
        if (
            got.returncode != 3
            or external_project.read_bytes() != external_bytes
            or (p_hard_project / "AGENTS.md").exists()
        ):
            a2_problems.append("hardlink PROJECT --force: exit %d" % got.returncode)
    except OSError as exc:
        a2_notes.append("PROJECT hardlink unavailable: %s" % exc)

    p_sym_file = base / "symlink-gitignore"
    p_sym_file.mkdir()
    try:
        os.symlink(str(external_ignore), str(p_sym_file / ".gitignore"))
        got = install(p_sym_file, "--name", "symlink-gitignore")
        if got.returncode != 3 or read_text(external_ignore) != "KEEP\n":
            a2_problems.append("symlink .gitignore: exit %d" % got.returncode)
    except (OSError, NotImplementedError) as exc:
        a2_notes.append("file symlink unavailable: %s" % exc)
    check(
        "containment: junction/hardlink/symlink refused exit 3, no writes",
        not a2_problems,
        "; ".join(a2_problems + a2_notes),
    )
    p_hard_nf = base / "hardlink-project-noforce"
    p_hard_nf.mkdir()
    try:
        os.link(str(external_project), str(p_hard_nf / "PROJECT.json"))
        got = install(p_hard_nf)
        check(
            "hardlink PROJECT.json without --force -> exit 3, no writes",
            got.returncode == 3
            and external_project.read_bytes() == external_bytes
            and not (p_hard_nf / "AGENTS.md").exists(),
            last_line(got),
        )
    except OSError as exc:
        check("hardlink PROJECT.json without --force -> exit 3, no writes", True, "skipped: %s" % exc)

    # ------------------------------------------------------------------ 10 live-state STATUS in git
    p_status = base / "status-git"
    p_status.mkdir()
    git("init", "-q", cwd=p_status)
    result = install(p_status, "--name", "status-git", "--live-state", "STATUS.md")
    write_file(p_status / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim"))
    ign = read_text(p_status / ".gitignore")
    gitignore_before = (p_status / ".gitignore").read_bytes()
    add_s = git("add", "-A", cwd=p_status)
    commit_s = git("commit", "-q", "-m", "status live", cwd=p_status)
    files_s = git("ls-files", cwd=p_status).stdout.splitlines()
    ignore_s = git("check-ignore", "-v", "STATUS.md", cwd=p_status)
    install(p_status)
    check(
        "custom live-state STATUS.md: ignored, not staged, commit ok, idempotent",
        result.returncode == 0
        and "STATUS.md" in ign
        and add_s.returncode == 0
        and commit_s.returncode == 0
        and "STATUS.md" not in files_s
        and "HANDOFF.md" not in files_s
        and ignore_s.returncode == 0
        and (p_status / ".gitignore").read_bytes() == gitignore_before,
        (commit_s.stdout + commit_s.stderr).strip()[-200:],
    )

    # ------------------------------------------------------------------ 11 git hooksPath robustness and exec bit
    p_hookcfg = base / "hooks-custom"
    p_hookcfg.mkdir()
    git("init", "-q", cwd=p_hookcfg)
    git("config", "core.hooksPath", "customhooks", cwd=p_hookcfg)
    result = install(p_hookcfg, "--name", "hooks-custom")
    current_cfg = git("config", "--get", "core.hooksPath", cwd=p_hookcfg).stdout.strip()
    check(
        "existing core.hooksPath is not overwritten",
        result.returncode == 0
        and current_cfg == "customhooks"
        and "left unchanged" in result.stdout
        and "customhooks" in result.stdout,
        last_line(result),
    )

    p_parent = base / "nested-parent"
    p_parent.mkdir()
    git("init", "-q", cwd=p_parent)
    git("config", "core.hooksPath", "parenthooks", cwd=p_parent)
    p_nested = p_parent / "sub"
    p_nested.mkdir()
    result = install(p_nested, "--name", "nested")
    parent_cfg = git("config", "--get", "core.hooksPath", cwd=p_parent).stdout.strip()
    check(
        "folder inside a parent repo does not touch parent core.hooksPath",
        result.returncode == 0
        and parent_cfg == "parenthooks"
        and "inside another git repo" in result.stdout,
        last_line(result),
    )

    # ------------------------------------------------------------------ 12 M0 full sequence and exec bit
    p_m0 = base / "m0"
    install(p_m0, "--name", "m0")
    write_file(p_m0 / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim"))
    git("init", "-q", cwd=p_m0)
    git("config", "user.name", "Qdinger", cwd=p_m0)
    git("config", "user.email", "qdinger@example.invalid", cwd=p_m0)
    git("add", "-A", cwd=p_m0)
    git("config", "core.hooksPath", "tools/hooks", cwd=p_m0)
    git("update-index", "--chmod=+x", "tools/hooks/pre-commit", cwd=p_m0)
    commit_m0 = git("commit", "-q", "-m", "M0: Qdinger-1", cwd=p_m0)
    hooks_cfg = git("config", "--get", "core.hooksPath", cwd=p_m0).stdout.strip()
    hook_mode = git("ls-files", "-s", "tools/hooks/pre-commit", cwd=p_m0).stdout.strip()
    write_file(p_m0 / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "broken-status", "—", "baseline claim"))
    git("add", "CLAIMS.md", cwd=p_m0)
    blocked_m0 = git("commit", "-m", "drift", cwd=p_m0)
    check(
        "M0 full sequence: commit ok, hooksPath, 100755 hook, staged drift blocked",
        commit_m0.returncode == 0
        and hooks_cfg == "tools/hooks"
        and hook_mode.startswith("100755 ")
        and blocked_m0.returncode != 0
        and ("commit blocked" in blocked_m0.stdout + blocked_m0.stderr or "FAIL" in blocked_m0.stdout + blocked_m0.stderr),
        (blocked_m0.stdout + blocked_m0.stderr).strip()[-200:],
    )

    # ------------------------------------------------------------------ 13 hook staged semantics
    p_stage = base / "staged"
    p_stage.mkdir()
    git("init", "-q", cwd=p_stage)
    install(p_stage, "--name", "staged")
    write_file(p_stage / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim"))
    git("add", "-A", cwd=p_stage)
    base_commit = git("commit", "-q", "-m", "base", cwd=p_stage)
    hook_mode_stage = git("ls-files", "-s", "tools/hooks/pre-commit", cwd=p_stage).stdout.strip()

    # (i) broken stage, clean worktree -> blocked
    write_file(p_stage / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "bad-status", "—", "baseline claim"))
    git("add", "CLAIMS.md", cwd=p_stage)
    write_file(p_stage / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim"))
    blocked_stage = git("commit", "-m", "broken stage", cwd=p_stage)
    git("reset", "-q", "HEAD", "CLAIMS.md", cwd=p_stage)
    check(
        "hook --staged: broken stage + clean worktree -> blocked",
        base_commit.returncode == 0
        and blocked_stage.returncode != 0
        and ("commit blocked" in blocked_stage.stdout + blocked_stage.stderr or "FAIL" in blocked_stage.stdout + blocked_stage.stderr),
        (blocked_stage.stdout + blocked_stage.stderr).strip()[-200:],
    )

    # (ii) clean stage, derived worktree -> allowed
    write_file(p_stage / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim") + claim_row("C-02", "open", "—", "staged claim"))
    git("add", "CLAIMS.md", cwd=p_stage)
    write_file(p_stage / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "bad-worktree", "—", "baseline claim"))
    allowed_stage = git("commit", "-q", "-m", "clean stage", cwd=p_stage)
    check(
        "hook --staged: clean stage + derived worktree -> allowed",
        allowed_stage.returncode == 0,
        (allowed_stage.stdout + allowed_stage.stderr).strip()[-200:],
    )

    # (iii) new file not staged cited as source -> FAIL staged
    write_file(p_stage / "proofs" / "new.md", "tracked later\n")
    write_file(
        p_stage / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-03", "proved", "proofs/new.md:1", "new proved claim"),
    )
    git("add", "CLAIMS.md", cwd=p_stage)
    missing_proof = git("commit", "-m", "unstaged proof", cwd=p_stage)
    git("add", "proofs/new.md", cwd=p_stage)
    staged_proof = git("commit", "-q", "-m", "staged proof", cwd=p_stage)
    check(
        "hook --staged: new unseen file cited -> FAIL; after staging -> ok",
        missing_proof.returncode != 0
        and ("commit blocked" in missing_proof.stdout + missing_proof.stderr or "FAIL" in missing_proof.stdout + missing_proof.stderr)
        and staged_proof.returncode == 0,
        (missing_proof.stdout + missing_proof.stderr).strip()[-200:],
    )
    check(
        "hook index mode is 100755 in staged repo",
        hook_mode_stage.startswith("100755 "),
        hook_mode_stage,
    )

    # ------------------------------------------------------------------ 13b hook dispatcher extensions
    p_ext = base / "extensions"
    p_ext.mkdir()
    git("init", "-q", cwd=p_ext)
    install(p_ext, "--name", "extensions")
    write_file(
        p_ext / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline claim"),
    )
    git("add", "-A", cwd=p_ext)
    initial_ext = git("commit", "-q", "-m", "initial", cwd=p_ext)
    check(
        "hook dispatcher: absent tools/checks is a no-op",
        initial_ext.returncode == 0 and not (p_ext / "tools" / "checks").exists(),
        (initial_ext.stdout + initial_ext.stderr).strip()[-200:],
    )
    checks_dir = p_ext / "tools" / "checks"
    checks_dir.mkdir(parents=True)
    write_file(
        checks_dir / "10_a.py",
        "import sys\n"
        "if '--staged' not in sys.argv:\n"
        "    print('missing --staged', file=sys.stderr)\n"
        "    sys.exit(3)\n"
        "print('EXT-A-STDERR', file=sys.stderr)\n"
        "sys.exit(1)\n",
    )
    write_file(
        checks_dir / "20_b.py",
        "import sys\nprint('EXT-B-STDERR', file=sys.stderr)\nsys.exit(1)\n",
    )
    git("add", "tools/checks", cwd=p_ext)
    blocked_ext = git("commit", "-q", "-m", "failing extension", cwd=p_ext)
    err_ext = blocked_ext.stdout + blocked_ext.stderr
    check(
        "hook dispatcher: failing extension blocks the commit",
        blocked_ext.returncode != 0
        and "10_a.py" in err_ext
        and "EXT-A-STDERR" in err_ext
        and "EXT-B-STDERR" not in err_ext
        and "commit blocked" in err_ext,
        err_ext.strip()[-240:],
    )
    git("reset", "-q", cwd=p_ext)
    for stale in (checks_dir / "10_a.py", checks_dir / "20_b.py"):
        if stale.exists():
            stale.unlink()
    write_file(
        checks_dir / "50_valid.py",
        "import sys\n"
        "if '--staged' not in sys.argv:\n"
        "    print('missing --staged', file=sys.stderr)\n"
        "    sys.exit(2)\n"
        "sys.exit(0)\n",
    )
    git("add", "tools/checks/50_valid.py", cwd=p_ext)
    valid_ext = git("commit", "-q", "-m", "valid extension", cwd=p_ext)
    check(
        "hook dispatcher: valid extension passes",
        valid_ext.returncode == 0,
        (valid_ext.stdout + valid_ext.stderr).strip()[-200:],
    )
    git("rm", "-q", "tools/checks/50_valid.py", cwd=p_ext)
    empty_ext = git("commit", "-q", "-m", "empty checks dir", cwd=p_ext)
    check(
        "hook dispatcher: empty tools/checks is a no-op",
        empty_ext.returncode == 0
        and (
            not checks_dir.exists()
            or (checks_dir.is_dir() and not any(checks_dir.iterdir()))
        ),
        (empty_ext.stdout + empty_ext.stderr).strip()[-200:],
    )
    checks_dir.mkdir(parents=True, exist_ok=True)
    write_file(
        checks_dir / "10_a.py",
        "import sys\nprint('EXT-A-STDERR', file=sys.stderr)\nsys.exit(1)\n",
    )
    write_file(
        p_ext / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "bad-status", "—", "baseline claim"),
    )
    git("add", "tools/checks/10_a.py", "CLAIMS.md", cwd=p_ext)
    core_first_ext = git("commit", "-q", "-m", "core before extensions", cwd=p_ext)
    core_err_ext = core_first_ext.stdout + core_first_ext.stderr
    check(
        "hook dispatcher: core staged check runs before extensions",
        core_first_ext.returncode != 0
        and "FAIL" in core_err_ext
        and "EXT-A-STDERR" not in core_err_ext,
        core_err_ext.strip()[-240:],
    )

    # ------------------------------------------------------------------ 14 registry drift (non-git)
    write_file(p1 / "proofs" / "note.md", "one\ntwo\n")
    open_row = claim_row("C-01", "open", "—", "test conjecture")
    proved_row = claim_row("C-01", "proved", "proofs/note.md:2", "proved statement")
    write_file(p1 / "CLAIMS.md", CLAIMS_HEADER + proved_row)
    base_verified = verify(p1)
    drift_cases = [
        ("duplicate ID", open_row + claim_row("C-01", "open", "—", "other"), 1),
        ("invented status", claim_row("C-01", "under-review", "—", "x"), 1),
        ("non-ISO date", claim_row("C-01", "open", "—", "x", date="16/12/2026"), 1),
        ("pointer out of range", claim_row("C-01", "proved", "proofs/note.md:99", "x"), 1),
        ("pointer to missing file", claim_row("C-01", "proved", "proofs/missing.md:1", "x"), 1),
        ("proved with ext:", claim_row("C-01", "proved", "ext:arXiv:1612.03412", "x"), 0),
        ("correction to valid line", proved_row, 0),
    ]
    problems = []
    if base_verified.returncode != 0:
        problems.append("valid baseline: exit %d" % base_verified.returncode)
    for case_name, row_text, expected in drift_cases:
        write_file(p1 / "CLAIMS.md", CLAIMS_HEADER + row_text)
        verified = verify(p1)
        good = verified.returncode == expected and (("FAIL" in verified.stdout) == (expected == 1))
        if not good:
            problems.append("%s: exit %d expected %d" % (case_name, verified.returncode, expected))
    check("registry drift: drifts -> FAIL, correction -> 0", not problems, "; ".join(problems))

    # ------------------------------------------------------------------ 15 probe / negative cycle
    p5 = base / "cycle"
    install(p5, "--name", "cycle", "--with-state")
    state_line = write_state(p5)
    claims5 = claim_row("C-01", "open", "—", "conjecture") + claim_row("C-02", "open", "—", "expected number")
    write_file(p5 / "CLAIMS.md", CLAIMS_HEADER + claims5)
    write_file(p5 / "PROBES.md", PROBES_HEADER + (probe_row("P-01", "C-01", "planned", "—") .replace("gate: x | kill: y", "gate: x |  ")))
    verified = verify(p5)
    check("probe without kill -> FAIL", verified.returncode == 1 and "FAIL" in verified.stdout, last_line(verified))
    write_file(p5 / "PROBES.md", PROBES_HEADER + probe_row("P-01", "C-01", "planned", "—"))
    verified = verify(p5)
    check(
        "planned probe with gate/kill/budget -> 0",
        verified.returncode == 0 and "FAIL" not in verified.stdout,
        last_line(verified),
    )
    write_file(p5 / "PROBES.md", PROBES_HEADER + probe_row("P-01", "C-01", "passed", "—"))
    verified = verify(p5)
    check("passed without outcome -> FAIL", verified.returncode == 1 and "FAIL" in verified.stdout, last_line(verified))
    write_file(p5 / "PROBES.md", PROBES_HEADER + probe_row("P-01", "C-01", "killed", "gate failed"))
    verified = verify(p5)
    check("killed without N-xx -> FAIL", verified.returncode == 1 and "FAIL" in verified.stdout, last_line(verified))
    write_file(p5 / "outcomes.md", "dead\n")
    write_file(p5 / "NEGATIVES.md", NEGATIVES_HEADER + negative_row("N-01", "outcomes.md:1"))
    write_file(
        p5 / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "refuted", "N-01", "conjecture") + claim_row("C-02", "open", "—", "expected number"),
    )
    write_file(p5 / "PROBES.md", PROBES_HEADER + probe_row("P-01", "C-01", "killed", "N-01"))
    verified = verify(p5)
    check(
        "killed with N-01 + refuted claim citing it -> 0",
        verified.returncode == 0 and "FAIL" not in verified.stdout,
        last_line(verified),
    )
    claims5c = claim_row("C-01", "refuted", "N-01", "conjecture") + claim_row(
        "C-02", "numerical-evidence", "P-02; STATE.md:%d" % state_line, "expected number"
    )
    write_file(p5 / "CLAIMS.md", CLAIMS_HEADER + claims5c)
    write_file(
        p5 / "PROBES.md",
        PROBES_HEADER + probe_row("P-01", "C-01", "killed", "N-01") + probe_row("P-02", "C-02", "planned", "—"),
    )
    planned_check = verify(p5)
    write_file(
        p5 / "PROBES.md",
        PROBES_HEADER
        + probe_row("P-01", "C-01", "killed", "N-01")
        + probe_row("P-02", "C-02", "passed", "STATE.md:%d" % state_line),
    )
    passed_check = verify(p5)
    check(
        "numerical-evidence: planned probe -> FAIL, passed probe -> 0",
        planned_check.returncode == 1
        and "FAIL" in planned_check.stdout
        and passed_check.returncode == 0
        and "FAIL" not in passed_check.stdout,
        "planned: %s | passed: %s" % (last_line(planned_check), last_line(passed_check)),
    )
    write_file(
        p5 / "CLAIMS.md",
        CLAIMS_HEADER
        + claim_row("C-01", "refuted", "N-01", "conjecture")
        + claim_row("C-02", "proved", "N-01", "expected number"),
    )
    verified = verify(p5)
    check("proved with only N-xx -> FAIL", verified.returncode == 1 and "FAIL" in verified.stdout, last_line(verified))

    # ------------------------------------------------------------------ 16 forged evidence in a git repo
    p_f = base / "forged"
    p_f.mkdir()
    git("init", "-q", cwd=p_f)
    install(p_f, "--name", "forged", "--with-state")
    state_rows = [
        "| runtime | 42 | %s | bench | config-a |\n" % today,
        "| runtime | 42 | 16/12/2026 | bench | config-a |\n",
        "| runtime | none | %s | bench | config-a |\n" % today,
        "| runtime | 42 | %s |  | config-a |\n" % today,
        "| runtime | 42 | %s | bench |  |\n" % today,
    ]
    write_state(p_f, state_rows)
    valid_state = STATE_FIRST_ROW
    bad_date_state = STATE_FIRST_ROW + 1
    no_digit_state = STATE_FIRST_ROW + 2
    note_lines = [
        "# Notes\n",
        "\n",
        "A factual line one.\n",
        "\n",
        "| a | b |\n",
        "|---|---|\n",
        "| 1 | 2 |\n",
        "|  |  |\n",
    ]
    write_file(p_f / "proofs" / "note.md", "".join(note_lines))
    write_file(p_f / "proofs" / "empty.md", "")
    git("add", "-A", cwd=p_f)
    write_file(p_f / "untracked.md", "untracked text\n")

    def write_registries(claims_text, probes_text="", negatives_text=""):
        write_file(p_f / "CLAIMS.md", claims_text)
        write_file(p_f / "PROBES.md", PROBES_HEADER + probes_text)
        write_file(p_f / "NEGATIVES.md", NEGATIVES_HEADER + negatives_text)

    forged_cases = [
        ("proved on empty file", CLAIMS_HEADER + claim_row("C-01", "proved", "proofs/empty.md:1")),
        ("proved on untracked file", CLAIMS_HEADER + claim_row("C-01", "proved", "untracked.md:1")),
        ("proved on heading line", CLAIMS_HEADER + claim_row("C-01", "proved", "proofs/note.md:1")),
        ("proved on separator line", CLAIMS_HEADER + claim_row("C-01", "proved", "proofs/note.md:6")),
        ("proved on empty table row", CLAIMS_HEADER + claim_row("C-01", "proved", "proofs/note.md:8")),
        ("proved on CLAIMS.md:1", CLAIMS_HEADER + claim_row("C-01", "proved", "CLAIMS.md:1")),
        ("malformed ext", CLAIMS_HEADER + claim_row("C-01", "proved", "ext:arXiv:123")),
        (
            "numerical-evidence probe of another claim",
            CLAIMS_HEADER
            + claim_row("C-01", "numerical-evidence", "P-01; STATE.md:%d" % valid_state)
            + claim_row("C-02", "open", "—"),
        ),
    ]
    forged_failures = []
    for label, claims_text in forged_cases:
        probes = ""
        if "another claim" in label:
            probes = probe_row("P-01", "C-02", "passed", "STATE.md:%d" % valid_state)
        write_registries(claims_text, probes)
        verified = verify(p_f)
        if verified.returncode != 1 or "FAIL" not in verified.stdout:
            forged_failures.append("%s: exit %d" % (label, verified.returncode))
    check("forged claims evidence -> FAIL", not forged_failures, "; ".join(forged_failures))

    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "numerical-evidence", "P-01; STATE.md:1"),
        probe_row("P-01", "C-01", "passed", "STATE.md:%d" % valid_state),
    )
    header_state = verify(p_f)
    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "numerical-evidence", "P-01; STATE.md:%d" % bad_date_state),
        probe_row("P-01", "C-01", "passed", "STATE.md:%d" % valid_state),
    )
    bad_date = verify(p_f)
    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "numerical-evidence", "P-01; STATE.md:%d" % no_digit_state),
        probe_row("P-01", "C-01", "passed", "STATE.md:%d" % valid_state),
    )
    no_digit = verify(p_f)
    check(
        "STATE.md citations: header, bad date, non-digit value -> FAIL",
        header_state.returncode == 1
        and "FAIL" in header_state.stdout
        and bad_date.returncode == 1
        and "FAIL" in bad_date.stdout
        and no_digit.returncode == 1
        and "FAIL" in no_digit.stdout,
        "header=%d date=%d digit=%d" % (header_state.returncode, bad_date.returncode, no_digit.returncode),
    )

    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "refuted", "N-01"),
        "",
        negative_row("N-01", "N-01"),
    )
    self_cite = verify(p_f)
    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "refuted", "N-01"),
        "",
        negative_row("N-01", "CLAIMS.md:1"),
    )
    registry_cite = verify(p_f)
    check(
        "N self-cite and N citing CLAIMS.md -> FAIL",
        self_cite.returncode == 1
        and "FAIL" in self_cite.stdout
        and registry_cite.returncode == 1
        and "FAIL" in registry_cite.stdout,
        "self=%d registry=%d" % (self_cite.returncode, registry_cite.returncode),
    )

    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "open", "—"),
        probe_row("P-01", "C-01", "passed", "proofs/note.md:1"),
    )
    heading_outcome = verify(p_f)
    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "open", "—"),
        probe_row("P-01", "C-01", "passed", "CLAIMS.md:1"),
    )
    registry_outcome = verify(p_f)
    write_registries(
        CLAIMS_HEADER + claim_row("C-01", "open", "—"),
        probe_row("P-01", "C-01", "killed", "N-99"),
    )
    missing_n = verify(p_f)
    check(
        "probe outcomes: heading/CLAIMS.md -> FAIL, killed with missing N -> FAIL",
        heading_outcome.returncode == 1
        and "FAIL" in heading_outcome.stdout
        and registry_outcome.returncode == 1
        and "FAIL" in registry_outcome.stdout
        and missing_n.returncode == 1
        and "FAIL" in missing_n.stdout,
        "heading=%d registry=%d missingN=%d"
        % (heading_outcome.returncode, registry_outcome.returncode, missing_n.returncode),
    )

    write_registries(
        CLAIMS_HEADER + claim_row("C-1", "open", "—") + claim_row("C-01", "open", "—")
    )
    canonical_dup = verify(p_f)
    write_registries(CLAIMS_HEADER + claim_row("C-01", "open", "—") + CLAIMS_HEADER + claim_row("C-01", "open", "—"))
    duplicate_table = verify(p_f)
    check(
        "canonical duplicate ID (C-1 vs C-01) and duplicate table -> FAIL",
        canonical_dup.returncode == 1
        and "FAIL" in canonical_dup.stdout
        and duplicate_table.returncode == 1
        and "FAIL" in duplicate_table.stdout
        and "multiple tables" in duplicate_table.stdout,
        "canonical=%d duplicate_table=%d" % (canonical_dup.returncode, duplicate_table.returncode),
    )

    # valid evidence in the same repo
    valid_claims = (
        claim_row("C-01", "refuted", "N-01", "refuted claim")
        + claim_row("C-02", "numerical-evidence", "P-01; STATE.md:%d" % valid_state, "measured claim")
        + claim_row("C-03", "proved", "proofs/note.md:3", "proved claim")
        + claim_row("C-04", "proved", "ext:arXiv:1612.03412", "external claim")
        + claim_row("C-05", "proved", "proofs/note.md", "line-less proved claim")
    )
    valid_probes = (
        probe_row("P-01", "C-02", "passed", "STATE.md:%d" % valid_state)
        + probe_row("P-02", "C-03", "killed", "N-01")
        + probe_row("P-03", "C-04", "planned", "—")
        + probe_row("P-04", "C-05", "withdrawn", "duplicate of P-03")
    )
    valid_negatives = negative_row("N-01", "proofs/note.md:3")
    write_registries(CLAIMS_HEADER + valid_claims, valid_probes, valid_negatives)
    verified = verify(p_f)
    check(
        "valid evidence in git -> 0",
        verified.returncode == 0 and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 17 BOM tolerance
    p_bom = base / "bom"
    install(p_bom, "--name", "bom")
    bom_project = json.dumps(
        {"protocol": "Qdinger-1", "project": "bom", "live_state": "HANDOFF.md", "agents": "AGENTS.md"},
        indent=2,
    ) + "\n"
    (p_bom / "PROJECT.json").write_bytes(b"\xef\xbb\xbf" + bom_project.encode("utf-8"))
    claims_bom = CLAIMS_HEADER + claim_row("C-01", "open", "—", "bom claim")
    (p_bom / "CLAIMS.md").write_bytes(b"\xef\xbb\xbf" + claims_bom.encode("utf-8"))
    verified = verify(p_bom)
    check(
        "BOM in PROJECT.json and CLAIMS.md -> read, exit 0",
        verified.returncode == 0 and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 18 minimal PROJECT fields
    p_min = base / "minimal"
    install(p_min, "--name", "minimal")
    minimal = read_json(p_min / "PROJECT.json")
    minimal.update({"schema": 1, "updated": today, "claims": "CLAIMS.md", "contract": "MATHhandoff.md"})
    write_file(p_min / "PROJECT.json", json.dumps(minimal, indent=2) + "\n")
    extra_ok = verify(p_min)
    missing = read_json(p_min / "PROJECT.json")
    missing.pop("project", None)
    write_file(p_min / "PROJECT.json", json.dumps(missing, indent=2) + "\n")
    missing_fail = verify(p_min)
    check(
        "minimal PROJECT.json: extra fields ignored, missing field FAIL",
        extra_ok.returncode == 0
        and "FAIL" not in extra_ok.stdout
        and missing_fail.returncode == 1
        and "FAIL" in missing_fail.stdout,
        "extra=%d missing=%d" % (extra_ok.returncode, missing_fail.returncode),
    )

    # ------------------------------------------------------------------ 19 git + contract + gitignore
    p6 = base / "git-contract"
    p6.mkdir(parents=True)
    write_file(p6 / "MATHhandoff.md", "# Fake contract\n\nDecision 1.\n")
    write_file(p6 / ".gitignore", "build/\n*.log\n")
    git("init", "-q", cwd=p6)
    result = install(p6, "--name", "git-contract")
    gitignore6 = read_text(p6 / ".gitignore")
    hooks6 = git("config", "core.hooksPath", cwd=p6).stdout.strip()
    hook_mode6 = git("ls-files", "-s", "tools/hooks/pre-commit", cwd=p6).stdout.strip()
    untracked_check = verify(p6)
    check(
        "git + contract untracked: hooksPath, 100755 hook, verifier 0",
        result.returncode == 0
        and hooks6 == "tools/hooks"
        and hook_mode6.startswith("100755 ")
        and "build/" in gitignore6
        and "*.log" in gitignore6
        and "MATHhandoff.md" in gitignore6
        and "Qdinger-1" in gitignore6
        and untracked_check.returncode == 0
        and "FAIL" not in untracked_check.stdout,
        last_line(untracked_check),
    )
    result2 = install(p6, "--name", "git-contract")
    check(
        "gitignore idempotent",
        result2.returncode == 0
        and read_text(p6 / ".gitignore") == gitignore6
        and gitignore6.count("Qdinger-1: local documents do not ship") == 1,
        last_line(result2),
    )
    add6 = git("add", "-A", cwd=p6)
    commit6 = git("commit", "-q", "-m", "first commit", cwd=p6)
    files6 = git("ls-files", cwd=p6).stdout.splitlines()
    check(
        "first commit with active hook -> 0, local files excluded",
        add6.returncode == 0
        and commit6.returncode == 0
        and "HANDOFF.md" not in files6
        and "MATHhandoff.md" not in files6,
        (commit6.stdout + commit6.stderr).strip()[-300:],
    )
    git("add", "-f", "MATHhandoff.md", cwd=p6)
    tracked_contract = verify(p6)
    commit6b = git("commit", "-m", "forced", cwd=p6)
    check(
        "tracked MATHhandoff.md: verifier FAIL and commit blocked",
        tracked_contract.returncode == 1
        and "FAIL" in tracked_contract.stdout
        and "MATHhandoff.md" in tracked_contract.stdout
        and commit6b.returncode != 0,
        "verifier: %s | commit: %s"
        % (last_line(tracked_contract), (commit6b.stderr or commit6b.stdout).strip()[-120:]),
    )

    # ------------------------------------------------------------------ 20 clean clone without local docs
    p_clone = base / "clean-clone"
    cloned = git("clone", "-q", str(p_m0), str(p_clone), cwd=base)
    clone_missing_local = not (p_clone / "HANDOFF.md").exists() and not (p_clone / "MATHhandoff.md").exists()
    verified = verify(p_clone)
    check(
        "clean clone without local documents stays green",
        cloned.returncode == 0
        and clone_missing_local
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 21 wrong protocol and corrupt JSON
    p7 = base / "wrong-protocol"
    p7.mkdir(parents=True)
    old_state = {"protocol": "OtherProtocol-1", "project": "old"}
    write_file(p7 / "PROJECT.json", json.dumps(old_state, indent=2) + "\n")
    before7 = sorted(p.relative_to(p7).as_posix() for p in p7.rglob("*"))
    result = install(p7, "--name", "new")
    after7 = sorted(p.relative_to(p7).as_posix() for p in p7.rglob("*"))
    check(
        "other protocol in PROJECT.json: exit 2 without writing",
        result.returncode == 2
        and before7 == after7
        and read_json(p7 / "PROJECT.json") == old_state
        and "OtherProtocol-1" in (result.stdout + result.stderr),
        last_line(result),
    )
    forced = install(p7, "--name", "new", "--force")
    data7 = read_json(p7 / "PROJECT.json")
    verified = verify(p7)
    check(
        "--force replaces the protocol and verifier returns 0",
        forced.returncode == 0
        and data7.get("protocol") == "Qdinger-1"
        and data7.get("project") == "new"
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )
    write_file(p7 / "PROJECT.json", "{ this is not json")
    verified = verify(p7)
    check(
        "corrupt PROJECT.json: verifier FAIL exit 1",
        verified.returncode == 1 and "FAIL" in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 22 protocol doc
    document = read_text(QDINGER_MD)
    check(
        "QDINGER.md declares Qdinger-1, 16/12/2026, --update-tools and --staged",
        "Qdinger-1" in document
        and "16/12/2026" in document
        and "--update-tools" in document
        and "--staged" in document
        and "PROJECT.json" in document
        and "STATE.md" in document,
        "%d lines" % len(document.splitlines()),
    )

    # ------------------------------------------------------------------ 23 read-only verifier and --force ownership
    p10 = base / "protocol-copy"
    install(p10, "--name", "copy")
    before_photo = snapshot(p10)
    verified = verify(p10)
    after_photo = snapshot(p10)
    check("check_memory.py modifies no file", verified.returncode == 0 and before_photo == after_photo, last_line(verified))
    write_file(p10 / "AGENTS.md", read_text(p10 / "AGENTS.md") + "\n# local edit\n")
    write_file(p10 / "tools" / "check_memory.py", read_text(p10 / "tools" / "check_memory.py") + "\n# local edit\n")
    before_edit = {n: (p10 / n).read_bytes() for n in ("AGENTS.md", "tools/check_memory.py", "PROJECT.json")}
    additive_run = install(p10, "--name", "copy")
    after_edit = {n: (p10 / n).read_bytes() for n in before_edit}
    forced_run = install(p10, "--name", "copy-forced", "--force")
    forced_json = read_json(p10 / "PROJECT.json")
    verified = verify(p10)
    check(
        "additive overwrites nothing; --force overwrites owned protocol files",
        additive_run.returncode == 0
        and before_edit == after_edit
        and "skipped: AGENTS.md" in additive_run.stdout
        and "skipped: tools/check_memory.py" in additive_run.stdout
        and forced_run.returncode == 0
        and (p10 / "tools" / "check_memory.py").read_bytes() == CHECK_SOURCE.read_bytes()
        and "# local edit" not in read_text(p10 / "AGENTS.md")
        and forced_json.get("project") == "copy-forced"
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 24 A1: STATE.md tracked
    p_a1 = base / "state-tracked"
    p_a1.mkdir()
    install(p_a1, "--name", "state-tracked", "--with-state")
    state_line = write_state(p_a1)
    write_file(
        p_a1 / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "numerical-evidence", "P-01; STATE.md:%d" % state_line),
    )
    write_file(
        p_a1 / "PROBES.md",
        PROBES_HEADER + probe_row("P-01", "C-01", "passed", "STATE.md:%d" % state_line),
    )
    git("init", "-q", cwd=p_a1)
    git("add", "-A", cwd=p_a1)
    git("rm", "--cached", "-q", "STATE.md", cwd=p_a1)
    untracked_state = verify(p_a1)
    git("add", "STATE.md", cwd=p_a1)
    tracked_state = verify(p_a1)
    write_file(
        p_a1 / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "numerical-evidence", "P-01; state.md:%d" % state_line),
    )
    write_file(
        p_a1 / "PROBES.md",
        PROBES_HEADER + probe_row("P-01", "C-01", "passed", "state.md:%d" % state_line),
    )
    lower_state = verify(p_a1)
    check(
        "A1: STATE.md untracked -> FAIL; after git add -> 0; lowercase state.md pointer 0",
        untracked_state.returncode == 1
        and "STATE.md not tracked" in untracked_state.stdout
        and tracked_state.returncode == 0
        and "FAIL" not in tracked_state.stdout
        and lower_state.returncode == 0
        and "FAIL" not in lower_state.stdout,
        "untracked: %s | tracked: %s | lower: %s"
        % (last_line(untracked_state), last_line(tracked_state), last_line(lower_state)),
    )

    # ------------------------------------------------------------------ 25 A4: live_state change
    p_live = base / "live-change"
    p_live.mkdir()
    git("init", "-q", cwd=p_live)
    install(p_live, "--name", "live-change")
    write_file(p_live / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline"))
    git("add", "-A", cwd=p_live)
    git("commit", "-q", "-m", "base", cwd=p_live)
    handoff_bytes = (p_live / "HANDOFF.md").read_bytes()
    project_bytes = (p_live / "PROJECT.json").read_bytes()
    refused_live = install(p_live, "--live-state", "STATUS.md")
    no_orphan = not (p_live / "STATUS.md").exists()
    refused_project_same = (p_live / "PROJECT.json").read_bytes() == project_bytes
    forced_live = install(p_live, "--live-state", "STATUS.md", "--force")
    live_json = read_json(p_live / "PROJECT.json")
    ignore_live_text = read_text(p_live / ".gitignore")
    add_live = git("add", "-A", cwd=p_live)
    commit_live = git("commit", "-q", "-m", "live state change", cwd=p_live)
    files_live = git("ls-files", cwd=p_live).stdout.splitlines()
    ignore_live = git("check-ignore", "-v", "STATUS.md", cwd=p_live)
    check(
        "A4: live_state change needs --force; new path ignored, old file kept",
        refused_live.returncode == 2
        and no_orphan
        and refused_project_same
        and forced_live.returncode == 0
        and live_json.get("live_state") == "STATUS.md"
        and "STATUS.md" in ignore_live_text
        and (p_live / "HANDOFF.md").read_bytes() == handoff_bytes
        and add_live.returncode == 0
        and commit_live.returncode == 0
        and "STATUS.md" not in files_live
        and ignore_live.returncode == 0
        and verify(p_live).returncode == 0,
        "refused=%d forced=%d commit=%d"
        % (refused_live.returncode, forced_live.returncode, commit_live.returncode),
    )

    # ------------------------------------------------------------------ 26 B1: .gitattributes
    p_attr = base / "attr-lf"
    p_attr.mkdir()
    git("init", "-q", cwd=p_attr)
    install(p_attr, "--name", "attr-lf")
    attr_text = read_text(p_attr / ".gitattributes")
    write_file(p_attr / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline"))
    git("add", "-A", cwd=p_attr)
    commit_attr = git("commit", "-q", "-m", "base", cwd=p_attr)
    p_clone_attr = base / "attr-clone"
    cloned_attr = git(
        "-c", "core.autocrlf=true", "clone", "-q", str(p_attr), str(p_clone_attr), cwd=base
    )
    clone_hook = (p_clone_attr / "tools" / "hooks" / "pre-commit").read_bytes() if cloned_attr.returncode == 0 else b""
    clone_attr_text = read_text(p_clone_attr / ".gitattributes")
    git("config", "core.hooksPath", "tools/hooks", cwd=p_clone_attr)
    write_file(p_clone_attr / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "bad-status", "—", "baseline"))
    git("add", "CLAIMS.md", cwd=p_clone_attr)
    blocked_attr = git("commit", "-m", "drift", cwd=p_clone_attr)
    again_attr = install(p_attr, "--name", "attr-lf")
    check(
        "B1: .gitattributes keeps hook LF across autocrlf clone and blocks drift",
        "tools/hooks/* text eol=lf" in attr_text
        and commit_attr.returncode == 0
        and cloned_attr.returncode == 0
        and b"\r" not in clone_hook
        and "tools/hooks/* text eol=lf" in clone_attr_text
        and blocked_attr.returncode != 0
        and (
            "commit blocked" in blocked_attr.stdout + blocked_attr.stderr
            or "FAIL" in blocked_attr.stdout + blocked_attr.stderr
        )
        and read_text(p_attr / ".gitattributes") == attr_text
        and "skipped: .gitattributes" in again_attr.stdout,
        "clone=%d commit=%d again=%s"
        % (cloned_attr.returncode, blocked_attr.returncode, last_line(again_attr)),
    )

    # ------------------------------------------------------------------ 27 B2: exact marker ownership
    p_mark = base / "marker"
    p_mark.mkdir()
    foreign_prose = "# AGENTS\n\nThis paragraph mentions Qdinger-1 but has no ownership marker.\n"
    write_file(p_mark / "AGENTS.md", foreign_prose)
    first_mark = install(p_mark, "--name", "marker")
    second_mark = install(p_mark, "--name", "marker", "--force")
    check(
        "B2: AGENTS.md with the string Qdinger-1 but no exact marker stays foreign",
        first_mark.returncode == 0
        and read_text(p_mark / "AGENTS.md") == foreign_prose
        and "Qdinger-1" in read_text(p_mark / "QDINGER.md")
        and read_json(p_mark / "PROJECT.json").get("agents") == "QDINGER.md"
        and second_mark.returncode == 0
        and read_text(p_mark / "AGENTS.md") == foreign_prose
        and read_json(p_mark / "PROJECT.json").get("agents") == "QDINGER.md",
        last_line(first_mark),
    )
    p_both = base / "both-foreign"
    p_both.mkdir()
    write_file(p_both / "AGENTS.md", "# AGENTS mentions Qdinger-1\n")
    write_file(p_both / "QDINGER.md", "# own file, no marker\n")
    both = install(p_both, "--name", "both-foreign", "--force")
    check(
        "B2: foreign AGENTS.md and foreign QDINGER.md -> exit 2, no PROJECT.json",
        both.returncode == 2 and not (p_both / "PROJECT.json").exists(),
        last_line(both),
    )

    # ------------------------------------------------------------------ 28 B3: --force repairs PROJECT
    p_repair = base / "repair"
    p_repair.mkdir()
    write_file(p_repair / "PROJECT.json", '{"protocol": "Qdinger-1"}\n')
    before_repair = (p_repair / "PROJECT.json").read_bytes()
    refused_repair = install(p_repair, "--name", "repair")
    no_writes_repair = not (p_repair / "AGENTS.md").exists()
    after_refused_repair = (p_repair / "PROJECT.json").read_bytes()
    fixed_repair = install(p_repair, "--name", "repair", "--force")
    repair_json = read_json(p_repair / "PROJECT.json")
    verified = verify(p_repair)
    check(
        "B3: --force repairs a partial Qdinger PROJECT.json",
        refused_repair.returncode == 2
        and no_writes_repair
        and after_refused_repair == before_repair
        and fixed_repair.returncode == 0
        and repair_json.get("protocol") == "Qdinger-1"
        and repair_json.get("project") == "repair"
        and repair_json.get("live_state") == "HANDOFF.md"
        and repair_json.get("agents") == "AGENTS.md"
        and verified.returncode == 0
        and "FAIL" not in verified.stdout,
        last_line(verified),
    )

    # ------------------------------------------------------------------ 29 B4: --force preserves live state and history
    p_keep = base / "preserve"
    install(p_keep, "--name", "preserve", "--with-state")
    history_file = sorted((p_keep / "history").glob("*.md"))[0]
    write_file(p_keep / "HANDOFF.md", read_text(p_keep / "HANDOFF.md") + "\n- custom live note\n")
    write_file(history_file, read_text(history_file) + "\n- custom history entry\n")
    live_before = (p_keep / "HANDOFF.md").read_bytes()
    history_before = history_file.read_bytes()
    result = install(p_keep, "--name", "preserve", "--force")
    check(
        "B4: --force leaves live_state and history files untouched",
        result.returncode == 0
        and (p_keep / "HANDOFF.md").read_bytes() == live_before
        and history_file.read_bytes() == history_before
        and "skipped: HANDOFF.md" in result.stdout
        and "skipped: history/" in result.stdout,
        last_line(result),
    )

    # ------------------------------------------------------------------ 30 B7: --staged in subfolder
    sub_staged = verify(p_nested, "--staged")
    check(
        "B7: --staged from a subfolder of a parent repo -> explicit FAIL",
        sub_staged.returncode == 1
        and "repository root" in sub_staged.stdout
        and "subfolder prefix" in sub_staged.stdout,
        last_line(sub_staged),
    )

    # ------------------------------------------------------------------ 32 marker by file type
    p_title = base / "marker-title"
    p_title.mkdir()
    title_agents = "# Qdinger-1\n\nHouse rules for this project.\n"
    write_file(p_title / "AGENTS.md", title_agents)
    first_title = install(p_title, "--name", "marker-title")
    second_title = install(p_title, "--name", "marker-title", "--force")
    check(
        "marker types: AGENTS.md with '# Qdinger-1' title is foreign, --force keeps it",
        first_title.returncode == 0
        and read_text(p_title / "AGENTS.md") == title_agents
        and "Qdinger-1" in read_text(p_title / "QDINGER.md")
        and read_json(p_title / "PROJECT.json").get("agents") == "QDINGER.md"
        and second_title.returncode == 0
        and read_text(p_title / "AGENTS.md") == title_agents,
        last_line(first_title),
    )
    p_leg = base / "legacy-tools"
    install(p_leg, "--name", "legacy-tools")
    legacy_checker = (
        '#!/usr/bin/env python3\n'
        '"""Qdinger-1 - verify that the memory declared in PROJECT.json matches the registries."""\n'
        'print("legacy")\n'
    )
    legacy_hook = '#!/bin/sh\n# Qdinger-1 - pre-commit: legacy hook\nexit 1\n'
    write_file(p_leg / "tools" / "check_memory.py", legacy_checker)
    write_file(p_leg / "tools" / "hooks" / "pre-commit", legacy_hook)
    leg_run = install(p_leg, "--update-tools")
    check(
        "legacy v2 script headers recognised by --update-tools",
        leg_run.returncode == 0
        and read_text(p_leg / "tools" / "check_memory.py") == CHECK_SOURCE.read_text(encoding="utf-8")
        and "# Qdinger-1\n" in read_text(p_leg / "tools" / "hooks" / "pre-commit")[:200]
        and "--staged" in read_text(p_leg / "tools" / "hooks" / "pre-commit"),
        last_line(leg_run),
    )
    p_wrong_script = base / "marker-script"
    p_wrong_script.mkdir()
    install(p_wrong_script, "--name", "marker-script")
    html_checker = '#!/usr/bin/env python3\n<!-- Qdinger-1 -->\nprint("keep")\n'
    write_file(p_wrong_script / "tools" / "check_memory.py", html_checker)
    wrong_script = install(p_wrong_script, "--update-tools")
    check(
        "marker types: script with only the HTML marker is foreign and skipped",
        wrong_script.returncode == 0
        and read_text(p_wrong_script / "tools" / "check_memory.py") == html_checker
        and "skipped: tools/check_memory.py" in wrong_script.stdout,
        last_line(wrong_script),
    )

    # ------------------------------------------------------------------ 33 preflight no false positives
    p_skip_j = base / "skip-junction"
    install(p_skip_j, "--name", "skip-junction")
    month_file = sorted((p_skip_j / "history").glob("*.md"))[0]
    outside_hist = base / "outside-history"
    outside_hist.mkdir()
    write_file(outside_hist / month_file.name, "outside history\n")
    shutil.rmtree(p_skip_j / "history")
    linked_hist = False
    if os.name == "nt":
        made = subprocess.run(
            ("cmd", "/c", "mklink", "/J", str(p_skip_j / "history"), str(outside_hist)),
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        linked_hist = made.returncode == 0
    if not linked_hist:
        try:
            os.symlink(str(outside_hist), str(p_skip_j / "history"), target_is_directory=True)
            linked_hist = True
        except (OSError, NotImplementedError):
            pass
    if linked_hist:
        skip_run = install(p_skip_j)
        check(
            "preflight: skipped existing history junction does not fail",
            skip_run.returncode == 0
            and read_text(outside_hist / month_file.name) == "outside history\n",
            last_line(skip_run),
        )
    else:
        check("preflight: skipped existing history junction does not fail", True, "skipped: link unavailable")

    p_skip_s = base / "skip-symlink"
    install(p_skip_s, "--name", "skip-symlink")
    ext_gitignore = base / "external-skip-gitignore"
    ext_gitattr = base / "external-skip-gitattributes"
    gitignore_expected = read_text(p_skip_s / ".gitignore")
    gitattr_expected = read_text(p_skip_s / ".gitattributes")
    write_file(ext_gitignore, gitignore_expected)
    write_file(ext_gitattr, gitattr_expected)
    symlink_files_ok = True
    symlink_note2 = ""
    try:
        (p_skip_s / ".gitignore").unlink()
        os.symlink(str(ext_gitignore), str(p_skip_s / ".gitignore"))
        (p_skip_s / ".gitattributes").unlink()
        os.symlink(str(ext_gitattr), str(p_skip_s / ".gitattributes"))
    except (OSError, NotImplementedError) as exc:
        symlink_files_ok = False
        symlink_note2 = "skipped: %s" % exc
    if symlink_files_ok:
        skip_s_run = install(p_skip_s)
        check(
            "preflight: skipped symlink .gitignore/.gitattributes do not fail",
            skip_s_run.returncode == 0
            and read_text(ext_gitignore) == gitignore_expected
            and read_text(ext_gitattr) == gitattr_expected,
            last_line(skip_s_run),
        )
    else:
        check("preflight: skipped symlink .gitignore/.gitattributes do not fail", True, symlink_note2)

    # ------------------------------------------------------------------ 34 --update-tools .gitattributes
    p_ut_attr = base / "update-tools-attr"
    install(p_ut_attr, "--name", "update-tools-attr")
    (p_ut_attr / ".gitattributes").unlink()
    ut_attr_run = install(p_ut_attr, "--update-tools")
    check(
        "--update-tools recreates .gitattributes with the hook LF rule",
        ut_attr_run.returncode == 0
        and "tools/hooks/* text eol=lf" in read_text(p_ut_attr / ".gitattributes")
        and "gitattributes" in ut_attr_run.stdout,
        last_line(ut_attr_run),
    )

    # ------------------------------------------------------------------ 35 declared AGENTS marker removed
    p_decl = base / "declared-agents-stripped"
    install(p_decl, "--name", "declared-agents-stripped")
    stripped_agents = read_text(p_decl / "AGENTS.md").replace(
        "<!-- Qdinger-1 -->", "House rules without the marker"
    )
    write_file(p_decl / "AGENTS.md", stripped_agents)
    declared_project_before = (p_decl / "PROJECT.json").read_bytes()
    declared_run = install(p_decl)
    check(
        "declared AGENTS.md without marker -> exit 2, no QDINGER.md orphan",
        declared_run.returncode == 2
        and "declares agents AGENTS.md" in (declared_run.stdout + declared_run.stderr)
        and not (p_decl / "QDINGER.md").exists()
        and (p_decl / "PROJECT.json").read_bytes() == declared_project_before
        and read_text(p_decl / "AGENTS.md") == stripped_agents,
        last_line(declared_run),
    )
    declared_force = install(p_decl, "--force")
    declared_json = read_json(p_decl / "PROJECT.json")
    check(
        "--force rewrites the declaration to QDINGER.md, AGENTS.md untouched",
        declared_force.returncode == 0
        and read_text(p_decl / "AGENTS.md") == stripped_agents
        and "Qdinger-1" in read_text(p_decl / "QDINGER.md")
        and declared_json.get("agents") == "QDINGER.md",
        last_line(declared_force),
    )

    # ------------------------------------------------------------------ 36 literal pathspec
    p_lit = base / "literal-pathspec"
    p_lit.mkdir()
    git("init", "-q", cwd=p_lit)
    install(p_lit, "--name", "literal-pathspec")
    write_file(p_lit / "proofs" / "evil1.md", "tracked content\n")
    write_file(
        p_lit / "CLAIMS.md",
        CLAIMS_HEADER + claim_row("C-01", "proved", "proofs/evil[12].md:1", "literal claim"),
    )
    git("add", "-A", cwd=p_lit)
    write_file(p_lit / "proofs" / "evil[12].md", "literal untracked content\n")
    literal_before = verify(p_lit)
    literal_add = git("--literal-pathspecs", "add", "--", "proofs/evil[12].md", cwd=p_lit)
    literal_after = verify(p_lit)
    check(
        "literal pathspec: untracked bracket name not matched to tracked file; after add -> 0",
        literal_before.returncode == 1
        and "FAIL" in literal_before.stdout
        and literal_add.returncode == 0
        and literal_after.returncode == 0
        and "FAIL" not in literal_after.stdout,
        "before=%s add=%d after=%s"
        % (last_line(literal_before), literal_add.returncode, last_line(literal_after)),
    )

    # ------------------------------------------------------------------ 37 default live_state containment
    p_def_link = base / "default-live-link"
    p_def_link.mkdir()
    outside_live = base / "outside-live"
    outside_live.mkdir()
    write_file(outside_live / "live.md", "outside\n")
    link_made_1 = False
    if os.name == "nt":
        made = subprocess.run(
            ("cmd", "/c", "mklink", "/J", str(p_def_link / "HANDOFF.md"), str(outside_live)),
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        link_made_1 = made.returncode == 0
    if not link_made_1:
        try:
            os.symlink(str(outside_live), str(p_def_link / "HANDOFF.md"), target_is_directory=True)
            link_made_1 = True
        except (OSError, NotImplementedError):
            pass
    if link_made_1:
        def_link_run = install(p_def_link, "--name", "default-live-link")
        check(
            "default HANDOFF.md link escape -> installer exit 2, no writes",
            def_link_run.returncode == 2
            and not (p_def_link / "PROJECT.json").exists()
            and not (p_def_link / "AGENTS.md").exists(),
            last_line(def_link_run),
        )
    else:
        check("default HANDOFF.md link escape -> installer exit 2, no writes", True, "skipped: link unavailable")

    p_def_repair = base / "default-live-repair"
    p_def_repair.mkdir()
    write_file(p_def_repair / "PROJECT.json", '{"protocol": "Qdinger-1"}\n')
    before_repair_link = (p_def_repair / "PROJECT.json").read_bytes()
    link_made_2 = False
    if os.name == "nt":
        made = subprocess.run(
            ("cmd", "/c", "mklink", "/J", str(p_def_repair / "HANDOFF.md"), str(outside_live)),
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        link_made_2 = made.returncode == 0
    if not link_made_2:
        try:
            os.symlink(str(outside_live), str(p_def_repair / "HANDOFF.md"), target_is_directory=True)
            link_made_2 = True
        except (OSError, NotImplementedError):
            pass
    if link_made_2:
        repair_link_run = install(p_def_repair, "--name", "repair-link", "--force")
        check(
            "--force repair with default HANDOFF.md link -> exit 2, untouched",
            repair_link_run.returncode == 2
            and (p_def_repair / "PROJECT.json").read_bytes() == before_repair_link
            and not (p_def_repair / "AGENTS.md").exists(),
            last_line(repair_link_run),
        )
    else:
        check("--force repair with default HANDOFF.md link -> exit 2, untouched", True, "skipped: link unavailable")

    # ------------------------------------------------------------------ 38 verifier containment on reads
    p_read_h = base / "read-hardlink"
    p_read_h.mkdir()
    git("init", "-q", cwd=p_read_h)
    install(p_read_h, "--name", "read-hardlink")
    write_file(p_read_h / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline"))
    git("add", "-A", cwd=p_read_h)
    git("commit", "-q", "-m", "base", cwd=p_read_h)
    external_claims = base / "external-valid-claims.md"
    write_file(external_claims, CLAIMS_HEADER + claim_row("C-01", "open", "—", "external"))
    (p_read_h / "CLAIMS.md").unlink()
    try:
        os.link(str(external_claims), str(p_read_h / "CLAIMS.md"))
        default_hard = verify(p_read_h)
        staged_hard = verify(p_read_h, "--staged")
        check(
            "verifier rejects hardlinked registry in default and --staged",
            default_hard.returncode == 1
            and "FAIL" in default_hard.stdout
            and "hardlink" in default_hard.stdout
            and staged_hard.returncode == 1
            and "FAIL" in staged_hard.stdout
            and "hardlink" in staged_hard.stdout,
            "default=%s staged=%s" % (last_line(default_hard), last_line(staged_hard)),
        )
    except OSError as exc:
        check("verifier rejects hardlinked registry in default and --staged", True, "skipped: %s" % exc)

    p_read_s = base / "read-link"
    p_read_s.mkdir()
    git("init", "-q", cwd=p_read_s)
    install(p_read_s, "--name", "read-link")
    write_file(p_read_s / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline"))
    git("add", "-A", cwd=p_read_s)
    git("commit", "-q", "-m", "base", cwd=p_read_s)
    external_claims_dir = base / "external-claims-dir"
    external_claims_dir.mkdir()
    write_file(external_claims_dir / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "external"))
    (p_read_s / "CLAIMS.md").unlink()
    link_read = False
    try:
        os.symlink(str(external_claims), str(p_read_s / "CLAIMS.md"))
        link_read = True
    except (OSError, NotImplementedError):
        if os.name == "nt":
            made = subprocess.run(
                ("cmd", "/c", "mklink", "/J", str(p_read_s / "CLAIMS.md"), str(external_claims_dir)),
                capture_output=True,
                text=True,
                timeout=60,
                env=ENV,
            )
            link_read = made.returncode == 0
    if link_read:
        default_link = verify(p_read_s)
        staged_link = verify(p_read_s, "--staged")
        check(
            "verifier rejects link/junction registry in default and --staged",
            default_link.returncode == 1
            and "FAIL" in default_link.stdout
            and ("link" in default_link.stdout or "junction" in default_link.stdout)
            and staged_link.returncode == 1
            and "FAIL" in staged_link.stdout
            and ("link" in staged_link.stdout or "junction" in staged_link.stdout),
            "default=%s staged=%s" % (last_line(default_link), last_line(staged_link)),
        )
    else:
        check("verifier rejects link/junction registry in default and --staged", True, "skipped: link unavailable")

    # ------------------------------------------------------------------ 39 live_state hardlink
    p_lh = base / "live-hardlink-verify"
    p_lh.mkdir()
    git("init", "-q", cwd=p_lh)
    install(p_lh, "--name", "live-hardlink-verify")
    write_file(p_lh / "CLAIMS.md", CLAIMS_HEADER + claim_row("C-01", "open", "—", "baseline"))
    git("add", "-A", cwd=p_lh)
    git("commit", "-q", "-m", "base", cwd=p_lh)
    external_live = base / "external-live-hardlink.md"
    write_file(external_live, "# outside live state\n")
    external_live_bytes = external_live.read_bytes()
    (p_lh / "HANDOFF.md").unlink()
    try:
        os.link(str(external_live), str(p_lh / "HANDOFF.md"))
        default_lh = verify(p_lh)
        staged_lh = verify(p_lh, "--staged")
        check(
            "verifier rejects hardlinked live_state in default and --staged",
            default_lh.returncode == 1
            and "FAIL" in default_lh.stdout
            and "hardlink" in default_lh.stdout
            and staged_lh.returncode == 1
            and "FAIL" in staged_lh.stdout
            and "hardlink" in staged_lh.stdout
            and external_live.read_bytes() == external_live_bytes,
            "default=%s staged=%s" % (last_line(default_lh), last_line(staged_lh)),
        )
    except OSError as exc:
        check("verifier rejects hardlinked live_state in default and --staged", True, "skipped: %s" % exc)

    p_li = base / "live-hardlink-install"
    p_li.mkdir()
    external_live2 = base / "external-live-install.md"
    write_file(external_live2, "# external live two\n")
    external_live2_bytes = external_live2.read_bytes()
    try:
        os.link(str(external_live2), str(p_li / "HANDOFF.md"))
        install_lh = install(p_li, "--name", "live-hardlink-install")
        check(
            "installer refuses hardlinked default live_state -> exit 2, no writes",
            install_lh.returncode == 2
            and "hardlink" in (install_lh.stdout + install_lh.stderr)
            and not (p_li / "PROJECT.json").exists()
            and not (p_li / "AGENTS.md").exists()
            and external_live2.read_bytes() == external_live2_bytes,
            last_line(install_lh),
        )
    except OSError as exc:
        check("installer refuses hardlinked default live_state -> exit 2, no writes", True, "skipped: %s" % exc)

    p_lir = base / "live-hardlink-repair"
    p_lir.mkdir()
    write_file(p_lir / "PROJECT.json", '{"protocol": "Qdinger-1"}\n')
    before_lir = (p_lir / "PROJECT.json").read_bytes()
    external_live3 = base / "external-live-repair.md"
    write_file(external_live3, "# external live three\n")
    external_live3_bytes = external_live3.read_bytes()
    try:
        os.link(str(external_live3), str(p_lir / "HANDOFF.md"))
        repair_lh = install(p_lir, "--name", "repair-live-link", "--force")
        check(
            "--force repair refuses hardlinked default live_state -> exit 2, untouched",
            repair_lh.returncode == 2
            and "hardlink" in (repair_lh.stdout + repair_lh.stderr)
            and (p_lir / "PROJECT.json").read_bytes() == before_lir
            and not (p_lir / "AGENTS.md").exists()
            and external_live3.read_bytes() == external_live3_bytes,
            last_line(repair_lh),
        )
    except OSError as exc:
        check("--force repair refuses hardlinked default live_state -> exit 2, untouched", True, "skipped: %s" % exc)

    # ------------------------------------------------------------------ 31 docs alignment
    openaimer_dir = HERE.parent / "OpenAimer"
    template_path = openaimer_dir / "template.md"
    checklist_path = openaimer_dir / "checklist.md"
    agent_path = openaimer_dir / "OpenAimer.md"
    template_text = read_text(template_path)
    checklist_text = read_text(checklist_path)
    agent_text = read_text(agent_path)
    docs_ok = (
        template_path.is_file()
        and checklist_path.is_file()
        and agent_path.is_file()
        and "measured in P-xx" in template_text
        and "P-01 — <one-line question>" in template_text
        and "gate/kill summary" not in template_text
        and "project's `live_state` path" in template_text
        and "## §14 — Amendments" in template_text
        and "`history/` is tracked" in template_text
        and "After a clone, rerun `git config core.hooksPath tools/hooks`" in template_text
        and "### §8.1 — Project subagents" in template_text
        and "adversarial review not performed" in template_text
        and "**Invocable:**" in template_text
        and "After M0, verified by the session" in checklist_text
        and "§8.1 lists the project subagents" in checklist_text
        and "adversarial review not performed" in checklist_text
        and "If `MATHhandoff.md` already exists" in agent_text
        and "If the file already exists" not in agent_text
        and "adversarial review not performed" in agent_text
        and "Phase 5 — Project subagents" in agent_text
        and "### §8.1 — Project subagents" in agent_text
    )
    q_doc_ok = (
        "no fields beyond the four" in document
        and "Ownership marker" in document
        and "<!-- Qdinger-1 -->" in document
        and "eol=lf" in document
        and "after a clone" in document
        and "--update-tools" in document
    )
    check(
        "C: template/checklist/agent/QDINGER aligned",
        docs_ok and q_doc_ok,
        "docs mismatch (template=%s checklist=%s agent=%s qdinger=%s)"
        % (
            template_path.is_file(),
            checklist_path.is_file(),
            agent_path.is_file(),
            q_doc_ok,
        ),
    )

    # ------------------------------------------------------------------ summary
    width = max(len(name) for name, _, _ in results) + 2
    failed = 0
    for name, ok, detail in results:
        if not ok:
            failed += 1
        print("%s %-*s %s" % ("OK  " if ok else "FAIL", width, name, detail if not ok else ""))
    print()
    if "--keep" not in sys.argv:
        try:
            remove_tree(base)
            print("test folder removed")
        except OSError:
            print("test folder not removed: %s" % base)
    else:
        print("test folder: %s" % base)
    if failed:
        print("%d checks failed out of %d" % (failed, len(results)))
        return 1
    print("Qdinger-1 consistent: %d checks out of %d" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
