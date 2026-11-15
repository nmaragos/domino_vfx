"""Command-line entry point for the M01 local validator."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .delivery import ContractError, read_contract, validate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate_command = commands.add_parser("validate", help="Check a delivery against a contract")
    validate_command.add_argument("contract", type=Path)
    validate_command.add_argument("delivery_root", type=Path)
    args = parser.parse_args()

    try:
        report = validate(read_contract(args.contract), args.delivery_root)
    except (ContractError, OSError, ValueError) as exc:
        print(f"upd: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(asdict(report), indent=2))
    return {"pass": 0, "fail": 1, "review": 3}[report.status]


if __name__ == "__main__":
    sys.exit(main())
