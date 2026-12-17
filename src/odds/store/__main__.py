"""``python -m src.odds.store init`` applies the odds schema."""

from __future__ import annotations

import argparse

from src.odds.store import init_schema


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.odds.store")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Apply odds schema.sql. Safe to re-run.")
    args = parser.parse_args(argv)
    if args.command == "init":
        init_schema()
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
