#!/usr/bin/env python3
"""Strategy-research pipeline demo — runs the REAL pipeline end to end.

Stages (each printed with real evidence as it happens):
  1. ingest the v1 sample packages from third_party/ into data/strategy_research/incoming/
  2. run the real ingestion pipeline (schema v2 + migration, fingerprint, dedup, registry)
  3. dispatch through the REAL ResearchAgent (rows land in the trading-floor store)
  4. dispatch the eligible candidate to the backtest layer (honest BLOCKED_DATA_UNAVAILABLE
     when no authentic MT5 data is present — never fabricated)
  5. print the persisted status snapshot + where to watch it in the dashboard API

Usage (from the repo root, after `pip install -e .`):
    python scripts/demo_strategy_research.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

SAMPLES = REPO / "third_party" / "strategy_research_v1.0.0" / "examples" / "sample_strategies"


def main() -> int:
    from nexus_scalp.strategy_research.config import load_config
    from nexus_scalp.strategy_research.dispatch import (
        BacktestDispatcher,
        ResearchDispatcher,
    )
    from nexus_scalp.strategy_research.ingestion import IngestionPipeline

    cfg_path = REPO / "configs" / "strategy_research_config.json"
    print(f"[0] config: {cfg_path}")
    cfg = load_config(cfg_path)
    print(f"    universe={cfg.research_universe}")
    print(
        f"    risk guard: max_total_exposure={cfg.risk_guard.max_total_exposure} (interim stricter)"
    )

    pipe = IngestionPipeline(cfg)

    print("\n[1] delivering UNTESTED sample packages to the incoming queue:")
    for f in sorted(SAMPLES.glob("*.json")):
        dest = cfg.incoming_dir / f"DEMO_{f.name}"
        shutil.copy(f, dest)
        print(f"    -> {dest.name}")

    print("\n[2] ingestion (schema v2 + explicit migration, fingerprint, dedup, registry):")
    summary = pipe.run_batch()
    for r in summary["results"]:
        mig = " [v1->v2 migrated]" if r.get("migration") else ""
        print(f"    {r['file'].split('/')[-1]:40} {r['status']}{mig}")
        for err in r.get("errors", [])[:2]:
            print(f"        reason: {err.splitlines()[0][:110]}")

    print("\n[3] REAL ResearchAgent dispatch (candidate consumption):")
    from nexus_scalp.agents.gateway import TradingFloorGateway
    from nexus_scalp.agents.research_agent import ResearchAgent
    from nexus_scalp.agents.store import TradingFloorStore

    store = TradingFloorStore()
    agent = ResearchAgent(TradingFloorGateway(store=store), store)
    for res in ResearchDispatcher(pipe.registry, research_agent=agent).drain():
        print(f"    {res['strategy_id']}: {res['events']}")

    print("\n[4] backtest dispatch (authentic-data gate is honest):")
    for res in BacktestDispatcher(pipe.registry).drain():
        print(f"    {res['strategy_id']}: {res['events']}")

    print("\n[5] persisted state (what the dashboard shows):")
    for pkg in pipe.registry.get_all_current_packages():
        sid, ver = pkg["strategy_id"], pkg["strategy_version"]
        snap = pipe.registry.get_status_snapshot(sid, ver)
        print(f"    {sid} v{ver}: {json.dumps(snap)}")

    print("\nOversee it live:")
    print("  API   : GET /api/v1/research/strategy-pipeline/status")
    print("          GET /api/v1/research/strategy-pipeline/strategies")
    print("          (Authorization: Bearer $NSE_WEB_AUTH_TOKEN)")
    print("  Queue : ls data/strategy_research/{incoming,processed,rejected,archive}")
    print("  Drop new Grok packages into data/strategy_research/incoming/ — the")
    print("  ResearchWorker tick drains them automatically (Part-13 trigger).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
