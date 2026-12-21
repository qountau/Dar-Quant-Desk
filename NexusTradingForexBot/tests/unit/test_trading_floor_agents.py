"""Trading-floor agent tests — deterministic, no network, no torch.

Fixtures below are TEST DATA declared as such (standard fixtures); nothing
here is ever returned by the API as live market data. The tests verify the
honest error paths (MT5_NOT_CONNECTED / NO_DATA / NEWS_NOT_INGESTED), the
mandate sizing math (incl. the verified XAUUSD 0.10-lot reproduction), the
deterministic risk gate, and the daily-learning loop over recorded rows.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from datetime import UTC

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import ErrorCodes
from nexus_scalp.agents.executor_agent import ExecutorAgent
from nexus_scalp.agents.gateway import TradingFloorGateway
from nexus_scalp.agents.learning import daily_review
from nexus_scalp.agents.orchestrator import TradingFloor
from nexus_scalp.agents.research_agent import ResearchAgent
from nexus_scalp.agents.risk_agent import MANDATE, RiskManagerAgent
from nexus_scalp.agents.store import TradingFloorStore


# ---------------------------------------------------------------- fixtures --
# TEST-ONLY deterministic series (marked fixtures; never served as live data).
def _bars(seed: float, n: int = 220):
    out = []
    price = seed
    for i in range(n):
        drift = 0.0006 if i % 40 < 20 else -0.0002
        o = price
        c = price + drift
        h = max(o, c) + 0.0002
        l = min(o, c) - 0.0002
        out.append(
            {"t": 1700000000 + i * 300, "o": o, "h": h, "l": l, "c": c, "v": 100.0 + (i % 7)}
        )
        price = c
    return out


class FakeGateway:
    """Test double exposing the gateway surface over fixture bars."""

    class _St:
        connected = True
        mode = "PAPER"
        source = "PAPER_SIM"
        detail = "fixture gateway"

        def as_dict(self):
            return {
                "connected": True,
                "mode": "PAPER",
                "source": "PAPER_SIM",
                "detail": "fixture gateway",
            }

    status = _St()

    def bars(self, symbol, timeframe="M5", count=250):
        return _bars(1.10 if "EUR" in symbol else 3600.0)[:count]

    def tick(self, symbol):
        return {"bid": 1.1000, "ask": 1.1002}

    def account_snapshot(self):
        return {"equity": 10_000.0, "balance": 10_000.0}

    def positions(self):
        return []

    def require(self):
        return self, None


@pytest.fixture()
def store(tmp_path):
    s = TradingFloorStore(tmp_path / "tf_test.db")
    yield s
    s.close()


# ------------------------------------------------------------------- tests --
def test_gateway_reports_honest_disconnected_on_this_platform(store):
    gw = TradingFloorGateway(store=store)
    st = gw.status
    if sys.platform != "win32":
        assert st.connected is False
        adapter, err = gw.require()
        assert adapter is None
        assert err["ok"] is False
        assert err["error"] == ErrorCodes.MT5_NOT_CONNECTED
    else:  # pragma: no cover - windows CI with terminal
        assert st.mode in ("MT5", "PAPER", "OFFLINE")


def test_mandate_sizing_reproduces_verified_xauusd_example():
    """XAUUSD: 244.3-pip ATR stop, $25 risk -> 0.10 lots floored (engine result)."""
    pip = ta.pip_size("XAUUSD")
    assert pip == 0.01
    contract = ta.contract_size("XAUUSD")
    assert contract == 100.0
    stop_pips = 244.3
    risk_usd = 10_000 * MANDATE["risk_per_trade_pct"] / 100.0
    assert abs(risk_usd - 25.0) < 1e-9
    loss_per_lot = stop_pips * contract * pip
    lots = int(risk_usd / loss_per_lot * 100) / 100.0
    assert lots == 0.10


def test_risk_agent_blocks_bad_setups(store):
    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    risk = RiskManagerAgent(gw, store, research)
    bad = {
        "symbol": "EURUSD",
        "side": "BUY",
        "entry": 1.1000,
        "sl": 1.1090,
        "tp": 1.1005,
    }  # R:R ~0.06 -> REJECT
    res = risk.validate(bad)
    assert res["ok"] is True
    assert res["data"]["verdict"] == "REJECT"
    rules = {r["rule"]: r["verdict"] for r in res["data"]["rules"]}
    assert rules["risk_reward"] == "REJECT"
    # every rule has numeric evidence
    for r in res["data"]["rules"]:
        assert "evidence" in r


def test_risk_agent_passes_sane_setup_with_sizing(store):
    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    risk = RiskManagerAgent(gw, store, research)
    ok_setup = {
        "symbol": "EURUSD",
        "side": "BUY",
        "entry": 1.10000,
        "sl": 1.09980,
        "tp": 1.10045,
    }  # 20-pip risk, 45-pip target -> RR 2.25
    res = risk.validate(ok_setup)
    data = res["data"]
    # critical rules NOT_VERIFIED (news not ingested / no equity rows) -> must BLOCK
    assert data["verdict"] == "BLOCKED_PENDING_VERIFICATION"
    assert "news_blackout" in data["notes"]["unverified_critical"]
    over = risk.validate(ok_setup, owner_override=True)["data"]
    assert over["verdict"] == "PASS_WITH_UNVERIFIED"
    assert over["notes"]["owner_override"] is True
    sizing = data["sizing"]
    # 0.25% of 10k = $25; 20-pip stop; pip value $1 -> 1.25 lots risk-cap
    # leverage cap: 2x*10k/100k = 0.20 lots -> min rule binds at 0.20
    assert sizing["stop_pips"] == 20.0
    assert sizing["lots"] == 0.20
    assert sizing["risk_usd"] == 25.0


def test_news_not_ingested_is_explicit(store):
    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    res = research.context()
    assert res["ok"] is False
    assert res["error"] == ErrorCodes.NEWS_NOT_INGESTED


def test_research_ingest_and_context_roundtrip(store):
    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    n = research.ingest(
        [
            {
                "headline": "CPI print",
                "impact": "HIGH",
                "sentiment": -0.4,
                "source_url": "https://example.invalid/cpi",
            }
        ]
    )
    assert n == 1
    res = research.context()
    assert res["ok"] is True
    assert res["data"]["summary"]["high_impact_blackout"] is True
    assert res["source"] == "DB_RECORDED"


def test_executor_rejects_unapproved(store):
    gw = FakeGateway()
    ex = ExecutorAgent(gw, store)
    res = ex.execute({"symbol": "EURUSD", "side": "BUY", "entry": 1.1}, decision_id=None)
    assert res["ok"] is False
    assert res["error"] == ErrorCodes.NOT_APPROVED
    rows = store.query("SELECT * FROM tf_orders")
    assert rows and rows[0]["status"] == "REJECTED"


def test_daily_review_on_empty_db_is_honest(store):
    out = daily_review(store)
    assert out["metrics"]["trades_closed"] == 0
    assert out["metrics"]["win_rate_pct"] is None  # never invented
    assert out["metrics"]["profit_factor"] is None
    assert out["lessons_created"] >= 1
    # summary from DB, not static files
    floor_sum = TradingFloor.__new__(TradingFloor)
    floor_sum.store = store
    from nexus_scalp.agents.monitor_agent import MonitorPortfolioAgent

    mon = MonitorPortfolioAgent(FakeGateway(), store)
    ls = mon.learning_summary()
    assert ls["ok"] is True
    assert ls["data"]["last_review"] is not None


def test_portfolio_summary_no_data_error(store):
    from nexus_scalp.agents.monitor_agent import MonitorPortfolioAgent

    mon = MonitorPortfolioAgent(FakeGateway(), store)
    res = mon.portfolio_summary()
    assert res["ok"] is False
    assert res["error"] == ErrorCodes.NO_DATA


def test_router_module_imports_and_registers():
    from fastapi import FastAPI

    from nexus_scalp.web.agents_router import install_agents_router

    app = FastAPI()
    install_agents_router(app)
    paths = set(app.openapi().get("paths", {}))
    for p in (
        "/api/agents/scanner/opportunities",
        "/api/agents/analyst/setups",
        "/api/agents/research/context",
        "/api/agents/risk/checks",
        "/api/agents/risk/validate",
        "/api/agents/executor/orders",
        "/api/agents/executor/fills",
        "/api/agents/learning/summary",
        "/api/agents/portfolio/summary",
    ):
        assert p in paths, p


def test_paper_adapter_multi_pair_isolation():
    """BUGFIX regression: each symbol keeps its own price scale (no shared walk,
    no negative closes, mandate pairs present)."""
    from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter

    a = PaperMT5Adapter()
    scales = {
        "EURUSD": (0.5, 2.0),
        "GBPUSD": (0.5, 2.0),
        "USDJPY": (50, 300),
        "USDCAD": (0.8, 2.5),
        "USDCHF": (0.5, 1.5),
        "AUDUSD": (0.3, 1.2),
        "XAUUSD": (500, 9000),
    }
    for sym, (lo, hi) in scales.items():
        bars = a.get_rate_history(sym, "M5", 60)
        assert bars, sym
        last = bars[-1].close
        assert lo <= last <= hi, (sym, last)
    # interleaved ticks must not cross-contaminate scales
    for _ in range(3):
        t_jpy = a.get_last_tick("USDJPY")
        t_xau = a.get_last_tick("XAUUSD")
        assert 50 < t_jpy.bid < 300
        assert 500 < t_xau.bid < 9000


def test_execution_mode_gates(store):
    """LIVE arming is mandate-gated: confirm phrase + fingerprint + runtime flag."""
    from nexus_scalp.agents import execution_mode as em
    from nexus_scalp.agents.monitor_agent import MonitorPortfolioAgent

    gw = FakeGateway()  # paper-mode gateway (mode PAPER)
    mon = MonitorPortfolioAgent(gw, store)
    # PAPER switch always works
    r = em.set_mode(store, gw, mon, "PAPER")
    assert r["ok"] is True and r["data"]["mode"] == "PAPER"
    # MT5_DEMO on a non-MT5 gateway must be refused honestly
    r = em.set_mode(store, gw, mon, "MT5_DEMO")
    assert r["ok"] is False and r["error"] == ErrorCodes.MT5_NOT_CONNECTED
    # LIVE without confirm phrase refused
    r = em.set_mode(store, gw, mon, "LIVE", confirm_phrase="yes")
    assert r["ok"] is False


def test_backtest_lab_on_real_bars(store):
    from nexus_scalp.agents.backtest import run_backtest

    gw = FakeGateway()
    r = run_backtest(gw, "EURUSD", "F7_BREAKOUT_RETEST", "M5", 220, store=store)
    assert r["ok"] is True
    assert r["verdict"] in ("REVIEWABLE_EDGE", "NOT_PROMOTABLE")
    assert r["train"]["trades"] + r["oos"]["trades"] == r["full"]["trades"]
    assert r["cost"]["class"] == "ASSUMPTION"  # honest cost label
    # verdict gate honesty: OOS < 30 trades can never be REVIEWABLE_EDGE
    if r["oos"]["trades"] < 30:
        assert r["verdict"] == "NOT_PROMOTABLE"
    rows = store.query("SELECT * FROM tf_backtests")
    assert rows and rows[0]["symbol"] == "EURUSD"


def test_backtest_refuses_without_bars():
    from nexus_scalp.agents.backtest import run_backtest

    class Down(FakeGateway):
        class _St2:
            connected = False
            mode = "OFFLINE"
            source = None
            detail = "down"

            def as_dict(self):
                return {"connected": False, "mode": "OFFLINE", "source": None, "detail": "down"}

        status = _St2()

    r = run_backtest(Down(), "EURUSD")
    assert r["ok"] is False and r["error"] == ErrorCodes.MT5_NOT_CONNECTED


# ---- audit-fix coverage (2026-12-21 deep audit) ------------------------------


def test_engine_news_ingest_and_blackout_window(store, tmp_path):
    """ingest_from_engine reads REAL engine rows; old HIGH items stop blocking."""
    import sqlite3
    from datetime import datetime, timedelta, timezone

    from nexus_scalp.agents.research_agent import ResearchAgent

    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    db = tmp_path / "news.db"
    conn = sqlite3.connect(db)
    conn.execute("""CREATE TABLE calendar_events (event_id TEXT PRIMARY KEY,
        event_type TEXT DEFAULT '', title TEXT NOT NULL, country TEXT NOT NULL,
        scheduled_at TEXT NOT NULL, importance TEXT NOT NULL, source TEXT NOT NULL,
        source_url TEXT DEFAULT '', retrieved_at TEXT NOT NULL,
        timezone TEXT DEFAULT 'UTC', status TEXT NOT NULL, actual TEXT DEFAULT '',
        forecast TEXT DEFAULT '', previous TEXT DEFAULT '',
        model_version TEXT DEFAULT 'x')""")
    now = datetime.now(UTC)

    def iso(dt):
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    conn.execute(
        "INSERT INTO calendar_events VALUES ('e1','','US CPI','US',?,"
        "'HIGH','fed','https://real.invalid/cpi',?,'UTC','done','3.2',"
        "'3.0','3.1','x')",
        (iso(now), iso(now)),
    )
    conn.execute(
        "INSERT INTO calendar_events VALUES ('e2','','Old event','US',?,"
        "'HIGH','fed','','','UTC','done','','','','x')",
        (iso(now - timedelta(hours=48)),),
    )
    conn.commit()
    conn.close()
    assert research.ingest_from_engine(db) == 2
    assert research.blackout_active() is True  # fresh HIGH blocks
    store.execute(
        "UPDATE tf_research SET ts_utc=? WHERE headline='US CPI'", (iso(now - timedelta(hours=48)),)
    )
    assert research.blackout_active() is False  # 48h-old HIGH never blocks forever
    res = research.context()
    assert res["ok"] is True
    assert res["data"]["summary"]["high_impact_blackout"] is False
    assert res["data"]["summary"]["blackout_window"]["news_hours"] == 24
    # no engine db -> honest zero, never fabricated rows
    assert research.ingest_from_engine(tmp_path / "absent.db") == 0


def test_critical_not_verified_blocks_execution(store):
    """Any critical rule NOT_VERIFIED -> BLOCKED_PENDING_VERIFICATION; the
    executor gate refuses everything except plain PASS or logged override."""
    from nexus_scalp.agents.executor_agent import ExecutorAgent
    from nexus_scalp.agents.research_agent import ResearchAgent
    from nexus_scalp.agents.risk_agent import RiskManagerAgent

    gw = FakeGateway()
    research = ResearchAgent(gw, store)
    risk = RiskManagerAgent(gw, store, research)
    setup = {"symbol": "EURUSD", "side": "BUY", "entry": 1.10000, "sl": 1.09980, "tp": 1.10045}
    d = risk.validate(setup)["data"]
    assert d["verdict"] == "BLOCKED_PENDING_VERIFICATION"
    assert set(d["notes"]["unverified_critical"]) >= {"news_blackout"}
    # executor must refuse a BLOCKED decision
    ex = ExecutorAgent(gw, store)
    res = ex.execute(
        {"symbol": "EURUSD", "side": "BUY", "entry": 1.10000, "sizing": {"lots": 0.01}},
        decision_id=d["decision_id"],
    )
    assert res["ok"] is False
    # owner override is explicit + logged, and unlocks only with the flag
    d2 = risk.validate(setup, owner_override=True)["data"]
    assert d2["verdict"] == "PASS_WITH_UNVERIFIED"
    assert d2["notes"]["owner_override"] is True
    ev = store.query("SELECT * FROM tf_events WHERE action='owner_override'")
    assert len(ev) == 1


def test_monitor_reconcile_and_exposure_math(store):
    """tf_fills -> tf_positions reconciliation; exposure = SL risk USD / equity."""
    from nexus_scalp.agents.contracts import now_iso
    from nexus_scalp.agents.monitor_agent import MonitorPortfolioAgent

    gw = FakeGateway()
    mon = MonitorPortfolioAgent(gw, store)
    for i in (1, 2):
        store.execute(
            "INSERT INTO tf_fills(ts_utc, order_id, ticket, symbol, side, volume,"
            " price, sl, tp, status, source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                now_iso(),
                i,
                f"T{i}",
                "EURUSD",
                "BUY",
                0.01,
                1.10000,
                1.09700,
                1.10400,
                "OPEN",
                "PAPER_SIM",
            ),
        )  # 30-pip SL, wide TP (cannot hit)
    rec = mon.reconcile()
    assert rec["open_positions"] == 2
    n_pos = store.query("SELECT COUNT(*) AS n FROM tf_positions WHERE status='OPEN'")[0]["n"]
    assert n_pos == 2
    d = mon.portfolio_summary()["data"]
    assert d["open_fills"] == d["open_positions"] == 2
    # 2 x (0.00300 x 100000 x 0.01) = 6.00 USD total SL risk
    assert d["exposure_open_risk_usd"] == 6.0
    equity = gw.account_snapshot()["equity"]
    assert abs(d["exposure_open_risk_pct"] - 6.0 / equity * 100.0) < 1e-6
    assert d["positions_missing_sl"] == 0
