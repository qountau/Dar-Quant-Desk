"""Main ingestion pipeline: detect → validate → fingerprint → dedup → register → handoff."""

from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema_validator import SchemaValidator
from .fingerprint import StrategyFingerprinter
from .duplicate_detector import DuplicateDetector
from .registry import StrategyRegistry
from .queue_manager import QueueManager
from .status_manager import StatusManager
from .research_handoff import ResearchHandoffAdapter
from .backtest_handoff import BacktestHandoffAdapter
from .reporting import ReportGenerator


class IngestionPipeline:
    """
    Full ingestion workflow for a single strategy package or a batch of incoming files.
    """

    def __init__(
        self,
        base_dir: Path | str = ".",
        registry_db: Optional[Path | str] = None,
    ):
        self.base_dir = Path(base_dir)
        data_dir = self.base_dir / "data"
        self.queue = QueueManager(
            incoming_dir=data_dir / "incoming",
            processed_dir=data_dir / "processed",
            rejected_dir=data_dir / "rejected",
        )
        schema_path = self.base_dir / "schemas" / "strategy_package.schema.json"
        self.validator = SchemaValidator(schema_path)
        self.fingerprinter = StrategyFingerprinter()
        self.duplicate_detector = DuplicateDetector(self.fingerprinter)
        db_path = registry_db or (data_dir / "registry" / "strategies.db")
        self.registry = StrategyRegistry(db_path)
        self.status_manager = StatusManager()
        self.research_handoff = ResearchHandoffAdapter(data_dir / "handoffs" / "research")
        self.backtest_handoff = BacktestHandoffAdapter(data_dir / "handoffs" / "backtest")
        self.reporter = ReportGenerator(self.base_dir / "output" / "daily_reports")

    def process_file(self, path: Path) -> Dict[str, Any]:
        """Process a single JSON file. Returns a result dict."""
        result: Dict[str, Any] = {
            "file": str(path),
            "success": False,
            "strategy_id": None,
            "version": None,
            "fingerprint": None,
            "status": None,
            "errors": [],
            "duplicate": None,
            "research_handoff": None,
            "backtest_handoff": None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # 1. Load
        try:
            with open(path, "r", encoding="utf-8") as f:
                package = json.load(f)
        except Exception as e:
            result["errors"].append(f"JSON load failed: {e}")
            self.queue.move_to_rejected(path, "\n".join(result["errors"]))
            return result

        result["strategy_id"] = package.get("strategy_id")
        result["version"] = package.get("strategy_version")

        # 2. Schema validation
        is_valid, errors = self.validator.validate(package)
        if not is_valid:
            result["errors"] = errors
            result["status"] = "SCHEMA_VALIDATION_FAILED"
            # Still try to register rejection if possible
            try:
                fp = self.fingerprinter.fingerprint(package) if package else "invalid"
                self.registry.register(
                    package, fp, source_path=str(path), initial_status="SCHEMA_VALIDATION_FAILED"
                )
            except Exception:
                pass
            self.queue.move_to_rejected(path, "\n".join(errors))
            return result

        # 3. Fingerprint
        fingerprint = self.fingerprinter.fingerprint(package)
        result["fingerprint"] = fingerprint
        package["fingerprint"] = fingerprint  # enrich

        # 4. Duplicate detection
        existing_fps = self.registry.get_fingerprint_map()
        existing_pkgs = self.registry.get_all_current_packages()
        dup = self.duplicate_detector.check(package, existing_pkgs, existing_fps)
        result["duplicate"] = {
            "is_exact": dup.is_exact_duplicate,
            "is_near": dup.is_near_duplicate,
            "matched_id": dup.matched_strategy_id,
            "similarity": dup.similarity_score,
            "reason": dup.reason,
        }

        if dup.is_exact_duplicate:
            result["status"] = "DUPLICATE_REJECTED"
            result["errors"].append(dup.reason)
            try:
                self.registry.register(
                    package, fingerprint, source_path=str(path), initial_status="DUPLICATE_REJECTED"
                )
            except Exception:
                pass
            self.queue.move_to_rejected(path, dup.reason)
            return result

        # Near-duplicates are flagged but still accepted as RESEARCH_CANDIDATE
        # (owner / research agent can decide). We record the relationship.

        # 5. Register
        registered = self.registry.register(
            package,
            fingerprint,
            source_path=str(path),
            initial_status="RESEARCH_CANDIDATE",
        )
        if not registered:
            result["errors"].append("Version already registered (idempotent skip)")
            result["status"] = "RESEARCH_CANDIDATE"
            # Still move to processed
            dest = self.queue.move_to_processed(path, package["strategy_id"], package["strategy_version"])
            result["processed_path"] = str(dest)
            result["success"] = True
            return result

        # 6. Research handoff
        rh = self.research_handoff.create_handoff(
            package, fingerprint, source_path=str(path)
        )
        result["research_handoff"] = rh

        # 7. Backtest handoff (queued for later; strategy still UNTESTED)
        bt = self.backtest_handoff.create_handoff(
            package,
            fingerprint,
            source_path=str(path),
            research_job_id=rh.get("job_id"),
        )
        result["backtest_handoff"] = bt

        # 8. Move to processed
        dest = self.queue.move_to_processed(
            path, package["strategy_id"], package["strategy_version"]
        )
        result["processed_path"] = str(dest)
        result["status"] = "RESEARCH_CANDIDATE"
        result["success"] = True
        return result

    def run_batch(self) -> Dict[str, Any]:
        """Process all files currently in the incoming directory."""
        files = self.queue.list_incoming()
        results = []
        for f in files:
            try:
                r = self.process_file(f)
            except Exception as e:
                r = {
                    "file": str(f),
                    "success": False,
                    "errors": [str(e), traceback.format_exc()],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            results.append(r)

        report = self.reporter.generate_ingestion_report(results)
        return {
            "processed_count": len(results),
            "success_count": sum(1 for r in results if r.get("success")),
            "results": results,
            "report_path": report,
        }
