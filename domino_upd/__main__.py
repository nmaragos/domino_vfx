"""Command-line entry point for Domino UPD."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .asset_handoff import validate_asset_handoff
from .bag_handoff import validate_bag_handoff
from .delivery import read_contract, unique_object, validate
from .html_report import render_html


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate_command = commands.add_parser("validate", help="Check a delivery against a contract")
    validate_command.add_argument("contract", type=Path)
    validate_command.add_argument("delivery_root", type=Path)
    bag_command = commands.add_parser("validate-bag", help="Check a BagIt package and its delivery")
    bag_command.add_argument("contract", type=Path)
    bag_command.add_argument("bag_root", type=Path)
    asset_command = commands.add_parser("validate-asset", help="Resolve a synthetic OpenAssetIO delivery")
    asset_command.add_argument("contract", type=Path)
    asset_command.add_argument("catalog", type=Path)
    asset_command.add_argument("entity_reference")
    render_command = commands.add_parser("render-html", help="Render an existing JSON report as HTML")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("output", type=Path)
    serve_command = commands.add_parser("serve", help="Open a local workspace in the browser")
    serve_command.add_argument("--workspace", type=Path, default=Path.cwd())
    serve_command.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    try:
        if args.command == "serve":
            from .local_app import serve

            if not 0 <= args.port <= 65535:
                raise ValueError("Port must be between 0 and 65535")
            serve(args.workspace, args.port)
            return 0
        if args.command == "render-html":
            if args.report.resolve() == args.output.resolve():
                raise ValueError("Report input and HTML output must be distinct files")
            report_data = json.loads(args.report.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
            args.output.write_text(render_html(report_data), encoding="utf-8")
            return 0
        contract = read_contract(args.contract)
        if args.command == "validate-bag":
            report = validate_bag_handoff(contract, args.bag_root)
        elif args.command == "validate-asset":
            report = validate_asset_handoff(contract, args.catalog, args.entity_reference)
        else:
            report = validate(contract, args.delivery_root)
    except (OSError, ValueError) as exc:
        print(f"upd: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(asdict(report), indent=2))
    return {"pass": 0, "fail": 1, "review": 3}[report.status]


if __name__ == "__main__":
    sys.exit(main())
