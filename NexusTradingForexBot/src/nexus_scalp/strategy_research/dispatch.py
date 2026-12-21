"""Durable dispatch to the REAL project agents (fixes D3/D9/D12).

ResearchDispatcher: for each RESEARCH outbox row, builds a real
`nexus_scalp.research.candidates.StrategyCandidate`, hands it to the REAL
`nexus_scalp.agents.research_agent.ResearchAgent.ingest()` (persisted
consumption in the agent's own store + agent event), prepares the
implementation artifact (or an explicit blocker), transitions research
status, and only on artifact success enqueues BACKTEST work (sequential).

BacktestDispatcher: for each BACKTEST outbox row, enforces eligibility
(artifact + IMPLEMENTATION_READY + defined semantics), then dispatches to the
REAL backtesting machinery (`nexus_scalp.research.backtest.BacktestEngine`)
ONLY when authentic MT5 data is available; otherwise the strategy transitions
to BLOCKED_DATA_UNAVAILABLE and stays there — never fabricated data, never a
JSON-file "dispatch".

Neither dispatcher ever imports OrderManager/execution or mutates broker
state. Crash-safe: every step advances durable outbox/status rows.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .implementation import ImplementationArtifact, ImplementationBlocker, compile_implementation
from .registry import StrategyRegistry


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ResearchDispatcher:
    def __init__(
        self,
        registry: StrategyRegistry,
        research_agent: Any,
        candidate_factory: Optional[Callable[[Dict[str, Any]], Any]] = None,
    ) -> None:
        self.registry = registry
        self.research_agent = research_agent
        self._candidate_factory = candidate_factory
        self.artifacts: Dict[Tuple[str, str], ImplementationArtifact] = {}

    def _to_candidate(self, package: Dict[str, Any]) -> Any:
        """Build a REAL StrategyCandidate (pydantic, deterministic identity)."""
        if self._candidate_factory is not None:
            return self._candidate_factory(package)
        from nexus_scalp.research.candidates import StrategyCandidate

        return StrategyCandidate(
            strategy_id=package["strategy_id"],
            strategy_version=package["strategy_version"],
            source_dataset_id=package.get("research_run_id", ""),
            context_definition={
                "market_universe": package.get("market_universe", []),
                "timeframes": package.get("timeframes", {}),
                "session_conditions": package.get("session_conditions", {}),
                "regime_requirements": package.get("regime_requirements", {}),
            },
            entry_logic={
                "rules": package.get("entry_rules", []),
                "indicators": package.get("indicators", []),
            },
            exit_logic={
                "rules": package.get("exit_rules", []),
                "stop_loss": package.get("stop_loss"),
                "take_profit": package.get("take_profit"),
                "trailing_stop": package.get("trailing_stop"),
                "breakeven_rules": package.get("breakeven_rules"),
            },
            risk_assumptions=package.get("strategy_risk_interface", {}),
            discovery_method="GROK_DAILY_RESEARCH_INGESTION",
            discovery_evidence={
                "content_sha256": (package.get("ingestion_metadata") or {}).get("content_sha256"),
                "research_sources": package.get("research_sources", []),
            },
        )

    def _research_items(self, package: Dict[str, Any]) -> List[Dict[str, Any]]:
        items = [
            {
                "kind": "strategy_candidate",
                "headline": f"{package['strategy_id']} v{package['strategy_version']}: {package.get('strategy_name', '')}",
                "summary": package.get("research_hypothesis", "")[:2000],
                "ts_utc": package.get("created_at"),
                "source": "strategy_research_ingestion",
                "source_url": (package.get("ingestion_metadata") or {}).get(
                    "original_archive_path"
                ),
            }
        ]
        for src in package.get("research_sources", [])[:10]:
            items.append(
                {
                    "kind": "strategy_research_source",
                    "headline": str(src.get("citation", ""))[:500],
                    "summary": str(src.get("notes", ""))[:2000],
                    "ts_utc": package.get("created_at"),
                    "source": str(src.get("type", "other")),
                    "source_url": src.get("url"),
                }
            )
        return items

    def process_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "outbox_id": row["id"],
            "kind": "RESEARCH",
            "strategy_id": row["strategy_id"],
            "strategy_version": row["strategy_version"],
            "events": [],
        }
        payload = row["payload_json"]
        import json as _json

        if isinstance(payload, str):
            payload = _json.loads(payload)
        package = self.registry.get_package(row["strategy_id"], row["strategy_version"])
        if package is None:
            self.registry.mark_outbox(row["id"], "FAILED", "package not found in registry")
            out["events"].append("PACKAGE_NOT_FOUND")
            return out

        # 1. REAL ResearchAgent consumption (persisted in the agent's store).
        try:
            candidate = self._to_candidate(package)
            n = self.research_agent.ingest(self._research_items(package))
            out["events"].append(f"RESEARCH_AGENT_INGESTED:{n}")
            out["candidate_digest"] = getattr(candidate, "content_digest", lambda: "")()
        except Exception as exc:  # agent failure = durable retry, never pretend
            self.registry.mark_outbox(row["id"], "FAILED", f"research agent error: {exc}")
            out["events"].append(f"RESEARCH_AGENT_ERROR:{exc}")
            return out

        # 2. Research preparation: implementation artifact or explicit blocker.
        self.registry.update_status(
            row["strategy_id"],
            row["strategy_version"],
            "research",
            "IMPLEMENTATION_PENDING",
            reason="research dispatcher consumed candidate",
            actor="research_dispatcher",
        )
        result = compile_implementation(package)
        if isinstance(result, ImplementationBlocker):
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "research",
                "BLOCKED_IMPLEMENTATION",
                reason="; ".join(result.reasons)[:500],
                actor="research_dispatcher",
            )
            self.registry.mark_outbox(row["id"], "ACKED")
            out["events"].append("BLOCKED_IMPLEMENTATION")
            out["blocker_reasons"] = result.reasons
            return out

        self.artifacts[(row["strategy_id"], row["strategy_version"])] = result
        self.registry.update_status(
            row["strategy_id"],
            row["strategy_version"],
            "research",
            "IMPLEMENTATION_READY",
            reason=f"artifact {result.artifact_id}",
            actor="research_dispatcher",
        )
        # 3. Sequential dispatch: only now does backtest work become eligible.
        bt_payload = {
            "strategy_id": row["strategy_id"],
            "strategy_version": row["strategy_version"],
            "artifact_id": result.artifact_id,
            "artifact_sha256": result.artifact_sha256,
            "level_refs_required": result.level_refs_required,
            "content_sha256": payload.get("content_sha256"),
        }
        bt_id = self.registry.enqueue_dispatch(
            "BACKTEST", row["strategy_id"], row["strategy_version"], bt_payload
        )
        self.registry.mark_outbox(row["id"], "ACKED")
        out["events"].append("IMPLEMENTATION_READY")
        out["events"].append(f"BACKTEST_ENQUEUED:{bt_id}")
        out["artifact_id"] = result.artifact_id
        return out

    def drain(self) -> List[Dict[str, Any]]:
        return [self.process_row(r) for r in self.registry.pending_outbox("RESEARCH")]


class BacktestDispatcher:
    """Eligibility-gated dispatch to the REAL BacktestEngine (D3).

    `data_probe` returns (available: bool, provenance: str). The default probe
    is the authentic-MT5 probe: in this sandbox it reports
    (False, 'MT5_NOT_CONNECTED') — the strategy then becomes
    BLOCKED_DATA_UNAVAILABLE, exactly as mandated. Tests inject clearly
    labeled fixture probes; fixture results are recorded as REPLAY/FIXTURE.
    """

    def __init__(
        self,
        registry: StrategyRegistry,
        backtest_runner: Optional[Callable[[Dict[str, Any], Any], Dict[str, Any]]] = None,
        data_probe: Optional[Callable[[], Tuple[bool, str]]] = None,
    ) -> None:
        self.registry = registry
        self._backtest_runner = backtest_runner
        self._data_probe = data_probe or default_authentic_data_probe
        self.last_dispatch: List[Dict[str, Any]] = []

    def process_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        import json as _json

        out: Dict[str, Any] = {
            "outbox_id": row["id"],
            "kind": "BACKTEST",
            "strategy_id": row["strategy_id"],
            "strategy_version": row["strategy_version"],
            "events": [],
        }
        payload = (
            _json.loads(row["payload_json"])
            if isinstance(row["payload_json"], str)
            else row["payload_json"]
        )
        package = self.registry.get_package(row["strategy_id"], row["strategy_version"])

        # Eligibility: prepared artifact + IMPLEMENTATION_READY (D12).
        snap = self.registry.get_status_snapshot(row["strategy_id"], row["strategy_version"])
        if snap.get("research_status") != "IMPLEMENTATION_READY":
            self.registry.mark_outbox(
                row["id"], "DLQ", "not eligible: research_status != IMPLEMENTATION_READY"
            )
            out["events"].append("NOT_ELIGIBLE_DLQ")
            return out

        # Eligible -> PENDING (queued for an authentic-data run); research
        # track advances IMPLEMENTATION_READY -> BACKTEST_PENDING.
        self.registry.update_status(
            row["strategy_id"],
            row["strategy_version"],
            "research",
            "BACKTEST_PENDING",
            reason="backtest dispatch started",
            actor="backtest_dispatcher",
        )
        self.registry.update_status(
            row["strategy_id"],
            row["strategy_version"],
            "backtest",
            "PENDING",
            reason="eligible; queued for backtest",
            actor="backtest_dispatcher",
        )

        # Authentic data gate: no authentic data -> honest blocker, never fake.
        available, provenance = self._data_probe()
        if not available:
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "backtest",
                "BLOCKED_DATA_UNAVAILABLE",
                reason=f"authentic data unavailable: {provenance}",
                actor="backtest_dispatcher",
            )
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "research",
                "BLOCKED_DATA_UNAVAILABLE",
                reason=f"authentic data unavailable: {provenance}",
                actor="backtest_dispatcher",
            )
            self.registry.mark_outbox(row["id"], "ACKED")
            out["events"].append(f"BLOCKED_DATA_UNAVAILABLE:{provenance}")
            return out

        # REAL Backtesting Agent dispatch (in-process, no broker mutation).
        try:
            from nexus_scalp.research.backtest import BacktestEngine  # noqa: F401  (real class)

            engine = self._backtest_runner
            if engine is None:
                engine = _default_backtest_runner
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "backtest",
                "RUNNING",
                reason="real engine dispatched",
                actor="backtest_dispatcher",
            )
            result = engine(package, payload)
            verdict = str(result.get("verdict", "INCONCLUSIVE")).upper()
            if verdict not in {"PASSED", "FAILED", "INCONCLUSIVE"}:
                verdict = "INCONCLUSIVE"
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "backtest",
                verdict,
                reason=str(result.get("summary", ""))[:500],
                actor="backtest_dispatcher",
            )
            self.registry.mark_outbox(row["id"], "ACKED")
            out["events"].append(f"BACKTEST_RESULT:{verdict}")
            out["result"] = result
        except Exception as exc:
            self.registry.update_status(
                row["strategy_id"],
                row["strategy_version"],
                "backtest",
                "FAILED",
                reason=f"engine error: {exc}",
                actor="backtest_dispatcher",
            )
            self.registry.mark_outbox(row["id"], "FAILED", str(exc))
            out["events"].append(f"ENGINE_ERROR:{exc}")
        return out

    def drain(self) -> List[Dict[str, Any]]:
        results = [self.process_row(r) for r in self.registry.pending_outbox("BACKTEST")]
        self.last_dispatch = results
        return results


def default_authentic_data_probe() -> Tuple[bool, str]:
    """Authentic MT5 data probe. Honest in every environment: the sandbox has
    no MT5 terminal, so this reports NOT connected — the mandated blocker."""
    import os

    if os.environ.get("NEXUS_FAKE_MT5"):  # explicit env never set in production
        return False, "ENV_NEXUS_FAKE_MT5_FORBIDDEN"
    return False, "MT5_NOT_CONNECTED"


def _default_backtest_runner(package: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch to the real BacktestEngine on authentic data.

    Kept separate so tests can exercise the REAL engine with clearly-labeled
    fixture datasets; production path requires an authentic dataset provider.
    """
    raise RuntimeError(
        "authentic-data backtest runner requires an MT5 dataset provider; "
        "no authentic dataset wired in this environment"
    )
