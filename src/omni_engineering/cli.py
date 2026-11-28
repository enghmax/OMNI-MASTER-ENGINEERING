"""Command-line interface for OMNI MASTER ENGINEERING."""
from __future__ import annotations

import argparse
import platform
import sys

from . import __version__
from .config import load_and_validate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni",
        description="Local-first engineering checks for OMNI projects.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Report runtime readiness.")
    validate = sub.add_parser("validate", help="Validate a project JSON configuration.")
    validate.add_argument("config", help="Path to the project JSON configuration.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "doctor":
        print("OMNI environment check")
        print(f"Python: {platform.python_version()}")
        print(f"Platform: {platform.platform()}")
        print("Core mode: local; external API calls: none")
        print("Result: basic runtime information collected.")
        return 0

    errors = load_and_validate(args.config)
    if errors:
        print("Configuration validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Configuration valid: {args.config}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
