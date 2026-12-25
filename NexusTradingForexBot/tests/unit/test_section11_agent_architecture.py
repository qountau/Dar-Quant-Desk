"""SECTION 11 — agent architecture/orchestration/communication pins.

Isolated fixture units (fake gateways/stores/in-memory SQLite, labelled mock
transport) — NO real broker, NO real xAI API call, NO orders. Pins S11-1
(Grok research agent), S11-2 (agent-operations truth + gated cadence) and
the C3 attack battery (dead agents, duplicates, timeouts, permission
escalation, restart, stale messages, load).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from nexus_scalp.agents.store import TradingFloorStore
from nexus_scalp.strategy_research.grok_agent import (
    PROPOSAL_STATUS,
    GrokStrategyResearchAgent,
)
from nexus_scalp.strategy_research.queue_manager import QueueManager


def grok_cfg(model="grok-4.7-test", enabled=True, base="https://api.example.test/v1"):
    from nexus_scalp.configuration.config import GrokConfig

    return GrokConfig(
        api_base_url=base,
        responses_path="/responses",
        model=model,
        api_key_source="env:XAI_API_KEY",
        enabled=enabled,
    )


def valid_proposal(sid="HYP-1"):
    """A complete, machine-convertible Grok proposal (S12-7 lifecycle)."""
    return {
        "strategy_id": sid,
        "title": "EMA pullback momentum",
        "intended_assets": ["EURUSD"],
        "intended_regimes": ["trending"],
        "timeframes": {"entry": ["M5"], "context": ["M15"]},
        "indicators": [
            {"name": "EMA", "params": {"period": 8}, "timeframe": "M5"},
            {"name": "EMA", "params": {"period": 21}, "timeframe": "M5"},
        ],
        "entry_rules": [
            {"id": "cross_up", "operator": "crosses_above", "left": "EMA_8_M5",
             "right": "EMA_21_M5", "evaluation": "candle_close", "params": {"side": "BUY"}},
        ],
        "exit_rules": [
            {"id": "cross_dn", "operator": "crosses_below", "left": "EMA_8_M5",
             "right": "EMA_21_M5", "evaluation": "candle_close"},
        ],
        "stop_loss": {"type": "atr_multiple", "value": 1.0, "atr_period": 14},
        "take_profit": {"type": "risk_reward", "value": None, "risk_reward_ratio": 1.8},
        "assumptions": "trend continuation after pullback",
    }


def ok_transport(calls: list, proposals=None, key_check=None):
    """LABELLED MOCK transport — unit tests only, never live-API evidence."""
    props = proposals if proposals is not None else [valid_proposal("HYP-1")]

    def _t(url, headers, body, timeout):
        calls.append({"url": url, "headers": headers, "body": body})
        if key_check is not None:
            key_check.append(headers.get("Authorization"))
        return {
            "status": 200,
            "body": {
                "id": "resp_123",
                "model": "grok-4.7-test-0309",
                "created_at": 1773775156,
                "output": [
                    {
                        "content": [
                            {"type": "output_text", "text": json.dumps({"proposals": props})}
                        ]
                    }
                ],
            },
        }

    return _t


class TestS111GrokResearchAgent:
    def test_blocked_without_model_never_calls_transport(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "sk-test")
        calls: list = []
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(model=""), transport=ok_transport(calls),
            journal_path=tmp_path / "j.jsonl",
        )
        out = agent.run_once({})
        assert out["ok"] is False and out["error"] == "BLOCKED_MISSING_MODEL"
        assert calls == [], "no request may be made without a configured model"

    def test_blocked_without_credential_is_honest(self, tmp_path, monkeypatch):
        monkeypatch.delenv("XAI_API_KEY", raising=False)
        calls: list = []
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), transport=ok_transport(calls),
            journal_path=tmp_path / "j.jsonl",
        )
        out = agent.run_once({})
        assert out["ok"] is False and out["error"] == "BLOCKED_MISSING_CREDENTIAL"
        assert calls == []

    def test_disabled_config_blocks(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "sk-test")
        calls: list = []
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(enabled=False), transport=ok_transport(calls),
            journal_path=tmp_path / "j.jsonl",
        )
        out = agent.run_once({})
        assert out["ok"] is False and out["error"] == "BLOCKED_DISABLED"
        assert calls == []

    def test_configured_request_records_metadata_and_feeds_candidate_lifecycle(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setenv("XAI_API_KEY", "sk-secret-value-42")
        calls: list = []
        q = QueueManager(
            incoming_dir=tmp_path / "in", processed_dir=tmp_path / "pr",
            rejected_dir=tmp_path / "rj", claims_dir=tmp_path / "cl",
            dead_letter_dir=tmp_path / "dl", archive_dir=tmp_path / "ar",
        )
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), queue=q, transport=ok_transport(calls),
            journal_path=tmp_path / "j.jsonl",
        )
        out = agent.run_once({"instruments": ["XAUUSD", "EURUSDm"]})
        assert out["ok"] is True
        meta = out["provider_metadata"]
        assert meta["response_id"] == "resp_123"
        assert meta["model_responded"] == "grok-4.7-test-0309"
        assert out["proposal_status"] == PROPOSAL_STATUS == "UNVERIFIED_HYPOTHESIS"
        # request shape: authenticated POST to {base}{path} — exact URL,
        # no /v1/v1/ doubling (S12-11 regression pin)
        assert calls and calls[0]["url"] == "https://api.example.test/v1/responses"
        assert calls[0]["headers"]["Authorization"] == "Bearer sk-secret-value-42"
        # candidate lifecycle (S12-7 repaired): a VIABLE proposal is
        # machine-converted into a VALID v2 package that lands in the
        # EXISTING queue and passes the REAL schema gate.
        files = list((tmp_path / "in").glob("*.json"))
        assert len(files) == 1
        pkg = json.loads(files[0].read_text())
        assert pkg["schema_version"] == "2.0.0"
        assert "UNVERIFIED_HYPOTHESIS" in json.dumps(pkg["known_limitations"])
        assert any("resp_123" in str(src.get("citation")) for src in pkg["research_sources"])
        from nexus_scalp.strategy_research.schema_validator import SchemaValidator
        from nexus_scalp.strategy_research.config import load_config

        _cfg = load_config("configs/strategy_research_config.json")
        _o, _m, ok_schema, errs = SchemaValidator(
            allowed_universe=_cfg.research_universe
        ).validate_and_migrate(dict(pkg))
        assert ok_schema, f"converted package must pass the REAL schema gate: {errs[:3]}"
        # the credential NEVER appears in the journal or the result payload
        journal = (tmp_path / "j.jsonl").read_text()
        assert "sk-secret-value-42" not in journal
        assert "sk-secret-value-42" not in json.dumps(out)
        # no forbidden promotion status anywhere in the package
        from nexus_scalp.strategy_research.status_manager import FORBIDDEN_STATUSES

        assert pkg["validation_status"] not in FORBIDDEN_STATUSES

    def test_free_text_proposal_is_rejected_with_durable_reasons(self, tmp_path, monkeypatch):
        """S12-7: non-machine proposals never reach the queue — durable
        rejection record with explicit reasons instead."""
        monkeypatch.setenv("XAI_API_KEY", "sk-x")
        calls: list = []
        q = QueueManager(
            incoming_dir=tmp_path / "in", processed_dir=tmp_path / "pr",
            rejected_dir=tmp_path / "rj", claims_dir=tmp_path / "cl",
            dead_letter_dir=tmp_path / "dl", archive_dir=tmp_path / "ar",
        )
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), queue=q,
            transport=ok_transport(calls, proposals=[{"strategy_id": "VIBES", "entry_logic": "x"}]),
            journal_path=tmp_path / "j.jsonl",
        )
        out = agent.run_once({})
        assert out["ok"] is True
        assert list((tmp_path / "in").glob("*.json")) == [], "invalid proposal must NOT queue"
        rej = (out.get("data") or {}).get("rejected_proposals") or []
        assert rej and rej[0]["strategy_id"] == "VIBES" and rej[0]["reasons"]
        assert list((tmp_path / "rj").glob("*proposal_rejected*")), "durable rejection record"

    def test_auth_failure_is_final_never_retried(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "bad")
        calls: list = []

        def _t(url, headers, body, timeout):
            calls.append(1)
            return {"status": 401, "body": {}}

        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), transport=_t, journal_path=tmp_path / "j.jsonl"
        )
        out = agent.run_once({})
        assert out["ok"] is False and "BLOCKED_AUTH" in out["detail"]
        assert len(calls) == 1, "401/403 must never be retried"

    def test_rate_limit_retries_then_succeeds(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "sk-x")
        attempts = {"n": 0}
        inner = ok_transport([])

        def _t(url, headers, body, timeout):
            attempts["n"] += 1
            if attempts["n"] == 1:
                return {"status": 429, "body": {}}
            return inner(url, headers, body, timeout)

        import nexus_scalp.strategy_research.grok_agent as ga

        monkeypatch.setattr(ga, "_BACKOFF_SEC", (0.0, 0.0))
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), transport=_t, journal_path=tmp_path / "j.jsonl"
        )
        out = agent.run_once({}, submit_to_pipeline=False)
        assert out["ok"] is True and attempts["n"] == 2

    def test_timeout_transport_error_is_honest_failure(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "sk-x")
        import nexus_scalp.strategy_research.grok_agent as ga

        monkeypatch.setattr(ga, "_BACKOFF_SEC", (0.0, 0.0))

        def _t(url, headers, body, timeout):
            raise TimeoutError("read timed out")

        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), transport=_t, journal_path=tmp_path / "j.jsonl"
        )
        out = agent.run_once({})
        assert out["ok"] is False and "retries exhausted" in out["detail"]

    def test_agent_has_no_execution_or_risk_authority(self):
        """Permission escalation guard: the Grok agent cannot import execution."""
        import inspect

        import nexus_scalp.strategy_research.grok_agent as ga

        src = inspect.getsource(ga)
        assert "nexus_scalp.execution" not in src
        assert "order_manager" not in src.lower().replace("no order path", "")
        assert "risk_engine" not in src


class TestS112AgentOperationsTruth:
    def test_never_ran_agents_report_honestly(self, tmp_path):
        from nexus_scalp.agents.operations import agent_execution_status

        store = TradingFloorStore(db_path=tmp_path / "tf.db")
        st = agent_execution_status(store)
        assert st["source"] == "DB_RECORDED"
        assert all(v["state"] == "NEVER_RAN" for v in st["agents"].values())

    def test_status_reflects_true_execution_and_failures(self, tmp_path):
        from nexus_scalp.agents.operations import agent_execution_status

        store = TradingFloorStore(db_path=tmp_path / "tf.db")
        store.event("scanner", "scan_all_pairs", "PASS", "7 pairs ranked")
        store.event("analyst", "analyse", "ERROR", "boom")
        st = agent_execution_status(store)
        assert st["agents"]["scanner"]["state"] == "RAN"
        assert st["agents"]["scanner"]["events_24h"] == 1
        assert st["agents"]["analyst"]["state"] == "LAST_RUN_NOT_PASS"
        assert st["agents"]["analyst"]["non_pass_events_24h"] == 1
        assert st["agents"]["executor"]["state"] == "NEVER_RAN"

    def test_stale_run_age_is_surfaced(self, tmp_path):
        from nexus_scalp.agents.operations import agent_execution_status

        store = TradingFloorStore(db_path=tmp_path / "tf.db")
        old = (datetime.now(UTC) - timedelta(hours=5)).isoformat(timespec="seconds")
        store.execute(
            "INSERT INTO tf_events(ts_utc, agent, action, status, detail, payload) "
            "VALUES (?,?,?,?,?,?)",
            (old, "monitor", "record_snapshot", "PASS", "", None),
        )
        st = agent_execution_status(store)
        age = st["agents"]["monitor"]["seconds_since_last_run"]
        assert age is not None and age > 4 * 3600, "staleness must be visible"

    def test_router_exposes_agent_status_route(self):
        from fastapi import FastAPI

        from nexus_scalp.web.agents_router import install_agents_router

        app = FastAPI()
        install_agents_router(app)
        paths = set(app.openapi().get("paths", {}))
        assert "/api/agents/floor/agent-status" in paths

    def test_high_load_journal_stays_queryable(self, tmp_path):
        from nexus_scalp.agents.operations import agent_execution_status

        store = TradingFloorStore(db_path=tmp_path / "tf.db")
        for i in range(200):
            store.event("scanner", "scan", "PASS", f"n={i}")
        st = agent_execution_status(store)
        assert st["agents"]["scanner"]["events_24h"] == 200


class TestS112FloorCadence:
    def _engine(self):
        from nexus_scalp.application.live_engine import LiveEngine

        eng = object.__new__(LiveEngine)
        eng._inflight_workers = set()
        eng._background_tasks = set()
        return eng

    def test_disabled_by_default_is_strict_noop(self, monkeypatch):
        monkeypatch.delenv("NEXUS_TF_AUTO_PASS_MINUTES", raising=False)
        eng = self._engine()
        kicks: list = []
        eng._kick_worker = lambda name, fn: kicks.append(name)
        eng._maybe_kick_floor_pass()
        assert kicks == [], "default must be a strict no-op"

    def test_enabled_cadence_kicks_dry_pass_once_per_interval(self, monkeypatch):
        monkeypatch.setenv("NEXUS_TF_AUTO_PASS_MINUTES", "1")
        eng = self._engine()
        kicks: list = []
        eng._kick_worker = lambda name, fn: kicks.append(name)
        eng._maybe_kick_floor_pass()
        eng._maybe_kick_floor_pass()  # immediately again -> throttled
        assert kicks == ["TF_FLOOR_PASS"]

    def test_dry_pass_never_executes_orders(self):
        """The scheduled pass must be execute=False by construction."""
        import inspect

        from nexus_scalp.application.live_engine import LiveEngine

        src = inspect.getsource(LiveEngine._maybe_kick_floor_pass)
        assert "run_pass(execute=False)" in src


class TestC3OrchestrationAttacks:
    def test_restart_stale_claim_is_reclaimed(self, tmp_path):
        q = QueueManager(
            incoming_dir=tmp_path / "in", processed_dir=tmp_path / "pr",
            rejected_dir=tmp_path / "rj", claims_dir=tmp_path / "cl",
            dead_letter_dir=tmp_path / "dl", archive_dir=tmp_path / "ar",
            lease_seconds=0,
        )
        q.write_package({"strategy_id": "HYP-R"})
        path = q.list_incoming()[0]
        claimed = q.claim(path, worker_id="w1")
        assert claimed is not None
        # simulate crash: claim never completed; lease expires immediately
        reclaimed = q.reclaim_stale()
        assert reclaimed, "a stale claim must be reclaimable after restart"

    def test_duplicate_grok_submissions_are_idempotent_files(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "sk")
        q = QueueManager(
            incoming_dir=tmp_path / "in", processed_dir=tmp_path / "pr",
            rejected_dir=tmp_path / "rj", claims_dir=tmp_path / "cl",
            dead_letter_dir=tmp_path / "dl", archive_dir=tmp_path / "ar",
        )
        calls: list = []
        agent = GrokStrategyResearchAgent(
            config=grok_cfg(), queue=q, transport=ok_transport(calls),
            journal_path=tmp_path / "j.jsonl",
        )
        agent.run_once({})
        agent.run_once({})
        files = list((tmp_path / "in").glob("*.json"))
        assert len(files) == 1, "same strategy_id overwrites, never duplicates tasks"

    def test_grok_output_is_never_an_approved_status(self):
        from nexus_scalp.strategy_research.status_manager import (
            FORBIDDEN_STATUSES,
            RESEARCH_TRANSITIONS,
        )

        assert PROPOSAL_STATUS not in FORBIDDEN_STATUSES
        # the research track's initial transitions never reach live approval
        reachable = set(RESEARCH_TRANSITIONS.get("RESEARCH_CANDIDATE", set()))
        assert not (reachable & FORBIDDEN_STATUSES)
        assert "LIVE" not in reachable and "CHAMPION" not in reachable
