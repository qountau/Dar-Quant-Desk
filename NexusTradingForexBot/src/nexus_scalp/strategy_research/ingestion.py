"""Ingestion pipeline v2: claim → archive → validate → fingerprint → dedup →
register → research outbox → complete.

Fixes:
- D2: exact original bytes are archived under their SHA-256 BEFORE parsing;
  handoff/dispatch payloads carry durable refs (content sha + archive path +
  final processed path), never a stale incoming path.
- D10: every rejection writes a durable audit record with a reason code.
- D12: ONLY the research dispatch is enqueued at ingestion. Backtest dispatch
  happens later, strictly after the real Research Agent produces an
  implementation artifact and the strategy reaches IMPLEMENTATION_READY.
"""

from __future__ import annotations

import json
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import ResearchConfig, load_config
from .duplicate_detector import DuplicateDetector
from .fingerprint import StrategyFingerprinter
from .queue_manager import QueueManager
from .registry import StrategyRegistry
from .schema_validator import SchemaValidator


class IngestionPipeline:
    def __init__(
        self,
        config: ResearchConfig,
        registry: StrategyRegistry | None = None,
    ) -> None:
        self.config = config
        self.queue = QueueManager(
            incoming_dir=config.incoming_dir,
            processed_dir=config.processed_dir,
            rejected_dir=config.rejected_dir,
            claims_dir=config.claims_dir,
            dead_letter_dir=config.dead_letter_dir,
            archive_dir=config.archive_dir,
            lease_seconds=config.lease_seconds,
            max_attempts=config.max_attempts,
        )
        # S12-1 (mandate §4): the broker catalogue is the universe
        # authority when connected; the configured list is the LABELLED
        # fallback (identical behaviour offline, dynamic when connected).
        from .universe import resolve_effective_research_universe

        effective_universe, self.universe_source = resolve_effective_research_universe(
            config.research_universe
        )
        self.effective_universe = effective_universe
        self.validator = SchemaValidator(allowed_universe=effective_universe)
        self.fingerprinter = StrategyFingerprinter()
        self.duplicate_detector = DuplicateDetector(
            self.fingerprinter, near_duplicate_threshold=config.near_duplicate_threshold
        )
        self.registry = registry or StrategyRegistry(config.registry_db)

    @classmethod
    def from_config_file(cls, config_path: Path | str) -> IngestionPipeline:
        return cls(load_config(config_path))

    # ---- single-file processing (on a CLAIMED path) ----

    def _reject(
        self, claim_path: Path, result: dict[str, Any], code: str, reason: str
    ) -> dict[str, Any]:
        result["status"] = code
        result["errors"].append(reason)
        self.registry.log_rejection(
            result.get("strategy_id"),
            result.get("version"),
            code,
            {"file": result.get("file"), "reason": reason},
        )
        result["rejected_path"] = str(self.queue.reject(claim_path, reason, code=code))
        return result

    def process_claimed(self, claim_path: Path, original_name: str) -> dict[str, Any]:
        result: dict[str, Any] = {
            "file": original_name,
            "claim_path": str(claim_path),
            "success": False,
            "strategy_id": None,
            "version": None,
            "fingerprint": None,
            "content_sha256": None,
            "status": None,
            "errors": [],
            "duplicate": None,
            "migration": None,
            "dispatch_outbox_id": None,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        # D2: archive exact original bytes first — durable content identity.
        sha, archive_path = self.queue.archive_original(claim_path)
        result["content_sha256"] = sha
        result["original_archive_path"] = str(archive_path)

        try:
            package = json.loads(claim_path.read_text(encoding="utf-8"))
        except Exception as e:
            return self._reject(claim_path, result, "JSON_LOAD_FAILED", f"JSON load failed: {e}")

        result["strategy_id"] = package.get("strategy_id")
        result["version"] = package.get("strategy_version")

        # Schema (v2) + explicit v1 migration + semantic validation.
        package, migration, is_valid, errors = self.validator.validate_and_migrate(package)
        if migration is not None:
            result["migration"] = migration
        if not is_valid:
            return self._reject(claim_path, result, "SCHEMA_VALIDATION_FAILED", "\n".join(errors))

        fingerprint = self.fingerprinter.fingerprint(package)
        result["fingerprint"] = fingerprint
        package["fingerprint"] = fingerprint

        # Duplicate detection (params-aware).
        existing_fps = self.registry.get_fingerprint_map()
        existing_pkgs = self.registry.get_all_current_packages()
        dup = self.duplicate_detector.check(package, existing_pkgs, existing_fps)
        result["duplicate"] = {
            "is_exact": dup.is_exact_duplicate,
            "is_near": dup.is_near_duplicate,
            "matched_id": dup.matched_strategy_id,
            "matched_version": dup.matched_version,
            "similarity": dup.similarity_score,
            "reason": dup.reason,
        }
        if dup.is_exact_duplicate:
            return self._reject(claim_path, result, "DUPLICATE_REJECTED", dup.reason)
        # Near-duplicates are accepted as candidates with the relationship
        # recorded (owner/research agent decides); the flag travels onward.

        registered = self.registry.register(
            package,
            fingerprint,
            source_path=original_name,  # durable naming: incoming name + sha + archive
            normalized_path=str(archive_path),
            content_sha256=sha,
            initial_status="RESEARCH_CANDIDATE",
        )
        if not registered:
            # Idempotent re-delivery of the same version: complete without
            # re-dispatch (outbox already enqueued on first delivery).
            result["status"] = "RESEARCH_CANDIDATE"
            result["errors"].append("Version already registered (idempotent skip)")
            result["processed_path"] = str(
                self.queue.complete(
                    claim_path, package["strategy_id"], package["strategy_version"], sha
                )
            )
            result["success"] = True
            return result

        # D12: ONLY research dispatch at ingestion. Payload carries durable refs.
        payload = {
            "strategy_id": package["strategy_id"],
            "strategy_version": package["strategy_version"],
            "fingerprint": fingerprint,
            "content_sha256": sha,
            "original_archive_path": str(archive_path),
            "incoming_name": original_name,
            "market_universe": package.get("market_universe", []),
            "timeframes": package.get("timeframes", {}),
            "research_hypothesis": package.get("research_hypothesis"),
            "validation_status": "RESEARCH_CANDIDATE",
            "near_duplicate": result["duplicate"]["is_near"],
        }
        outbox_id = self.registry.enqueue_dispatch(
            "RESEARCH", package["strategy_id"], package["strategy_version"], payload
        )
        result["dispatch_outbox_id"] = outbox_id

        result["processed_path"] = str(
            self.queue.complete(
                claim_path, package["strategy_id"], package["strategy_version"], sha
            )
        )
        result["status"] = "RESEARCH_CANDIDATE"
        result["success"] = True
        return result

    # ---- entry points ----

    def process_file(self, path: Path) -> dict[str, Any]:
        """Claim and process one file (atomically)."""
        claim = self.queue.claim(Path(path), worker_id="ingestion")
        if claim is None:
            return {
                "file": str(path),
                "success": False,
                "status": "CLAIM_LOST",
                "errors": ["file was claimed by another worker or no longer exists"],
                "timestamp": datetime.now(UTC).isoformat(),
            }
        return self.process_claimed(claim, Path(path).name)

    def run_batch(self) -> dict[str, Any]:
        self.queue.reclaim_stale()
        results = []
        for f in self.queue.list_incoming():
            try:
                results.append(self.process_file(f))
            except Exception as e:
                results.append(
                    {
                        "file": str(f),
                        "success": False,
                        "status": "INTERNAL_ERROR",
                        "errors": [str(e), traceback.format_exc()],
                        "timestamp": datetime.now(UTC).isoformat(),
                    }
                )
        return {
            "processed_count": len(results),
            "success_count": sum(1 for r in results if r.get("success")),
            "results": results,
            "queue_health": self.queue.health(),
        }
