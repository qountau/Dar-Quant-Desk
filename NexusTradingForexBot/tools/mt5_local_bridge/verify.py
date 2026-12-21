"""One-shot, read-only MT5 connection/evidence verification CLI (Windows only)."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .evidence import REQUIRED_PAIRS, ReadOnlyEvidenceCollector, ReadOnlyEvidenceStore
from .protocol import terminal_key, write_json_atomic


def _find_terminal(explicit: str | None) -> str:
    if os.name != "nt":
        raise RuntimeError("automatic MT5 terminal discovery is Windows-only")
    from .bridge import _running_mt5_terminals

    terminals = _running_mt5_terminals()
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"MT5 terminal executable not found: {path}")
        match = next(
            (
                item
                for item in terminals
                if os.path.normcase(str(Path(item["executable_path"]).resolve()))
                == os.path.normcase(str(path))
            ),
            None,
        )
        if match is None:
            raise RuntimeError(
                "specified MT5 terminal is not already running; refusing to launch a terminal"
            )
        return str(match["executable_path"])
    if len(terminals) != 1:
        raise RuntimeError(
            f"expected exactly one already-running MT5 terminal; discovered {len(terminals)}"
        )
    return str(terminals[0]["executable_path"])


def verify(terminal_path: str | None, history_years: float, output: str | None) -> dict[str, Any]:
    if os.name != "nt":
        raise RuntimeError("The official MetaTrader5 Python integration is Windows-only")
    mt5 = importlib.import_module("MetaTrader5")
    executable = _find_terminal(terminal_path)
    if not mt5.initialize(path=executable, timeout=10000):
        error = mt5.last_error()
        raise RuntimeError(
            f"read-only MT5 initialize failed; last_error_code={error[0] if error else None}"
        )
    try:
        local = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Nexus" / "mt5-bridge"
        key = terminal_key(executable)
        store = ReadOnlyEvidenceStore(local / "evidence" / f"{key}.sqlite3")
        collector = ReadOnlyEvidenceCollector(mt5, store)
        snapshot = collector.collect_snapshot(history_lookback_days=30)
        history: dict[str, Any] = {}
        if history_years > 0:
            end = datetime.now(UTC)
            start = end - timedelta(days=round(history_years * 365.2425))
            total_days = max(1, (end.date() - start.date()).days)
            for pair in REQUIRED_PAIRS:
                row = snapshot["symbols"][pair]
                symbol = row.get("broker_symbol")
                if not symbol or not str(row.get("status", "")).startswith("RESOLVED"):
                    history[pair] = {
                        "status": row.get("status", "UNAVAILABLE"),
                        "candidates": row.get("candidates", []),
                    }
                    continue
                aggregate: dict[str, Any] = {
                    "symbol": symbol,
                    "from_utc": start.isoformat(),
                    "to_utc": end.isoformat(),
                    "ticks": 0,
                    "duplicate_ticks": 0,
                    "bars": {tf: 0 for tf in ("M1", "M5", "M15", "H1")},
                    "empty_windows": {},
                    "quality_issue_counts": {},
                }
                cursor = start
                day_index = 0
                while cursor < end:
                    stop = min(end, cursor + timedelta(days=1))
                    part = collector.download_history(
                        symbol,
                        cursor,
                        stop,
                        ticks=True,
                        timeframes=("M1", "M5", "M15", "H1"),
                        chunk_days=1,
                    )
                    aggregate["ticks"] += part["ticks"]
                    aggregate["duplicate_ticks"] += part["duplicate_ticks"]
                    for timeframe, count in part["bars"].items():
                        aggregate["bars"][timeframe] = aggregate["bars"].get(timeframe, 0) + count
                    for gap in part["gaps"]:
                        key = f"{gap['kind']}:{gap['status']}"
                        aggregate["empty_windows"][key] = aggregate["empty_windows"].get(key, 0) + 1
                    for issue in part["quality_issues"]:
                        key = f"{issue['kind']}:{issue['status']}"
                        aggregate["quality_issue_counts"][key] = (
                            aggregate["quality_issue_counts"].get(key, 0) + 1
                        )
                    cursor = stop
                    day_index += 1
                    if day_index % 7 == 0 or cursor >= end:
                        print(
                            f"history {pair}: {day_index}/{total_days} UTC day windows",
                            file=sys.stderr,
                            flush=True,
                        )
                fingerprint = snapshot["account"]["account_fingerprint"]
                aggregate["coverage"] = {
                    kind: collector.store.coverage(fingerprint, kind, symbol)
                    for kind in ("tick", "bar")
                }
                history[pair] = aggregate
        result = {
            "schema": "nexus.mt5.readonly.verification.v1",
            "result": "PASS_READ_ONLY_EVIDENCE"
            if snapshot["account"].get("equity") is not None
            else "FAIL",
            "checked_at_utc": datetime.now(UTC).isoformat(),
            "terminal_path": executable,
            "trading_enabled": False,
            "live_arming_enabled": False,
            "account": snapshot["account"],
            "symbols": snapshot["symbols"],
            "positions_count": len(snapshot["positions"]),
            "pending_orders_count": len(snapshot["pending_orders"]),
            "historical_order_count": len(snapshot["historical_orders"]),
            "deal_count": len(snapshot["deals"]),
            "market_history": history,
            "evidence_database": str(local / "evidence" / f"{key}.sqlite3"),
        }
        target = Path(output) if output else local / "reports" / f"readonly-verification-{key}.json"
        write_json_atomic(target, result)
        result["report_path"] = str(target)
        return result
    finally:
        mt5.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Connect to the current MT5 terminal in read-only mode"
    )
    parser.add_argument(
        "--terminal-path",
        help="Existing terminal64.exe path; never launches or logs into a terminal",
    )
    parser.add_argument(
        "--history-years",
        type=float,
        default=0.0,
        help="Optional actual-history backfill window in years (can take many hours)",
    )
    parser.add_argument("--output", help="Optional path for sanitized verification JSON")
    args = parser.parse_args()
    try:
        report = verify(args.terminal_path, args.history_years, args.output)
    except Exception as exc:
        print(
            json.dumps(
                {
                    "result": "BLOCKED_OR_FAILED",
                    "error_type": type(exc).__name__,
                    "detail": str(exc),
                    "trading_enabled": False,
                },
                indent=2,
            )
        )
        raise SystemExit(2) from exc
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
