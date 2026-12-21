"""Backtesting Agent handoff adapter (standalone, replaceable by Arena AI)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class BacktestHandoffAdapter:
    """
    Produces a standardized handoff record for the existing Backtesting Agent.
    Does NOT implement backtesting.
    Requires authentic MT5 data; synthetic data is forbidden for promotion.
    """

    def __init__(self, handoff_dir: Path | str = "data/handoffs/backtest"):
        self.handoff_dir = Path(handoff_dir)
        self.handoff_dir.mkdir(parents=True, exist_ok=True)

    def create_handoff(
        self,
        package: Dict[str, Any],
        fingerprint: str,
        source_path: str,
        normalized_path: Optional[str] = None,
        research_job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        job_id = f"BT-{uuid.uuid4().hex[:12].upper()}"
        now = datetime.now(timezone.utc).isoformat()

        bt_req = package.get("backtest_requirements", {})

        record = {
            "job_id": job_id,
            "handoff_type": "BACKTEST_AGENT",
            "strategy_id": package["strategy_id"],
            "strategy_version": package["strategy_version"],
            "fingerprint": fingerprint,
            "original_package_location": source_path,
            "normalized_package_location": normalized_path,
            "research_job_id": research_job_id,
            "required_instruments": package.get("market_universe", []),
            "required_timeframes": package.get("timeframes", {}),
            "required_backtesting_protocol": {
                "walk_forward": bt_req.get("walk_forward", True),
                "out_of_sample_locked": bt_req.get("out_of_sample_locked", True),
                "realistic_costs": bt_req.get("realistic_costs", True),
                "min_trades": bt_req.get("min_trades", 30),
                "regime_analysis": bt_req.get("regime_analysis", True),
                "monte_carlo": bt_req.get("monte_carlo", True),
                "parameter_sensitivity": bt_req.get("parameter_sensitivity", True),
            },
            "cost_assumptions": {
                "spread": package.get("spread_requirements", {}),
                "slippage": package.get("slippage_assumptions", {}),
                "commission": package.get("commission_requirements", {}),
            },
            "risk_interface": package.get("strategy_risk_interface", {}),
            "authentic_data_required": True,
            "synthetic_data_forbidden_for_promotion": True,
            "current_validation_status": package.get("validation_status"),
            "backtest_status": "UNTESTED",
            "provenance": {
                "research_run_id": package.get("research_run_id"),
                "created_at": package.get("created_at"),
            },
            "handoff_timestamp": now,
            "labels": package.get("labels", []),
            "notes": (
                "Standalone handoff. Requires authentic MT5 data from the existing "
                "project pipeline. Arena AI must connect this to the real Backtesting Agent. "
                "No performance results are present; strategy remains UNTESTED."
            ),
        }

        out_path = self.handoff_dir / f"{job_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        record["_handoff_file"] = str(out_path)
        return record
