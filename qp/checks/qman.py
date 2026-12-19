"""QMan-1 (QHPC) state check for the local layer."""

from __future__ import annotations

from .. import names
from .core import check_declared_state


def check(repo, staged=False, out=None, refresh=True):
    return check_declared_state(
        repo,
        "qhpc",
        names.PROTOCOL_QHPC,
        staged=staged,
        out=out,
        refresh=refresh,
    )
