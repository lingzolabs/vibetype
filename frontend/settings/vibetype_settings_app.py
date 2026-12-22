#!/usr/bin/env python3
"""Open the shared Vibetype text-processing settings editor."""
import argparse
from pathlib import Path
import sys

for path in (
    Path(__file__).resolve().parents[1] / "common",
    Path(__file__).resolve().parents[1] / "share" / "vibetype" / "python",
    Path("/usr/share/vibetype/python"),
):
    if path.exists():
        sys.path.insert(0, str(path))
        break

from vibetype_settings import run_settings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", help="Backend socket used only for preview")
    args = parser.parse_args()
    return run_settings(args.socket)


if __name__ == "__main__":
    raise SystemExit(main())
