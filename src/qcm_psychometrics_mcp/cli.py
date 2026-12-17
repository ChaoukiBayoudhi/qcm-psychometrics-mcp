"""Zero-dependency CLI entrypoint for qcm-psychometrics-mcp."""

from __future__ import annotations

import argparse
import json
import sys

from .engine import audit_bank, diagnose_response, export_bank, load_qcm_bank


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="qcm-psychometrics-cli",
        description="Audit QCM banks for misconception mapping, blind-solver flaws, and balance; export to AMC/Moodle/QTI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_au = sub.add_parser("audit", help="Run psychometric audit on a JSON QCM bank.")
    p_au.add_argument("bank_json")

    p_dg = sub.add_parser("diagnose", help="Diagnose a student's selected option via the misconception bank.")
    p_dg.add_argument("bank_json")
    p_dg.add_argument("item_id")
    p_dg.add_argument("selected_key")

    p_ex = sub.add_parser("export", help="Export bank to json, amc, moodle_xml, or qti.")
    p_ex.add_argument("bank_json")
    p_ex.add_argument("--format", choices=["json", "amc", "moodle_xml", "qti"], default="amc")

    args = parser.parse_args(argv)
    items = load_qcm_bank(args.bank_json)
    if args.command == "audit":
        print(json.dumps(audit_bank(items).to_dict(), indent=2))
    elif args.command == "diagnose":
        print(json.dumps(diagnose_response(items, args.item_id, args.selected_key), indent=2))
    elif args.command == "export":
        print(export_bank(items, args.format))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
