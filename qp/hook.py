"""`qp hook pre-commit`: worktree resolution, no-layer notice, staged check."""

from __future__ import annotations

import sys

from . import gitops
from . import layer
from .checks import runner


def run_hook_pre_commit(out=None, err=None):
    out = out if out is not None else sys.stdout
    err = err if err is not None else sys.stderr
    repo = gitops.find_repo()
    if repo is None:
        print(
            "qp hook pre-commit: not inside a git repository; commit blocked.",
            file=err,
        )
        return 1
    if not layer.names_path(repo).is_file():
        print(
            "qp hook pre-commit: no qp layer in this worktree (%s); skipping."
            % repo.toplevel,
            file=err,
        )
        return 0
    try:
        layer.load_mapping(repo)
    except layer.LayerError as exc:
        print("qp hook pre-commit: %s" % exc, file=err)
        print("pre-commit: qp layer configuration is broken; commit blocked.", file=err)
        return 1
    code = runner.run_checks(repo, staged=True, out=out)
    if code == 0:
        return 0
    if code == 1:
        print(
            "pre-commit: qp check --staged failed; commit blocked "
            "(bypass knowingly with: git commit --no-verify).",
            file=err,
        )
        return 1
    print(
        "pre-commit: qp check --staged configuration error (exit %d); commit blocked."
        % code,
        file=err,
    )
    return 1
