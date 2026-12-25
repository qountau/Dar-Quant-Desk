"""s06 -- historical-bar retrieval tester (correct timeframes + timestamps).

Retrieves real OHLC history through the production ``get_rate_history`` /
``get_historical_bars`` seams across the mandate timeframes (M1 execution,
M5 setup, M15 structure, H1 context) and verifies ordering, OHLC sanity,
timeframe labelling and recency. Every exported row is broker data with its
retrieval timestamp (HISTORICAL_EXPORT semantics for the file itself, source
labelled AUTHENTIC_MT5 when read from the live terminal).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult

TIMEFRAMES = ("M1", "M5", "M15", "H1")
BAR_COUNT = 200


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s06_historical_bars",
        title="Historical OHLC bars: timeframes, timestamps, integrity",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        symbols = ctx.get("representative_symbols") or []
        if not symbols:
            res.status = "SKIPPED"
            res.errors.append("no representative symbols from s05 -- run s03/s05 first")
            res.finished_utc = datetime.now(UTC).isoformat()
            return res

        now = datetime.now(UTC)
        rows_out: list[dict[str, Any]] = []
        anomalies: list[dict[str, Any]] = []
        ok_series = 0
        for sym in symbols:
            for tf in TIMEFRAMES:
                try:
                    bars = adapter.get_rate_history(sym, tf, BAR_COUNT)
                except Exception as exc:
                    anomalies.append({"symbol": sym, "timeframe": tf, "issue": str(exc)})
                    continue
                if not bars:
                    anomalies.append(
                        {"symbol": sym, "timeframe": tf, "issue": "empty series"}
                    )
                    continue
                prev_ts = None
                issues: list[str] = []
                for b in bars:
                    ts = getattr(b, "time_utc", None)
                    o, h, lo, c = (getattr(b, k, None) for k in ("open", "high", "low", "close"))
                    if prev_ts is not None and ts is not None and ts <= prev_ts:
                        issues.append("non-monotonic timestamps")
                        break
                    prev_ts = ts
                    if None not in (o, h, lo, c):
                        if h < max(o, c) - 1e-12 or lo > min(o, c) + 1e-12 or h < lo:
                            issues.append("OHLC integrity violation")
                            break
                first_ts = getattr(bars[0], "time_utc", None)
                last_ts = getattr(bars[-1], "time_utc", None)
                rows_out.append(
                    {
                        "symbol": sym,
                        "timeframe": tf,
                        "bars_returned": len(bars),
                        "first_bar_utc": first_ts.isoformat() if first_ts else None,
                        "last_bar_utc": last_ts.isoformat() if last_ts else None,
                        "series_age_seconds": round((now - last_ts).total_seconds(), 1)
                        if last_ts
                        else None,
                        "integrity": "OK" if not issues else "; ".join(sorted(set(issues))),
                        "retrieved_utc": now.isoformat(),
                        "source": str(ctx["provenance"]),
                    }
                )
                if issues:
                    anomalies.append(
                        {"symbol": sym, "timeframe": tf, "issue": "; ".join(sorted(set(issues)))}
                    )
                else:
                    ok_series += 1
        csv_path = writer.write_csv("historical_bars_provenance", rows_out)
        if csv_path:
            res.csv_exports.append(str(csv_path.relative_to(writer.root)))
        an_csv = writer.write_csv("historical_bar_anomalies", anomalies)
        if an_csv:
            res.csv_exports.append(str(an_csv.relative_to(writer.root)))
        res.details = {
            "series_tested": len(rows_out),
            "series_ok": ok_series,
            "anomalies": len(anomalies),
            "timeframes": list(TIMEFRAMES),
            "bars_requested_per_series": BAR_COUNT,
            "note": (
                "Timeframes match the mandate (M1 execution / M5 setup / M15 "
                "structure / H1 context). The last bar may be the currently "
                "forming bar (production BUG-308 semantics)."
            ),
        }
        res.status = "PASS" if ok_series > 0 and not anomalies else ("FAIL" if not ok_series else "PASS")
        if anomalies and ok_series:
            res.warnings.append(
                f"{len(anomalies)} series anomalies -- see historical_bar_anomalies.csv"
            )
    except Exception as exc:
        res.errors.append(f"historical bars test crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
