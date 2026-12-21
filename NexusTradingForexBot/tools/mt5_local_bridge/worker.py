"""One read-only worker per already-running MT5 terminal. Never submits orders."""

from __future__ import annotations

import argparse
import importlib
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .evidence import ReadOnlyEvidenceCollector, ReadOnlyEvidenceStore
from .protocol import (
    encode_chart_status,
    replace_with_retry,
    safe_text,
    terminal_key,
    write_json_atomic,
)

POLL_SECONDS = 2
STATUS_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Nexus" / "mt5-bridge" / "status"


def _string(value: Any) -> str:
    return safe_text(value)


def _snapshot(
    mt5: Any,
    terminal_path: str,
    terminal_id: str,
    collector: ReadOnlyEvidenceCollector,
    history_lookback_days: int | None,
) -> dict[str, Any]:
    """Collect and persist one read-only account-wide evidence snapshot."""
    result = collector.collect_snapshot(history_lookback_days=history_lookback_days)
    account = result["account"]
    terminal_info = mt5.terminal_info()
    data_path = (
        _string(getattr(terminal_info, "data_path", "")) if terminal_info is not None else ""
    )
    result.update(
        {
            "terminal_id": terminal_id,
            "executable_path": terminal_path,
            "data_path": data_path,
            "state": "CONNECTED_UNAPPROVED",
            "mode": "READ_ONLY",
            "heartbeat_epoch": int(time.time()),
            "trade_allowed": False,
            "fx_pair_count": sum(
                row.get("status", "").startswith("RESOLVED")
                for row in result.get("symbols", {}).values()
            ),
            "tradeable_symbol_count": sum(
                bool(row.get("spec")) for row in result.get("symbols", {}).values()
            ),
            "trading_enabled": False,
        }
    )
    result["account"]["state"] = "CONNECTED_UNAPPROVED"
    result["account"]["account_approval"] = "PENDING_LOCAL_APPROVAL"
    # Publish only masked identity and a one-way fingerprint; never raw login.
    if data_path:
        chart_path = Path(data_path) / "MQL5" / "Files" / "Nexus" / "bridge_status.txt"
        chart_path.parent.mkdir(parents=True, exist_ok=True)
        status_line = {
            "state": result["state"],
            "mode": "READ_ONLY",
            "company": account.get("broker", ""),
            "server": account.get("server", ""),
            "login": account.get("masked_login", ""),
            "tradeable_symbol_count": sum(
                row.get("status", "").startswith("RESOLVED") for row in result["symbols"].values()
            ),
            "heartbeat_epoch": result["heartbeat_epoch"],
        }
        temp = chart_path.with_suffix(".txt.tmp")
        temp.write_text(encode_chart_status(status_line), encoding="ascii", errors="replace")
        replace_with_retry(temp, chart_path)
    return result


def run_worker(terminal_path: str, terminal_id: str) -> None:
    if os.name != "nt":
        raise SystemExit("The MT5 local bridge worker is Windows-only.")
    status_path = STATUS_ROOT / f"{terminal_id}.json"
    STATUS_ROOT.mkdir(parents=True, exist_ok=True)
    evidence_root = STATUS_ROOT.parent / "evidence"
    store = ReadOnlyEvidenceStore(evidence_root / f"{terminal_id}.sqlite3")
    mt5: Any = None
    collector: ReadOnlyEvidenceCollector | None = None
    initialized = False
    attempt = 0
    next_history_refresh = 0.0
    next_market_refresh = 0.0
    while True:
        try:
            if mt5 is None:
                try:
                    mt5 = importlib.import_module("MetaTrader5")
                    collector = ReadOnlyEvidenceCollector(mt5, store)
                except ImportError:
                    write_json_atomic(
                        status_path,
                        {
                            "terminal_id": terminal_id,
                            "state": "BRIDGE_DEPENDENCY_MISSING",
                            "mode": "READ_ONLY",
                            "account_approval": "PENDING_LOCAL_APPROVAL",
                            "trading_enabled": False,
                            "heartbeat_epoch": int(time.time()),
                        },
                    )
                    time.sleep(min(60, 2 ** min(attempt, 5)))
                    attempt += 1
                    continue
            if not initialized:
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                initialized = bool(mt5.initialize(path=terminal_path, timeout=5000))
            if initialized and collector is not None:
                now = time.monotonic()
                history_days = (
                    30
                    if next_history_refresh == 0
                    else (7 if now >= next_history_refresh else None)
                )
                data = _snapshot(mt5, terminal_path, terminal_id, collector, history_days)
                if history_days is not None:
                    next_history_refresh = now + 60.0
                if now >= next_market_refresh:
                    market_sync = []
                    end_utc = datetime.now(UTC)
                    start_utc = end_utc - timedelta(minutes=5)
                    for symbol_row in data.get("symbols", {}).values():
                        symbol = symbol_row.get("broker_symbol")
                        if not symbol or not str(symbol_row.get("status", "")).startswith(
                            "RESOLVED"
                        ):
                            continue
                        try:
                            market_sync.append(
                                collector.download_history(
                                    symbol,
                                    start_utc,
                                    end_utc,
                                    ticks=True,
                                    timeframes=("M1", "M5", "M15", "H1"),
                                )
                            )
                        except Exception as market_exc:
                            market_sync.append(
                                {
                                    "symbol": symbol,
                                    "status": "READ_FAILED",
                                    "error_type": type(market_exc).__name__,
                                }
                            )
                    data["market_sync"] = market_sync
                    next_market_refresh = now + 60.0
                attempt = 0
            else:
                error = mt5.last_error()
                data = {
                    "terminal_id": terminal_id,
                    "executable_path": terminal_path,
                    "state": "ATTACH_FAILED",
                    "mode": "READ_ONLY",
                    "account_approval": "PENDING_LOCAL_APPROVAL",
                    "last_error_code": int(error[0]) if error else None,
                    "heartbeat_epoch": int(time.time()),
                    "trading_enabled": False,
                }
                attempt += 1
                try:
                    mt5.shutdown()
                except Exception:
                    pass
                time.sleep(min(60, 2 ** min(attempt, 5)))
            write_json_atomic(status_path, data)
        except Exception as exc:
            # No exception text/arguments or account identifier is persisted.
            write_json_atomic(
                status_path,
                {
                    "terminal_id": terminal_id,
                    "executable_path": terminal_path,
                    "state": "READ_ONLY_EVIDENCE_ERROR",
                    "error_type": type(exc).__name__,
                    "mode": "READ_ONLY",
                    "account_approval": "PENDING_LOCAL_APPROVAL",
                    "heartbeat_epoch": int(time.time()),
                    "trading_enabled": False,
                },
            )
            try:
                mt5.shutdown()
            except Exception:
                pass
            initialized = False
            attempt += 1
            time.sleep(min(60, 2 ** min(attempt, 5)))
        time.sleep(POLL_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only MT5 terminal monitor")
    parser.add_argument("--terminal-path", required=True)
    parser.add_argument("--terminal-id", default="")
    args = parser.parse_args()
    key = args.terminal_id or terminal_key(args.terminal_path)
    run_worker(args.terminal_path, key)


if __name__ == "__main__":
    main()
