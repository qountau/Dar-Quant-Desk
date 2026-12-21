"""Research Agent handoff adapter (standalone, replaceable by Arena AI)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class ResearchHandoffAdapter:
    """
    Produces a standardized handoff record for the existing Research Agent.
    Does NOT implement the Research Agent itself.
    Arena AI will map this to the real project interface.
    """

    def __init__(self, handoff_dir: Path | str = "data/handoffs/research"):
        self.handoff_dir = Path(handoff_dir)
        self.handoff_dir.mkdir(parents=True, exist_ok=True)

    def create_handoff(
        self,
        package: Dict[str, Any],
        fingerprint: str,
        source_path: str,
        normalized_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        job_id = f"RH-{uuid.uuid4().hex[:12].upper()}"
        now = datetime.now(timezone.utc).isoformat()

        record = {
            "job_id": job_id,
            "handoff_type": "RESEARCH_AGENT",
            "strategy_id": package["strategy_id"],
            "strategy_version": package["strategy_version"],
            "fingerprint": fingerprint,
            "original_package_location": source_path,
            "normalized_package_location": normalized_path,
            "research_hypothesis": package.get("research_hypothesis"),
            "required_instruments": package.get("market_universe", []),
            "required_timeframes": package.get("timeframes", {}),
            "required_data": {
                "authentic_mt5": True,
                "tick_data": package.get("tick_data_requirements", {}).get("required", False),
                "volume_data": package.get("volume_data_requirements", {}).get("required", False),
            },
            "backtest_protocol_required": package.get("backtest_requirements", {}),
            "current_validation_status": package.get("validation_status", "RESEARCH_CANDIDATE"),
            "provenance": {
                "research_run_id": package.get("research_run_id"),
                "created_at": package.get("created_at"),
                "research_sources": package.get("research_sources", []),
            },
            "handoff_timestamp": now,
            "labels": package.get("labels", []),
            "notes": "Standalone handoff record. Arena AI must map to real Research Agent.",
        }

        out_path = self.handoff_dir / f"{job_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        record["_handoff_file"] = str(out_path)
        return record
