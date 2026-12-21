"""Read-only native MT5 evidence verifier.

The former optional demo Level 3 order-send harness has been removed: this
project's current verification contract permits no broker mutation. This tool
attaches only to one already-running terminal, never calls login(), never
launches/kills a terminal process, and never exposes any trade API operation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def verify_read_only(
    terminal_path: str | None = None, history_years: float = 0.0, output: str | None = None
) -> dict[str, Any]:
    if os.name != "nt":
        raise RuntimeError("native MT5 verification requires Windows")
    from tools.mt5_local_bridge.verify import verify

    result = verify(terminal_path, history_years, output)
    result["broker_mutations_permitted"] = False
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Already-running MT5 terminal read-only verification"
    )
    parser.add_argument(
        "--terminal-path",
        default=None,
        help="Path to an already-running terminal64.exe; never launched",
    )
    parser.add_argument("--history-years", type=float, default=0.0)
    parser.add_argument("--output", default=None, help="Sanitized JSON evidence path")
    args = parser.parse_args(argv)
    if args.history_years < 0:
        parser.error("--history-years must be nonnegative")
    try:
        result = verify_read_only(args.terminal_path, args.history_years, args.output)
    except Exception as exc:
        print(
            json.dumps(
                {
                    "result": "BLOCKED_OR_FAILED",
                    "error_type": type(exc).__name__,
                    "detail": str(exc),
                    "trading_enabled": False,
                    "broker_mutations_permitted": False,
                },
                indent=2,
            )
        )
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
