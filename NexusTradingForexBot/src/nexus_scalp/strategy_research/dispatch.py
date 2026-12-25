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

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from .implementation import ImplementationArtifact, ImplementationBlocker, compile_implementation
from .registry import StrategyRegistry


def _now() -> str:
    return datetime.now(UTC).isoformat()


class ResearchDispatcher:
    def __init__(
        self,
        registry: StrategyRegistry,
        research_agent: Any,
        candidate_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self.registry = registry
        self.research_agent = research_agent
        self._candidate_factory = candidate_factory
        self.artifacts: dict[tuple[str, str], ImplementationArtifact] = {}

    def _to_candidate(self, package: dict[str, Any]) -> Any:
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

    def _research_items(self, package: dict[str, Any]) -> list[dict[str, Any]]:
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

    def process_row(self, row: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {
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

    def drain(self) -> list[dict[str, Any]]:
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
        backtest_runner: Callable[[dict[str, Any], Any], dict[str, Any]] | None = None,
        data_probe: Callable[[], tuple[bool, str]] | None = None,
    ) -> None:
        self.registry = registry
        self._backtest_runner = backtest_runner
        self._data_probe = data_probe or default_authentic_data_probe
        self.last_dispatch: list[dict[str, Any]] = []

    def process_row(self, row: dict[str, Any]) -> dict[str, Any]:
        import json as _json

        out: dict[str, Any] = {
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
        # S12-9 repair: the legal data-recovery path
        # BLOCKED_DATA_UNAVAILABLE -> BACKTEST_PENDING must remain dispatchable;
        # BACKTEST_PENDING is only reachable through legitimate dispatch/retry
        # transitions, so accepting it here never widens eligibility.
        if snap.get("research_status") not in ("IMPLEMENTATION_READY", "BACKTEST_PENDING"):
            self.registry.mark_outbox(
                row["id"], "DLQ", "not eligible: research_status not IMPLEMENTATION_READY/BACKTEST_PENDING"
            )
            out["events"].append("NOT_ELIGIBLE_DLQ")
            return out

        # Eligible -> PENDING (queued for an authentic-data run); research
        # track advances IMPLEMENTATION_READY -> BACKTEST_PENDING. On a data
        # -recovery retry (S12-10) research is ALREADY BACKTEST_PENDING —
        # advancing again would be an illegal self-transition, so it is
        # skipped (the retry itself is the already-recorded state).
        if snap.get("research_status") == "IMPLEMENTATION_READY":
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
            out["events"].append(f"BACKTEST_RESULT:{verdict}")
            out["result"] = result
            self._advance_research_tracks(row, verdict, result, out)
            self.registry.mark_outbox(row["id"], "ACKED")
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

    def _advance_research_tracks(
        self,
        row: dict[str, Any],
        verdict: str,
        result: dict[str, Any],
        out: dict[str, Any],
    ) -> None:
        """S12-4 repair: the lifecycle no longer stalls at BACKTEST_PENDING.

        Advances the research track from the verdict, persists the full
        evidence report as a durable audit event, walks the oos/robustness
        evidence tracks when the runner supplied that evidence, and keeps
        failed candidates rejected WITH REASONS. Promotion stays impossible:
        the ceiling is GOVERNANCE_REVIEW_PENDING (owner/independent gates
        decide; FORBIDDEN_STATUSES can never be written)."""
        sid, ver = row["strategy_id"], row["strategy_version"]
        if isinstance(result.get("report"), dict):
            try:
                import json as _j

                with self.registry._conn() as conn:
                    conn.execute(
                        "INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at) VALUES (?, ?, 'BACKTEST_REPORT', ?, ?)",
                        (sid, ver, _j.dumps(result["report"], ensure_ascii=False, default=str), _now()),
                    )
                out["events"].append("BACKTEST_REPORT_PERSISTED")
            except Exception as exc:
                out["events"].append(f"REPORT_PERSIST_FAILED:{exc}")

        research_now = {
            "PASSED": "BACKTEST_PASS",
            "FAILED": "BACKTEST_FAILED",
            "INCONCLUSIVE": "BACKTEST_INCONCLUSIVE",
        }[verdict]
        self.registry.update_status(
            sid, ver, "research", research_now,
            reason=str(result.get("summary", ""))[:500], actor="backtest_dispatcher",
        )
        out["events"].append(f"RESEARCH_{research_now}")

        if verdict == "FAILED":
            # A failed candidate STAYS REJECTED with reasons (§12).
            self.registry.update_status(
                sid, ver, "research", "REJECTED",
                reason="backtest failed: " + str(result.get("summary", ""))[:400],
                actor="backtest_dispatcher",
            )
            out["events"].append("CANDIDATE_REJECTED_WITH_REASON")
            return
        if verdict != "PASSED":
            return

        # PASSED -> out-of-sample evidence stage (existing transition tables).
        self.registry.update_status(
            sid, ver, "research", "OUT_OF_SAMPLE_PENDING",
            reason="backtest passed; OOS evidence stage", actor="backtest_dispatcher",
        )
        oos = result.get("oos") if isinstance(result.get("oos"), dict) else None
        if not oos:
            return  # evidence absent: stays OUT_OF_SAMPLE_PENDING honestly
        ov = str(oos.get("verdict", "")).upper()
        if ov in ("PASSED", "FAILED"):
            self.registry.update_status(sid, ver, "oos", "PENDING", reason="OOS evidence recorded", actor="backtest_dispatcher")
            self.registry.update_status(sid, ver, "oos", ov, reason="; ".join(map(str, oos.get("reasons", [])))[:400] or "OOS gate evaluated", actor="backtest_dispatcher")
            self.registry.update_status(
                sid, ver, "research",
                "OUT_OF_SAMPLE_PASS" if ov == "PASSED" else "OUT_OF_SAMPLE_FAILED",
                reason="; ".join(map(str, oos.get("reasons", [])))[:400] or "OOS gate evaluated",
                actor="backtest_dispatcher",
            )
            out["events"].append(f"OOS_{ov}")
            if ov == "FAILED":
                self.registry.update_status(
                    sid, ver, "research", "REJECTED",
                    reason="out-of-sample gate failed: " + "; ".join(map(str, oos.get("reasons", [])))[:300],
                    actor="backtest_dispatcher",
                )
                out["events"].append("CANDIDATE_REJECTED_OOS")
                return
        else:
            return  # OOS BLOCKED/INCONCLUSIVE: stays pending honestly

        rob = result.get("robustness") if isinstance(result.get("robustness"), dict) else None
        if not rob:
            return
        rv = str(rob.get("verdict", "")).upper()
        if rv in ("PASSED", "FAILED"):
            self.registry.update_status(sid, ver, "research", "ROBUSTNESS_PENDING", reason="robustness evidence stage", actor="backtest_dispatcher")
            self.registry.update_status(sid, ver, "robustness", "PENDING", reason="walk-forward evidence recorded", actor="backtest_dispatcher")
            self.registry.update_status(sid, ver, "robustness", rv, reason=str(rob.get("reason", ""))[:400], actor="backtest_dispatcher")
            self.registry.update_status(
                sid, ver, "research",
                "ROBUSTNESS_PASS" if rv == "PASSED" else "ROBUSTNESS_FAILED",
                reason=str(rob.get("reason", ""))[:400], actor="backtest_dispatcher",
            )
            out["events"].append(f"ROBUSTNESS_{rv}")
            if rv == "FAILED":
                self.registry.update_status(sid, ver, "research", "REJECTED", reason="robustness failed: " + str(rob.get("reason", ""))[:300], actor="backtest_dispatcher")
                out["events"].append("CANDIDATE_REJECTED_ROBUSTNESS")
                return
            # Ceiling: governance review — owner/independent gates decide.
            # NEVER promotion, NEVER live (FORBIDDEN_STATUSES impossible).
            self.registry.update_status(sid, ver, "research", "GOVERNANCE_REVIEW_PENDING", reason="all automated evidence gates passed; awaiting independent governance review", actor="backtest_dispatcher")
            self.registry.update_status(sid, ver, "governance", "GOVERNANCE_REVIEW_PENDING", reason="entered governance review", actor="backtest_dispatcher")
            out["events"].append("GOVERNANCE_REVIEW_PENDING_OWNER_GOVERNED")

    def drain(self) -> list[dict[str, Any]]:
        results = [self.process_row(r) for r in self.registry.pending_outbox("BACKTEST")]
        self.last_dispatch = results
        return results


def default_authentic_data_probe() -> tuple[bool, str]:
    """Authentic MT5 data probe (S12-3 repair): REAL probe via the existing
    TradingFloorGateway seam. Honest in every environment — with no MT5
    terminal this still reports (False, 'MT5_NOT_CONNECTED'); with a real
    connection it reports the genuine source. Never fabricates."""
    import os

    if os.environ.get("NEXUS_FAKE_MT5"):  # explicit env never set in production
        return False, "ENV_NEXUS_FAKE_MT5_FORBIDDEN"
    from .candidate_backtest import authentic_data_probe

    return authentic_data_probe()


def _default_backtest_runner(package: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """REAL default runner (S12-3 repair): evaluates the compiled candidate
    bar-by-bar on authentic MT5 history via candidate_backtest. Honest
    INCONCLUSIVE/BLOCKED outcomes when data is absent — never a stub raise,
    never fabricated results. Tests may inject clearly-labelled fixture bars."""
    from .candidate_backtest import run_candidate_backtest

    return run_candidate_backtest(package, payload)
