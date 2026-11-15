"""Command-line entry point for the M01 local validator."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .delivery import read_contract, unique_object, validate
from .html_report import render_html


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate_command = commands.add_parser("validate", help="Check a delivery against a contract")
    validate_command.add_argument("contract", type=Path)
    validate_command.add_argument("delivery_root", type=Path)
    render_command = commands.add_parser("render-html", help="Render an existing JSON report as HTML")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("output", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "render-html":
            if args.report.resolve() == args.output.resolve():
                raise ValueError("Report input and HTML output must be distinct files")
            report_data = json.loads(args.report.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
            args.output.write_text(render_html(report_data), encoding="utf-8")
            return 0
        report = validate(read_contract(args.contract), args.delivery_root)
    except (OSError, ValueError) as exc:
        print(f"upd: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(asdict(report), indent=2))
    return {"pass": 0, "fail": 1, "review": 3}[report.status]


if __name__ == "__main__":
    sys.exit(main())
