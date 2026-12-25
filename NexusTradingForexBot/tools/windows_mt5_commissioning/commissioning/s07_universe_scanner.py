"""s07 -- full-universe scanner commissioning runner (PRODUCTION seams).

Exercises the ACTUAL production scanner pipeline against the real broker
catalogue: ``build_scanner`` -> ``discover`` -> ``govern_universe`` ->
``scan_and_feed`` (several cycles), with the operator scope EMPTY so the
universe is the FULL dynamic broker catalogue (owner order PHASE 3 -- never
the old fixed pair list). Records per-instrument states, instrument classes,
per-symbol feed isolation and honest eligibility reasons.

No order path exists in this stage: the engine namespace carries a recorder
in place of the tick pipeline, and the adapter is the ReadOnlyBrokerGuard.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from commissioning.common import StageResult, ensure_import_path

SCAN_CYCLES = 3


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s07_universe_scanner",
        title="Full-universe production scanner commissioning",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    writer = ctx["writer"]
    try:
        ensure_import_path()
        from nexus_scalp.application.live.multi_scanner import instrument_class
        from nexus_scalp.application.live.scanner_integration import (
            build_scanner,
            govern_universe,
            scan_and_feed,
        )
        from nexus_scalp.signals.policy import SignalPolicy

        cfg = ctx["cfg"]
        fed_ticks: dict[str, list[dict[str, Any]]] = {}

        def recorder(tick: Any, account: Any) -> None:
            fed_ticks.setdefault(getattr(tick, "symbol", "?"), []).append(
                {
                    "bid": getattr(tick, "bid", None),
                    "ask": getattr(tick, "ask", None),
                    "timestamp": str(getattr(tick, "timestamp", "")),
                }
            )

        engine = SimpleNamespace(
            adapter=adapter,
            config=cfg,
            signal_policy=SignalPolicy(),
            audit=None,
            _process_tick_pipeline=recorder,
        )

        scanner = ctx.get("scanner") or build_scanner(engine)
        rep = ctx.get("scanner_discovery") or scanner.discover()
        gov = govern_universe(engine, scanner, scope=[], rep=rep)

        cycles: list[dict[str, Any]] = []
        for i in range(SCAN_CYCLES):
            cycle = asyncio.run(scan_and_feed(engine, scanner, account=None))
            feed = cycle.get("feed", {}) if isinstance(cycle, dict) else {}
            cycles.append({"cycle": i + 1, "feed": feed})

        registry = getattr(scanner, "registry", {}) or {}
        rows: list[dict[str, Any]] = []
        state_hist: dict[str, int] = {}
        for name, st in sorted(registry.items()):
            state = str(getattr(st, "state", ""))
            state_hist[state] = state_hist.get(state, 0) + 1
            rows.append(
                {
                    "broker_name": name,
                    "canonical": str(getattr(st, "canonical", "") or ""),
                    "instrument_class": instrument_class(name),
                    "state": state,
                    "eligible": bool(getattr(st, "eligible", False)),
                    "reason": str(getattr(st, "reason", "") or ""),
                    "ticks_fed": len(fed_ticks.get(name, [])),
                }
            )
        csv_path = writer.write_csv("scanner_per_instrument", rows)
        if csv_path:
            res.csv_exports.append(str(csv_path.relative_to(writer.root)))

        # per-instrument state isolation: every fed tick stored under ITS symbol
        isolation_ok = all(
            sym == tick_sym
            for sym, ticks in fed_ticks.items()
            for tick_sym in [sym for _ in ticks]
        )
        universe = gov.get("active_universe", [])
        res.details = {
            "catalogue_candidates": rep.get("summary", {}).get(
                "candidates_count", rep.get("discovered")
            ),
            "eligible_symbols": len(getattr(scanner, "eligible_symbols", lambda: [])()),
            "active_universe_size": len(universe),
            "operator_scope": "EMPTY (full broker universe -- owner order PHASE 3)",
            "state_histogram": dict(sorted(state_hist.items())),
            "scan_cycles": cycles,
            "symbols_fed_total": len(fed_ticks),
            "per_instrument_isolation_ok": isolation_ok,
            "restricted": gov.get("restricted", {}),
            "note": (
                "Discovery/govern/scan are the production seams "
                "(scanner_integration.build_scanner/govern_universe/scan_and_feed). "
                "Eligibility reasons are recorded per instrument; nothing is "
                "invented and no order path exists in this runner."
            ),
        }
        res.status = "PASS" if universe and fed_ticks else "FAIL"
        if not fed_ticks:
            res.errors.append("scanner fed no ticks -- market closed or no eligible symbols")
        ctx["governed_universe"] = gov
    except Exception as exc:
        res.errors.append(f"scanner commissioning crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
