"""Embedded protocol templates and prompts."""

from __future__ import annotations

import pkgutil
from pathlib import Path


def read_text(relative):
    raw = None
    try:
        raw = pkgutil.get_data("qp.data", relative)
    except (OSError, ImportError):
        raw = None
    if raw is None:
        raw = (Path(__file__).resolve().parent / relative).read_bytes()
    return raw.decode("utf-8")
