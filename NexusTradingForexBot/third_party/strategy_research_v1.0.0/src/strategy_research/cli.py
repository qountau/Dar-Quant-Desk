#!/usr/bin/env python3
"""Command-line interface for the Dar Quant Strategy Research ingestion package."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running from package root
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from strategy_research.ingestion import IngestionPipeline
from strategy_research.schema_validator import SchemaValidator
from strategy_research.queue_manager import QueueManager


def cmd_ingest(args):
    base = Path(args.base_dir).resolve()
    pipe = IngestionPipeline(base_dir=base)
    if args.file:
        result = pipe.process_file(Path(args.file))
        print(json.dumps(result, indent=2))
        return 0 if result.get("success") else 1
    else:
        summary = pipe.run_batch()
        print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))
        print(f"\nFull report: {summary.get('report_path')}")
        return 0 if summary["success_count"] == summary["processed_count"] else 1


def cmd_validate(args):
    schema_path = Path(args.schema) if args.schema else None
    validator = SchemaValidator(schema_path)
    is_valid, errors, _ = validator.validate_file(args.file)
    if is_valid:
        print("VALID")
        return 0
    print("INVALID")
    for e in errors:
        print(f"  - {e}")
    return 1


def cmd_list_incoming(args):
    qm = QueueManager(incoming_dir=Path(args.base_dir) / "data" / "incoming")
    files = qm.list_incoming()
    for f in files:
        print(f)
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Dar Quant Desk — Strategy Research Ingestion CLI"
    )
    parser.add_argument(
        "--base-dir",
        default=".",
        help="Package root directory (default: current directory)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Ingest incoming strategy packages")
    p_ingest.add_argument("--file", help="Single file to ingest (optional)")
    p_ingest.set_defaults(func=cmd_ingest)

    p_val = sub.add_parser("validate", help="Validate a strategy package against schema")
    p_val.add_argument("file", help="JSON file to validate")
    p_val.add_argument("--schema", help="Path to schema (optional)")
    p_val.set_defaults(func=cmd_validate)

    p_list = sub.add_parser("list-incoming", help="List files in incoming queue")
    p_list.set_defaults(func=cmd_list_incoming)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
