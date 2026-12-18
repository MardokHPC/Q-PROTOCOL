"""Command line interface for qp."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from . import gitops
from . import hook
from . import layer
from . import names
from .checks import runner
from .data import read_text as read_data_text


def build_parser():
    parser = argparse.ArgumentParser(
        prog="qp",
        description=(
            "Local stealth protocol engine for repositories. The qp layer lives "
            "in ignored local files; nothing enters git."
        ),
        epilog=(
            "Note: git clean -fdx/-fdX removes the ignored local layer; the mirror "
            "under <gitdir>/qprotocol/layer/ keeps a copy. Use `qp restore` to "
            "bring missing layer files back."
        ),
    )
    parser.add_argument(
        "--version", action="version", version="qp %s" % __version__
    )
    sub = parser.add_subparsers(dest="command")

    p_init = sub.add_parser(
        "init", help="create or repair the local protocol layer"
    )
    p_init.add_argument("family", help="family: qdev, qhpc or qmath")
    p_init.add_argument("--name", help="project name (default: repository folder name)")
    p_init.add_argument(
        "--dry-run", action="store_true", help="print the plan; write nothing"
    )

    p_add = sub.add_parser("add", help="add a protocol extension")
    p_add.add_argument("extension", help="extension: qdebug, qmeasure or qbench")
    p_add.add_argument(
        "--dry-run", action="store_true", help="print the plan; write nothing"
    )

    p_check = sub.add_parser(
        "check", help="verify the declared state (working tree or staged index)"
    )
    p_check.add_argument(
        "--staged",
        action="store_true",
        help="read project facts from the git index and declarations from the working tree",
    )

    sub.add_parser(
        "verify", help="check installation integrity (layer, ignore, hook, state)"
    )
    sub.add_parser("status", help="read-only summary of the local layer")

    p_uninstall = sub.add_parser(
        "uninstall", help="remove this worktree's local layer"
    )
    p_uninstall.add_argument(
        "--force", action="store_true", help="remove without a TTY confirmation"
    )

    sub.add_parser("restore", help="restore missing layer files from the mirror")

    p_hook = sub.add_parser("hook", help="internal hook entry points")
    p_hook.add_argument("hook_name", help="hook name (pre-commit)")

    p_prompt = sub.add_parser(
        "prompt", help="print the contract prompt for a family"
    )
    p_prompt.add_argument("family", help="family: qdev, qhpc or qmath")

    sub.add_parser("help", help="show this help message")
    return parser


def _require_repo(parser, command):
    repo = gitops.find_repo()
    if repo is None:
        print(
            "qp %s: not inside a git work tree" % command, file=sys.stderr
        )
        return None
    return repo


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command
    if command is None:
        parser.print_help(sys.stderr)
        return 2
    if command == "help":
        parser.print_help(sys.stdout)
        return 0

    if command == "prompt":
        family = str(args.family).lower()
        if family not in names.FAMILY_PROTOCOLS:
            print("qp prompt: unknown family %r" % args.family, file=sys.stderr)
            return 2
        text = read_data_text("%s/prompt.txt" % family)
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0

    if command == "add":
        extension = str(args.extension).lower()
        if extension not in names.EXTENSIONS:
            print("qp add: unknown extension %r" % args.extension, file=sys.stderr)
            return 2
        repo = _require_repo(parser, "add")
        if repo is None:
            return 2
        try:
            return layer.add_extension(
                repo, extension, dry_run=bool(args.dry_run)
            )
        except layer.LayerError as exc:
            print("qp add: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "init":
        family = str(args.family).lower()
        if family not in names.FAMILY_PROTOCOLS:
            print("qp init: unknown family %r" % args.family, file=sys.stderr)
            return 2
        repo = _require_repo(parser, "init")
        if repo is None:
            return 2
        name = args.name if args.name is not None else repo.toplevel.name
        try:
            return layer.init_family(
                repo, family, name, dry_run=bool(args.dry_run)
            )
        except layer.LayerError as exc:
            print("qp init: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "check":
        repo = _require_repo(parser, "check")
        if repo is None:
            return 2
        return runner.run_checks(repo, staged=bool(args.staged))

    if command == "verify":
        repo = _require_repo(parser, "verify")
        if repo is None:
            return 2
        try:
            return layer.verify(repo)
        except layer.LayerError as exc:
            print("qp verify: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "status":
        repo = _require_repo(parser, "status")
        if repo is None:
            return 2
        try:
            return layer.status(repo)
        except layer.LayerError as exc:
            print("qp status: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "uninstall":
        repo = _require_repo(parser, "uninstall")
        if repo is None:
            return 2
        try:
            return layer.uninstall(repo, force=bool(args.force))
        except layer.LayerError as exc:
            print("qp uninstall: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "restore":
        repo = _require_repo(parser, "restore")
        if repo is None:
            return 2
        try:
            return layer.restore(repo)
        except layer.LayerError as exc:
            print("qp restore: %s" % exc, file=sys.stderr)
            return exc.code

    if command == "hook":
        hook_name = str(args.hook_name)
        if hook_name != "pre-commit":
            print("qp hook: unknown hook %r" % args.hook_name, file=sys.stderr)
            return 2
        return hook.run_hook_pre_commit()

    print("qp: unknown command %r" % command, file=sys.stderr)
    return 2
