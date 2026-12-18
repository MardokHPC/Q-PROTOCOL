#!/usr/bin/env python3
"""Build bin/qp.pyz (or the given target) using install_qp.build_zipapp."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import install_qp  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the qp zipapp.")
    parser.add_argument(
        "target",
        nargs="?",
        default=str(HERE / "qp.pyz"),
        help="output .pyz path (default: bin/qp.pyz)",
    )
    args = parser.parse_args(argv)
    try:
        changed = install_qp.build_zipapp(Path(args.target))
    except install_qp.InstallError as exc:
        print("build_zipapp: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("build_zipapp: %s" % exc, file=sys.stderr)
        return 2
    print("%s %s" % ("built" if changed else "up to date:", args.target))
    return 0


if __name__ == "__main__":
    sys.exit(main())
