"""Command line entry point for the receipt parser."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.receipts import ReceiptError, load_receipts, render_json, render_table, select_receipts

EXIT_OK = 0
EXIT_INPUT = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Summarise transaction receipts from a JSON export.",
    )
    parser.add_argument("path", type=Path, help="JSON file holding one receipt or a list of receipts")
    parser.add_argument("--failed-only", action="store_true", help="keep only receipts whose status is 0")
    parser.add_argument("--json", dest="as_json", action="store_true", help="emit machine readable output")
    parser.add_argument(
        "--sort",
        choices=("input", "gas", "logs"),
        default="input",
        help="ordering of printed rows",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.path)
    except (OSError, ReceiptError) as exc:
        print(f"receipt: {exc}", file=sys.stderr)
        return EXIT_INPUT
    selected = select_receipts(receipts, failed_only=args.failed_only, order=args.sort)
    print(render_json(selected) if args.as_json else render_table(selected))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
