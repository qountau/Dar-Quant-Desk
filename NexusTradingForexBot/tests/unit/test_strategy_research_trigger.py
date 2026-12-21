"""Part-13 trigger tests: strategy-research dispatch drain inside the existing
ResearchWorker tick seam. The trigger is config-gated, crash-isolated, and
never touches execution surfaces."""

from __future__ import annotations

import json
from pathlib import Path

from nexus_scalp.research.worker import ResearchWorker
from nexus_scalp.strategy_research.trigger import (
    StrategyResearchTrigger,
    attach_strategy_research_trigger,
)

THIRD_PARTY = (
    Path(__file__).resolve().parents[2]
    / "third_party"
    / "strategy_research_v1.0.0"
    / "examples"
    / "sample_strategies"
)

UNIVERSE = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "XAUUSD"]


class _RecordingAgent:
    def __init__(self):
        self.items = []

    def ingest(self, items):
        self.items.extend(items)
        return len(items)


def _config(tmp_path: Path) -> Path:
    configs = tmp_path / "configs"
    configs.mkdir(exist_ok=True)
    p = configs / "strategy_research_config.json"
    p.write_text(json.dumps({"research_universe": UNIVERSE}), encoding="utf-8")
    return p


def _worker_with_hooks() -> ResearchWorker:
    w = ResearchWorker.__new__(ResearchWorker)  # bypass heavy __init__
    w.tick_hooks = []
    w.running = True
    return w


def test_tick_hooks_run_and_swallow_exceptions():
    w = _worker_with_hooks()
    calls = []

    def ok_hook():
        calls.append("ok")

    def bad_hook():
        raise RuntimeError("hook boom")

    w.tick_hooks = [bad_hook, ok_hook]
    w._run_tick_hooks()  # must not raise
    assert calls == ["ok"]


def test_trigger_noop_without_config(tmp_path):
    trig = StrategyResearchTrigger(config_path=tmp_path / "missing.json")
    assert trig() is False
    assert trig.last_result == {"skipped": "config absent"}


def test_attach_idempotent():
    w = _worker_with_hooks()
    t1 = attach_strategy_research_trigger(w, config_path="/nonexistent/x.json")
    t2 = attach_strategy_research_trigger(w, config_path="/nonexistent/x.json")
    assert t1 is not None and t1 is t2
    assert len(w.tick_hooks) == 1


def test_trigger_drains_research_then_blocks_backtest_honestly(tmp_path):
    cfg_path = _config(tmp_path)
    incoming = tmp_path / "data" / "strategy_research" / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    (incoming / "MOM001.json").write_text(
        (THIRD_PARTY / "STRAT-2026-12-21-MOM001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    agent = _RecordingAgent()
    trig = StrategyResearchTrigger(config_path=cfg_path, research_agent_factory=lambda: agent)
    assert trig() is True  # real work: ingest + research dispatch + backtest block
    assert len(agent.items) >= 1  # the agent really consumed the candidate
    res = trig.last_result
    assert res["ingested"] == 1
    assert any("IMPLEMENTATION_READY" in e for e in res["research"][0]["events"])
    assert res["backtest"][0]["events"] == ["BLOCKED_DATA_UNAVAILABLE:MT5_NOT_CONNECTED"]
    # second pass: nothing pending -> no work claimed
    assert trig() is False


def test_trigger_never_raises_into_worker(tmp_path):
    trig = StrategyResearchTrigger(
        config_path=_config(tmp_path),
        research_agent_factory=lambda: (_ for _ in ()).throw(RuntimeError("agent down")),
    )
    assert trig() is False  # swallowed, reported
    assert "error" in trig.last_result
