"""DAILY LEARNING / SELF-IMPROVEMENT LOOP (Agent 6 core).

`daily_review()` runs on real recorded outcomes in SQLite (never static
files) and:

  * computes win rate, expectancy, profit factor, max DD,
    per-regime / per-feature failure stats,
  * identifies repeating mistakes (grouped rejection reasons), blocked
    setups and false signals,
  * persists new lessons + updates active rules/weights,
  * regenerates the learning summary the dashboard reads.

CLI: `nexus agents daily-review`  (also: python -m nexus_scalp.agents.learning)
"""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from typing import Any

from nexus_scalp.agents.contracts import now_iso
from nexus_scalp.agents.store import TradingFloorStore


def daily_review(
    store: TradingFloorStore | None = None, min_trades_for_promotion: int = 30
) -> dict[str, Any]:
    store = store or TradingFloorStore()
    run_utc = now_iso()

    fills = store.query("SELECT * FROM tf_fills ORDER BY id ASC")
    decisions = store.query("SELECT * FROM tf_risk_decisions ORDER BY id ASC")
    setups = store.query("SELECT * FROM tf_setups ORDER BY id ASC")

    closed = [f for f in fills if f.get("status") == "CLOSED"]
    metrics: dict[str, Any] = {
        "trades_total": len(fills),
        "trades_closed": len(closed),
        "decisions_total": len(decisions),
        "decisions_rejected": sum(1 for d in decisions if d["verdict"] == "REJECT"),
    }

    pnls = [_f(f.get("realized_pnl")) for f in closed]
    pnls = [p for p in pnls if p is not None]
    if pnls:
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        metrics.update(
            {
                "win_rate_pct": round(len(wins) / len(pnls) * 100.0, 2),
                "expectancy": round(statistics.fmean(pnls), 4),
                "profit_factor": round(sum(wins) / abs(sum(losses)), 3)
                if losses and sum(losses)
                else None,
                "avg_win": round(statistics.fmean(wins), 4) if wins else 0.0,
                "avg_loss": round(statistics.fmean(losses), 4) if losses else 0.0,
                "best": max(pnls),
                "worst": min(pnls),
            }
        )
    else:
        metrics.update(
            {
                "win_rate_pct": None,
                "expectancy": None,
                "profit_factor": None,
                "note": "NO_CLOSED_TRADES — outcome metrics stay null until "
                "fills close (never invented)",
            }
        )

    # max DD from the equity journal
    eq = store.query("SELECT equity FROM tf_equity ORDER BY id ASC")
    if eq:
        peak, max_dd = float(eq[0]["equity"]), 0.0
        for r in eq:
            peak = max(peak, float(r["equity"]))
            max_dd = max(max_dd, (peak - float(r["equity"])) / peak * 100.0 if peak else 0.0)
        metrics["max_drawdown_pct"] = round(max_dd, 3)

    # per-regime / per-feature failure stats (from setup evidence + decisions)
    regime_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"setups": 0, "rejected": 0})
    for s in setups:
        reg = s.get("regime") or "UNKNOWN"
        regime_stats[reg]["setups"] += 1
    for d in decisions:
        if d["verdict"] == "REJECT":
            try:
                rules = json.loads(d["rules"] or "[]")
            except (TypeError, ValueError):
                rules = []
            for r in rules:
                if r.get("verdict") == "REJECT":
                    key = r.get("rule", "unknown")
                    regime_stats["REJECTIONS"][key] = regime_stats["REJECTIONS"].get(key, 0) + 1

    # repeating mistakes = rejection reasons seen more than once
    reject_reasons = Counter()
    for d in decisions:
        if d["verdict"] == "REJECT":
            try:
                rules = json.loads(d["rules"] or "[]")
            except (TypeError, ValueError):
                rules = []
            for r in rules:
                if r.get("verdict") == "REJECT":
                    reject_reasons[r.get("rule", "unknown")] += 1
    repeating = [{"reason": k, "count": v} for k, v in reject_reasons.most_common() if v > 1]

    # ---- persist lessons -------------------------------------------------
    lessons_created = 0

    def add_lesson(category: str, lesson: str, evidence: str, status: str):
        nonlocal lessons_created
        store.execute(
            "INSERT INTO tf_lessons(created_utc, category, lesson, evidence, status)"
            " VALUES (?,?,?,?,?)",
            (run_utc, category, lesson, evidence, status),
        )
        lessons_created += 1

    if metrics.get("trades_closed", 0) == 0:
        add_lesson(
            "outcomes",
            "no closed trades yet — every outcome metric stays null rather "
            "than being fabricated; keep journaling fills to CLOSE",
            f"tf_fills rows={len(fills)}",
            "OPEN",
        )
    if repeating:
        for r in repeating[:5]:
            add_lesson(
                "repeating_mistake",
                f"risk rule '{r['reason']}' rejected {r['count']}+ setups — "
                f"review whether the scanner/analyst keeps proposing these",
                json.dumps(r),
                "OPEN",
            )
    if metrics.get("max_drawdown_pct") is not None and metrics["max_drawdown_pct"] > 3.0:
        add_lesson(
            "drawdown",
            f"recorded max drawdown {metrics['max_drawdown_pct']}% is above the "
            f"3% working band (mandate hard limit 5%) — tighten entries",
            json.dumps({"max_dd": metrics["max_drawdown_pct"]}),
            "OPEN",
        )
    if pnls and metrics.get("profit_factor") is not None:
        if metrics["profit_factor"] < 1.0 and metrics["trades_closed"] >= 5:
            add_lesson(
                "performance",
                f"profit factor {metrics['profit_factor']} over "
                f"{metrics['trades_closed']} closed trades — disable the "
                f"currently dominant pattern until re-verified",
                json.dumps({"pf": metrics["profit_factor"]}),
                "OPEN",
            )
        sample_warning = ""
        if metrics["trades_closed"] < min_trades_for_promotion:
            sample_warning = (
                f"sample {metrics['trades_closed']} < "
                f"{min_trades_for_promotion}: nothing is promotable yet"
            )
            add_lesson(
                "sample_size",
                sample_warning,
                json.dumps({"trades": metrics["trades_closed"]}),
                "OPEN",
            )

    # ---- active rules/weights -------------------------------------------
    if repeating:
        top = repeating[0]["reason"]
        store.execute(
            "INSERT OR REPLACE INTO tf_rules(name, value, updated_utc, origin) VALUES (?,?,?,?)",
            (f"downweight_setup_family:{top}", "0.75", run_utc, "daily_review"),
        )
    store.execute(
        "INSERT OR REPLACE INTO tf_rules(name, value, updated_utc, origin) VALUES (?,?,?,?)",
        ("sample_size_gate", str(min_trades_for_promotion), run_utc, "daily_review"),
    )

    store.execute(
        "INSERT INTO tf_daily_reviews(run_utc, metrics, failures, lessons_created, notes)"
        " VALUES (?,?,?,?,?)",
        (
            run_utc,
            json.dumps(metrics),
            json.dumps(repeating),
            lessons_created,
            "computed from DB rows only",
        ),
    )
    store.event(
        "learning",
        "daily_review",
        "PASS",
        f"{lessons_created} lessons · {len(repeating)} repeating mistakes",
        {"metrics": metrics},
    )

    return {
        "run_utc": run_utc,
        "metrics": metrics,
        "per_regime": dict(regime_stats),
        "repeating_mistakes": repeating,
        "lessons_created": lessons_created,
        "sample_size_gate": min_trades_for_promotion,
    }


def _f(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    print(json.dumps(daily_review(), indent=2, default=str))
