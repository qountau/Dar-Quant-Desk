"""Machine-readable and human-readable ingestion reports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class ReportGenerator:
    def __init__(self, report_dir: Path | str = "output/daily_reports"):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def generate_ingestion_report(self, results: List[Dict[str, Any]]) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report = {
            "report_type": "ingestion",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_files": len(results),
            "success_count": sum(1 for r in results if r.get("success")),
            "failure_count": sum(1 for r in results if not r.get("success")),
            "results": results,
        }
        path = self.report_dir / f"ingestion_report_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        return str(path)
