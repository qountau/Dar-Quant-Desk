"""s05 -- real tick-data retrieval tester with freshness verification.

Selects instruments ACROSS EVERY ASSET CLASS from the actual broker catalogue
(never the old fixed pair list), retrieves real ticks through the production
``get_broker_tick`` / ``get_last_tick`` seams, and verifies timestamps and
market-data freshness against UTC now.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult

#: Mandated classes the selection must cover WHEN the broker offers them.
_MANDATED_CLASS_LABELS = ("FX", "FX_JPY", "XAU", "METAL", "INDEX", "ENERGY", "CRYPTO", "OTHER")

FRESH_THRESHOLD_SEC = 120.0  # generous: covers closed-market staleness labelling


def select_representatives(catalogue_rows: list[dict[str, Any]], per_class: int) -> list[str]:
    """Up to ``per_class`` fully-tradable VISIBLE symbols per instrument class."""
    by_class: dict[str, list[dict[str, Any]]] = {}
    for row in catalogue_rows:
        by_class.setdefault(row.get("instrument_class", "OTHER"), []).append(row)
    picked: list[str] = []
    for cls in sorted(by_class):
        rows = sorted(
            by_class[cls],
            key=lambda r: (not r.get("visible", False), r.get("broker_name", "")),
        )
        tradable = [r for r in rows if r.get("tradable_full")]
        for r in (tradable or rows)[:per_class]:
            picked.append(r["broker_name"])
    return picked


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s05_ticks",
        title="Real tick retrieval + timestamp/freshness verification",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        rows = ctx.get("catalogue_rows")
        if rows is None:
            res.status = "SKIPPED"
            res.errors.append("no catalogue from s03 -- run s03 first")
            res.finished_utc = datetime.now(UTC).isoformat()
            return res
        per_class = int(ctx["options"].get("per_class", 3))
        if ctx["options"].get("full_universe"):
            symbols = [r["broker_name"] for r in rows if r.get("tradable_full")]
        else:
            symbols = select_representatives(rows, per_class)
        ctx["representative_symbols"] = symbols

        now = datetime.now(UTC)
        tick_rows: list[dict[str, Any]] = []
        fresh, stale, failed = 0, 0, 0
        for sym in symbols:
            try:
                snap = adapter.get_broker_tick(sym)
                if not getattr(snap, "available", False) or snap.bid is None or snap.ask is None:
                    failed += 1
                    tick_rows.append(
                        {"symbol": sym, "available": False,
                         "error": getattr(snap, "error_state", "unavailable")}
                    )
                    continue
                t = getattr(snap, "time_utc", None)
                age = (now - t).total_seconds() if isinstance(t, datetime) else None
                is_fresh = age is not None and -5.0 <= age <= FRESH_THRESHOLD_SEC
                if is_fresh:
                    fresh += 1
                else:
                    stale += 1
                tick_rows.append(
                    {
                        "symbol": sym,
                        "available": True,
                        "bid": snap.bid,
                        "ask": snap.ask,
                        "spread_price": round(float(snap.ask) - float(snap.bid), 10),
                        "tick_time_utc": t.isoformat() if isinstance(t, datetime) else str(t),
                        "age_seconds": round(age, 3) if age is not None else None,
                        "fresh": is_fresh,
                        "time_msc": getattr(snap, "time_msc", None),
                    }
                )
            except Exception as exc:
                failed += 1
                tick_rows.append({"symbol": sym, "available": False, "error": str(exc)})
        csv_path = writer.write_csv("tick_provenance", tick_rows)
        if csv_path:
            res.csv_exports.append(str(csv_path.relative_to(writer.root)))

        # production TickData contract check on one symbol
        contract_ok = None
        if symbols:
            try:
                t = adapter.get_last_tick(symbols[0])
                contract_ok = all(
                    hasattr(t, f) for f in ("symbol", "timestamp", "bid", "ask")
                ) and float(t.ask) >= float(t.bid)
            except Exception as exc:
                contract_ok = False
                res.warnings.append(f"production TickData contract check failed: {exc}")

        classes_covered = sorted(
            {r.get("instrument_class", "OTHER") for r in rows if r["broker_name"] in symbols}
        )
        res.details = {
            "symbols_tested": len(symbols),
            "classes_covered": classes_covered,
            "ticks_fresh": fresh,
            "ticks_stale": stale,
            "ticks_failed": failed,
            "fresh_threshold_sec": FRESH_THRESHOLD_SEC,
            "production_tick_contract_ok": contract_ok,
            "server_now_utc": now.isoformat(),
            "note": (
                "A stale tick outside market hours (weekend/holiday/session "
                "break) is labelled, not fabricated fresh. Staleness on an "
                "OPEN market is a genuine finding for the returned evidence."
            ),
        }
        res.status = "PASS" if (fresh + stale) > 0 else "FAIL"
        if stale:
            res.warnings.append(
                f"{stale} tick(s) older than {FRESH_THRESHOLD_SEC}s -- expected "
                f"when the market is closed; suspicious during the session"
            )
        if failed:
            res.warnings.append(f"{failed} symbol(s) returned no tick (see CSV)")
    except Exception as exc:
        res.errors.append(f"tick retrieval crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
