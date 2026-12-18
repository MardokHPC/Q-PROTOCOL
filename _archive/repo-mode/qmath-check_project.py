#!/usr/bin/env python3
"""Check the result of the two protocols on a project: seven mechanical checks.

It does not look at whether the document is good. It looks at whether the repo is what the contract
promises: git identity, local documents outside git, no personal data, language, consistent state,
active hook, clean tree.

Usage:
    python check_project.py <folder> [--author-email EMAIL] [--json]

Exit 0 if everything passes, 1 if something fails.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# Documents that stay on the machine and must never be tracked.
LOCAL = ["MATHhandoff.md", "HANDOFF.md", "*_REVIEW.md", "PLAN_*.md"]

# Things that must not appear in a tracked file. Built from fragments so this
# source does not match the patterns it searches for.
PERSONAL = [
    "@" + "gmail" + r"\.com",
    "@" + "hotmail" + r"\.",
    "@" + "outlook" + r"\.",
    "C:" + r"[\\/]" + "Users" + r"[\\/]",
    "/" + "home" + "/",
    "/" + "Users" + "/",
]

EXTENSIONS = {
    ".md", ".txt", ".rst", ".adoc", ".tex", ".py", ".cpp", ".hpp", ".h", ".c", ".cc", ".cu",
    ".cuh", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".kts",
    ".cs", ".rb", ".php", ".swift", ".scala", ".lua", ".pl", ".r", ".sql", ".html", ".css",
    ".scss", ".vue", ".svelte", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".cmake", ".sh",
    ".bash", ".ps1", ".bat", ".json", ".ipynb",
}
NAMES_WITHOUT_EXTENSION = {
    "CMakeLists.txt", "Makefile", "Dockerfile", "Justfile", "Procfile", "Gemfile", "Rakefile",
    "LICENSE", "VERSION", "CHANGELOG.md",
}

# Rough guard: it catches *documents* written in Italian, not a single line.
# The words are chosen to be almost absent from technical English.
ITALIAN = {
    "il", "lo", "la", "delle", "degli", "della", "dei", "del", "che", "non", "per", "con",
    "una", "uno", "sono", "questo", "questa", "questi", "queste", "anche", "più", "può",
    "senza", "dove", "quando", "essere", "fare", "hanno", "nel", "nella", "alla", "alle",
    "dal", "dalla", "sua", "suo", "già", "solo", "sempre", "mai", "ogni", "tra", "fra",
    "molto", "progetto", "documento", "documenti", "codice", "dati", "misura", "misure",
    "versione", "funzione", "valore", "esempio", "nota", "vedi", "deve", "puoi", "però",
    "perché", "mentre", "invece", "prima", "dopo", "adesso", "ancora", "tutti", "tutte",
    "righe", "riga", "contratto", "lavoro", "nostro", "vostro", "quindi", "cioè",
}
ENGLISH = {
    "the", "of", "and", "to", "in", "is", "that", "for", "with", "on", "are", "this", "it",
    "as", "be", "or", "not", "from", "by", "at", "was", "will", "can", "which", "when",
    "where", "should", "must", "has", "have", "you", "we", "they", "its", "their", "do",
}

# Threshold: below six Italian words a file is not "written in Italian", it is an English
# file with one Italian line. Above it, the document language is another one.
ITALIAN_THRESHOLD = 6

# The local contract never ships: its language is its own.
LANGUAGE_EXEMPT = {"MATHhandoff.md"}

checks = []


def record(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def git(folder, *arguments):
    try:
        completed = subprocess.run(
            ("git",) + arguments, cwd=str(folder), capture_output=True, text=True, timeout=120
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout).strip()
        return None, message.splitlines()[0] if message else "exit %d" % completed.returncode
    return completed.stdout.strip(), None


def tracked_files(folder):
    text, error = git(folder, "ls-files")
    if text is None:
        return None, error
    return [line for line in text.splitlines() if line.strip()], None


def configured_email(folder):
    email, _error = git(folder, "config", "--local", "--get", "user.email")
    return email if email else None


def check_author(folder, email):
    if not email:
        record("git author", False, "pass --author-email or set a local user.email")
        return
    text, error = git(folder, "log", "--format=%ae")
    if text is None:
        record("git author", False, "cannot read the history: %s" % error)
        return
    if not text.strip():
        record("git author", False, "no commits: the history does not exist yet")
        return
    seen_emails = sorted(set(text.split()))
    wrong = [e for e in seen_emails if e != email]
    record(
        "git author",
        not wrong,
        "all %s" % email if not wrong else "found: %s" % ", ".join(wrong),
    )


def read_project(folder):
    path = folder / "PROJECT.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def check_local(folder, files):
    import fnmatch

    live = read_project(folder).get("live_state")
    live_state = live.replace("\\", "/") if isinstance(live, str) else None
    tracked_local = []
    for f in files:
        normalized = f.replace("\\", "/")
        name = normalized.rsplit("/", 1)[-1]
        # Local documents live at the repository root; skeleton templates keep their names.
        is_local_name = "/" not in normalized and any(
            fnmatch.fnmatch(name, pattern) for pattern in LOCAL
        )
        if is_local_name or (live_state and normalized == live_state):
            tracked_local.append(f)
    record(
        "local documents outside git",
        not tracked_local,
        "ok" if not tracked_local else "tracked: %s" % ", ".join(tracked_local[:6]),
    )


def check_personal(folder):
    arguments = ["grep", "-n", "-I", "-i"]
    for pattern in PERSONAL:
        arguments += ["-e", pattern]
    arguments += ["--", "."]
    try:
        completed = subprocess.run(
            ("git",) + tuple(arguments),
            cwd=str(folder),
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        record("personal data", False, "git grep failed: %s" % exc)
        return
    if completed.returncode == 1:
        record("personal data", True, "no occurrence")
        return
    if completed.returncode != 0:
        lines = (completed.stderr or completed.stdout).strip().splitlines()
        record(
            "personal data",
            False,
            "git grep error: %s" % (lines[0] if lines else "exit %d" % completed.returncode),
        )
        return
    lines = completed.stdout.strip().splitlines()[:6]
    record("personal data", False, "found: %s" % " | ".join(lines))


def check_language(folder, files):
    italian = []
    for relative in files:
        path = folder / relative
        if Path(relative).name in LANGUAGE_EXEMPT:
            continue
        if (
            Path(relative).suffix not in EXTENSIONS
            and Path(relative).name not in NAMES_WITHOUT_EXTENSION
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        words = re.findall(r"[a-zàèéìòù]+", text)
        it = sum(1 for w in words if w in ITALIAN)
        en = sum(1 for w in words if w in ENGLISH)
        if it >= ITALIAN_THRESHOLD and it > en:
            italian.append("%s (%d it / %d en)" % (relative, it, en))
    record(
        "tracked file language",
        not italian,
        "all in English" if not italian else "in Italian: %s" % ", ".join(italian[:5]),
    )


def check_state(folder):
    script = folder / "tools" / "check_memory.py"
    if not script.is_file():
        record("state check", False, "missing tools/check_memory.py (M0 not done)")
        return
    try:
        completed = subprocess.run(
            (sys.executable, str(script)),
            cwd=str(folder),
            capture_output=True,
            text=True,
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        record("state check", False, str(exc))
        return
    blocking_warnings = ("WARN version", "WARN live state", "WARN operating contract")
    warning = next(
        (
            r
            for r in completed.stdout.splitlines()
            if r.startswith("WARN") and any(key in r for key in blocking_warnings)
        ),
        "",
    )
    lines = (completed.stdout or completed.stderr).strip().splitlines()
    last_line = lines[-1] if lines else ""
    record(
        "state check",
        completed.returncode == 0 and not warning,
        "exit 0"
        if (completed.returncode == 0 and not warning)
        else (warning.strip() or last_line),
    )


def check_hook(folder):
    value, _error = git(folder, "config", "--get", "core.hooksPath")
    record("hook active", value == "tools/hooks", "core.hooksPath=%s" % (value or "not set"))


def check_clean(folder):
    text, error = git(folder, "status", "--porcelain")
    if text is None:
        record("clean tree", False, error)
        return
    lines = [r for r in text.splitlines() if r.strip()]
    record(
        "clean tree",
        not lines,
        "ok" if not lines else "%d uncommitted files" % len(lines),
    )


def main():
    parser = argparse.ArgumentParser(description="Check the result of the Qdinger + OpenAimer protocols.")
    parser.add_argument("folder")
    parser.add_argument("--author-email", default=None)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()

    folder = Path(options.folder).resolve()
    if not (folder / ".git").exists():
        print("not a git repository: %s" % folder)
        return 1

    files, error = tracked_files(folder)
    if files is None:
        print("cannot list tracked files: %s" % error)
        return 1

    email = options.author_email or configured_email(folder)
    check_author(folder, email)
    check_local(folder, files)
    check_personal(folder)
    check_language(folder, files)
    check_state(folder)
    check_hook(folder)
    check_clean(folder)

    failed = [c for c in checks if not c["ok"]]
    if options.json:
        print(json.dumps({"ok": not failed, "checks": checks}, ensure_ascii=False, indent=2))
    else:
        width = max(len(c["name"]) for c in checks) + 2
        for c in checks:
            print(
                "%s %-*s %s"
                % (
                    "OK  " if c["ok"] else "FAIL",
                    width,
                    c["name"],
                    c["detail"] if not c["ok"] else "",
                )
            )
        print()
        if not failed:
            print("protocol consistent: %d checks out of %d" % (len(checks) - len(failed), len(checks)))
        else:
            print("%d checks failed out of %d" % (len(failed), len(checks)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
