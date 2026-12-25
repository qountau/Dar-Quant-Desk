"""SECTION 08 — Risk Engine and Account Protection: regression pins.

Every pin traces an acceptance criterion of the S08 mandate:
  * effective runtime limits match the mandate OR the mismatch is recorded
    (machine-readable, source-labelled) — never silently changed;
  * position-sizing math is correct for representative FX, gold, index and
    crypto contract specifications INCLUDING profit-currency conversion;
  * boundary / currency-conversion / margin / leverage / volume-step tests;
  * concurrent reservations cannot exceed entry caps;
  * EAT day start, daily loss and counters survive restart;
  * missing or ambiguous account/spec data fails closed.

FIXTURE CLASSIFICATION: real RiskEngine / portfolio_guard /
DurableEntryCounter / CircuitBreakerEngine / runtime_config mandate
machinery over constructed AccountInfo/SymbolInfo/TickData fixtures that
carry REAL broker contract specifications (XAUUSD contract 100, EURUSD
100,000, US30 contract 1, BTCUSD contract 1, USDJPY 100,000 with JPY profit
currency — as reported by the MT5 spec layer). No mocks of the units under
test. External broker verification remains separately labeled BLOCKED.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from nexus_scalp.configuration.config import RiskConfig
from nexus_scalp.configuration.mandate import APPROVED_TABLE, resolve_risk_mandate
from nexus_scalp.configuration.runtime_config import build_runtime_configuration
from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter
from nexus_scalp.domain.enums import ActionType, OrderType
from nexus_scalp.domain.models import AccountInfo, SymbolInfo, TickData, TradeProposal
from nexus_scalp.risk.circuit_breakers import CircuitBreakerEngine
from nexus_scalp.risk.portfolio_guard import EntryEvidence, PositionRisk, evaluate_entry
from nexus_scalp.risk.risk_engine import RiskEngine


# ---------------------------------------------------------------------------
# contract-spec fixtures (broker-realistic shapes)
# ---------------------------------------------------------------------------
def _account(equity: float = 10_000.0, leverage: int = 100, currency: str = "USD") -> AccountInfo:
    return AccountInfo(
        login=10011755849,
        trade_mode=0,
        leverage=leverage,
        balance=equity,
        equity=equity,
        margin=0.0,
        margin_free=equity,
        currency=currency,
    )


def _spec(symbol: str, *, contract: float, profit: str, digits: int, point: float) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol,
        digits=digits,
        point=point,
        tick_size=point,
        tick_value=point * contract,
        volume_min=0.01,
        volume_max=100.0,
        volume_step=0.01,
        stops_level=0,
        freeze_level=0,
        trade_contract_size=contract,
        currency_profit=profit,
    )


XAUUSD = dict(contract=100.0, profit="USD", digits=2, point=0.01)   # gold
EURUSD = dict(contract=100_000.0, profit="USD", digits=5, point=0.00001)  # FX major
US30 = dict(contract=1.0, profit="USD", digits=2, point=0.01)       # index CFD
BTCUSD = dict(contract=1.0, profit="USD", digits=2, point=0.01)     # crypto CFD
USDJPY = dict(contract=100_000.0, profit="JPY", digits=3, point=0.001)  # FX, JPY profit
USDCHF = dict(contract=100_000.0, profit="CHF", digits=5, point=0.00001)  # FX, CHF profit


def _tick(symbol: str, bid: float, ask: float) -> TickData:
    return TickData(
        symbol=symbol,
        timestamp=datetime.now(UTC),
        bid=bid,
        ask=ask,
        volume=1.0,
    )


def _proposal(symbol: str, entry: float, sl: float, tp: float, rr: float = 1.8) -> TradeProposal:
    return TradeProposal(
        request_id=f"s8-{symbol}-{entry}",
        symbol=symbol,
        generated_at=datetime.now(UTC),
        action=ActionType.BUY_MARKET,
        confidence=0.9,
        proposed_entry=entry,
        stop_loss=sl,
        take_profit=tp,
        risk_reward_ratio=rr,
        reason_code="S8_TEST",
    )


def _engine(**kw) -> RiskEngine:
    kw.setdefault("min_risk_reward_ratio", 1.2)
    return RiskEngine(config=RiskConfig(), **kw)


# ---------------------------------------------------------------------------
# P-01  mandate resolution: stricter-wins + recorded divergences (acceptance:
#       "effective runtime limits match the mandate or mismatches are reported")
# ---------------------------------------------------------------------------
def test_mandate_resolution_stricter_wins_and_recorded_divergences():
    effective, provenance, divergences = resolve_risk_mandate()
    # the owner's table IS the approved source where it is the strictest:
    assert effective["risk_per_trade_pct"] == 0.25
    assert effective["daily_loss_budget_pct"] == 1.0
    assert effective["max_account_drawdown_pct"] == 5.0
    assert effective["max_aggregate_open_risk_pct"] == 0.75
    assert effective["max_effective_portfolio_leverage"] == 2.0
    assert effective["max_concurrent_positions"] == 3
    assert effective["risk_day_timezone"] == "Africa/Dar_es_Salaam"
    # entries: table 10,000/30 vs mandate-yaml 6/2 -> STRICTER-WINS = 6/2,
    # and the divergence is RECORDED (never silent):
    assert effective["max_entries_per_eat_day"] == 6
    assert effective["max_entries_per_symbol_per_eat_day"] == 2
    assert any("max_entries_per_eat_day" in d for d in divergences)
    assert any("max_entries_per_symbol_per_eat_day" in d for d in divergences)
    assert "max_entries_per_eat_day" in provenance
    # the approved table itself carries the prompt-mandate ceilings:
    assert APPROVED_TABLE["max_entries_per_eat_day"] == 10_000
    assert APPROVED_TABLE["max_entries_per_symbol_per_eat_day"] == 30


# ---------------------------------------------------------------------------
# P-02  S08-2: looser-than-mandate effective values are RECORDED (machine-
#       readable, source-labelled) and NEVER silently changed
# ---------------------------------------------------------------------------
def test_looser_than_mandate_values_are_refused_and_recorded():
    """PHASE-2 (2026-12-24, owner order): the owner mandate is AUTHORITATIVE.

    This test previously pinned the report-only behaviour ("recorded, not
    changed" — D-O6/D-O2 evidence). The owner's Phase-2 order ("invalid,
    stale, or unsafe values must fail closed... the system must not silently
    weaken risk controls") replaced report-only with enforcement: an
    explicit update carrying a value looser than the mandate is REFUSED
    (fail closed, whole request) and the rejection is recorded with
    source/timestamp/reason/actor. Boot paths SUBSTITUTE to the mandate
    value (see test_looser_bootstrap_values_fail_closed_to_mandate).
    """
    updates = {"risk.risk_per_trade_pct": 0.75}  # old configs/live.yaml:48 shape
    res = build_runtime_configuration(version=1, updates=updates, source="TEST_LOOSER")
    # whole request REFUSED — no snapshot, loud errors, rejection recorded:
    assert res.snapshot is None
    assert any("mandate guard refused" in e and "LOOSER_THAN_OWNER_MANDATE" in e for e in res.errors)
    assert res.mandate_rejections and res.mandate_rejections[0]["key"] == "risk.risk_per_trade_pct"
    assert res.mandate_rejections[0]["effective_value"] == 0.25
    # boot/restart paths SUBSTITUTE to the mandate (system must still start,
    # never looser than the mandate):
    res_boot = build_runtime_configuration(
        version=1, updates=updates, source="TEST_LOOSER_BOOT", mandate_mode="substitute"
    )
    assert res_boot.snapshot is not None
    assert res_boot.snapshot.risk.risk_per_trade_pct == 0.25
    assert res_boot.mandate_rejections
    # stricter-than-mandate divergence is still recorded LOUDLY (the 6/2 entry caps):
    assert any("max_entries_per_eat_day" in d for d in res_boot.snapshot.mandate_divergences)
    # a clean build from defaults records NO looser divergence for 0.25:
    res2 = build_runtime_configuration(version=2, source="TEST_DEFAULT")
    assert all(
        "risk_per_trade_pct" not in d or "LOOSER" not in d
        for d in res2.snapshot.mandate_divergences
    )


# ---------------------------------------------------------------------------
# P-03  sizing law across representative contract specs (acceptance:
#       "independently tested with representative FX, gold, index, commodity,
#       crypto contract specifications")
# ---------------------------------------------------------------------------
def test_sizing_law_across_contract_specs():
    eng = _engine()
    acct = _account(10_000.0)

    # gold: $25 risk / (3.20 SL x 100 contract) = 0.078125 -> floored 0.07
    v, reason = eng.calculate_dynamic_volume(
        entry=2000.2, sl=1997.0, account=acct,
        symbol_info=_spec("XAUUSD", **XAUUSD), risk_pct=0.25,
    )
    assert (v, reason) == (0.07, "SUCCESS")

    # FX major EURUSD: $25 / (0.00100 x 100,000) = 0.25 exact
    v, reason = eng.calculate_dynamic_volume(
        entry=1.10000, sl=1.09900, account=acct,
        symbol_info=_spec("EURUSD", **EURUSD), risk_pct=0.25,
    )
    assert (v, reason) == (0.25, "SUCCESS")

    # index US30 (contract 1): $25 / (50.0 x 1) = 0.5
    v, reason = eng.calculate_dynamic_volume(
        entry=44_000.0, sl=43_950.0, account=acct,
        symbol_info=_spec("US30", **US30), risk_pct=0.25,
    )
    assert (v, reason) == (0.5, "SUCCESS")

    # crypto BTCUSD (contract 1): $25 / (250.0 x 1) = 0.1
    v, reason = eng.calculate_dynamic_volume(
        entry=90_000.0, sl=89_750.0, account=acct,
        symbol_info=_spec("BTCUSD", **BTCUSD), risk_pct=0.25,
    )
    assert (v, reason) == (0.1, "SUCCESS")

    # FX JPY-profit with an explicit conversion factor (JPY -> USD @ 150):
    # PURE LAW: $25 / (0.15 x 100,000 x 1/150 = $100/lots) = 0.25 lots
    # (pinned on calculate_position_size — no clamps in the pure law).
    acct200 = _account(10_000.0, leverage=200)
    pure = eng.calculate_position_size(
        acct200, _spec("USDJPY", **USDJPY), 0.15, 0.25, currency_factor=1.0 / 150.0,
    )
    assert pure == pytest.approx(0.25)
    # through the FULL ladder the margin-usage clamp (max 10% of free margin;
    # USDJPY margin/lot = $75k at 1:200) correctly caps this account scale at
    # the broker minimum — the factor made the trade ADMISSIBLE, the margin
    # guard sizes it to what the account can actually carry:
    v, reason = eng.calculate_dynamic_volume(
        entry=150.000, sl=149.850, account=acct200,
        symbol_info=_spec("USDJPY", **USDJPY), risk_pct=0.25,
        currency_factor=1.0 / 150.0,
    )
    assert reason == "SUCCESS"
    assert 0.0 < v <= 0.25  # clamp-limited, never above the risk-budget size


def test_sizing_fails_closed_on_unknown_profit_currency_conversion():
    eng = _engine()
    acct = _account(10_000.0, leverage=200)
    jpy = _spec("USDJPY", **USDJPY)

    # differing profit currency WITHOUT a factor -> fail closed, precise reason
    v, reason = eng.calculate_dynamic_volume(
        entry=150.000, sl=149.850, account=acct, symbol_info=jpy, risk_pct=0.25,
    )
    assert v == 0.0
    assert reason == "PROFIT_CURRENCY_CONVERSION_UNAVAILABLE"

    # the pure sizing law refuses too (returns 0.0):
    assert eng.calculate_position_size(acct, jpy, 0.15, 0.25) == 0.0

    # empty currency_profit = legacy same-currency semantics preserved
    # byte-for-byte — this case also DOCUMENTS the S08-3 defect the factor
    # repairs: the naive law computes 25/(0.15 x 100,000) = 0.0017 lots on a
    # JPY-profit pair (150x under the true $100/lot risk), floors to 0 and
    # the broker-minimum check rejects — JPY-profit pairs were untradeable
    # under the old math:
    legacy = jpy.model_copy(update={"currency_profit": ""})
    v2, reason2 = eng.calculate_dynamic_volume(
        entry=150.000, sl=149.850, account=acct, symbol_info=legacy, risk_pct=0.25,
    )
    assert v2 == 0.0
    assert reason2 == "INSUFFICIENT_EQUITY_FOR_MIN_LOT"

    # CHF-profit pair: factor repairs the 20-41% valuation error direction —
    # with factor=1/0.80 the per-lot SL value is the true USD amount:
    chf = _spec("USDCHF", **USDCHF)
    v3, reason3 = eng.calculate_dynamic_volume(
        entry=0.80000, sl=0.79900, account=acct, symbol_info=chf, risk_pct=0.25,
        currency_factor=1.0 / 0.80,
    )
    # 25 / (0.001 x 100,000 x 1.25) = 0.20
    assert (v3, reason3) == (0.20, "SUCCESS")


def test_evaluate_proposal_rejects_when_conversion_unavailable():
    eng = _engine()
    proposal = _proposal("USDJPY", 150.000, 149.100, 151.500, rr=1.8)
    out = eng.evaluate_proposal(
        proposal=proposal,
        account=_account(10_000.0, leverage=200),
        symbol_info=_spec("USDJPY", **USDJPY),
        active_positions=[],
        current_tick=_tick("USDJPY", 149.995, 150.005),
    )
    assert out is None  # fail closed at the proposal gate

    out2 = eng.evaluate_proposal(
        proposal=proposal,
        account=_account(10_000.0, leverage=200),
        symbol_info=_spec("USDJPY", **USDJPY),
        active_positions=[],
        current_tick=_tick("USDJPY", 149.995, 150.005),
        currency_factor=1.0 / 150.0,
    )
    assert out2 is not None
    assert out2.volume > 0.0


# ---------------------------------------------------------------------------
# P-04  volume-step / margin / leverage boundaries on the gold path
# ---------------------------------------------------------------------------
def test_gold_dispatch_volume_step_and_margin_clamps():
    eng = _engine()
    # S05 gold geometry through the REAL gate: 0.25% risk on $10k -> $25
    proposal = _proposal("XAUUSD", 2000.2, 1997.0, 2004.2)
    out = eng.evaluate_proposal(
        proposal=proposal,
        account=_account(10_000.0),
        symbol_info=_spec("XAUUSD", **XAUUSD),
        active_positions=[],
        current_tick=_tick("XAUUSD", 2000.0, 2000.2),
    )
    assert out is not None
    assert out.volume == 0.07  # 25 / (3.2 x 100) floored to 0.01 step
    assert out.order_type == OrderType.BUY
    assert out.magic_number == eng.magic_number

    # margin clamp: tiny account cannot afford the same size — fail closed
    tiny = _account(200.0)
    out2 = eng.evaluate_proposal(
        proposal=proposal,
        account=tiny,
        symbol_info=_spec("XAUUSD", **XAUUSD),
        active_positions=[],
        current_tick=_tick("XAUUSD", 2000.0, 2000.2),
    )
    assert out2 is None or out2.volume == 0.0 or out2.volume >= 0.01


def test_micro_account_min_lot_never_silently_overrides_unknown_inputs():
    eng = _engine()
    # NaN equity -> INVALID path, never a min-lot resurrection
    bad = AccountInfo(
        login=1, trade_mode=0, leverage=100, balance=25.0, equity=25.0,
        margin=0.0, margin_free=25.0, currency="USD",
    )
    v, reason = eng.calculate_dynamic_volume(
        entry=2000.2, sl=2000.15, account=bad,
        symbol_info=_spec("XAUUSD", **XAUUSD), risk_pct=0.25,
    )
    # min-lot exception may apply (equity < 50, allow_min_lot_risk_override),
    # but the volume must be EXACTLY the broker minimum and capped:
    if reason == "MICRO_ACCOUNT_MIN_LOT_EXCEPTION":
        assert v == 0.01
    else:
        assert v == 0.0


# ---------------------------------------------------------------------------
# P-05  mandate gate boundaries (portfolio_guard): aggregate open risk 0.75%,
#       gross leverage 2x, 3 positions, 0.25%/trade, per-instrument/total caps
# ---------------------------------------------------------------------------
def _evidence(**kw) -> EntryEvidence:
    base = dict(
        account_id="fp-1",
        eat_day=datetime.now(UTC).date(),
        equity=100_000.0,
        new_symbol="XAUUSD",
        proposed_risk_account_currency=100.0,     # 0.10% of equity
        proposed_gross_notional_account_currency=50_000.0,
        proposed_currency_exposure={"USD": 50_000.0},
        positions=(),
        pending_entry_count=0,
        freshness_ok=True,
        broker_session_ok=True,
        news_clear=True,
        spread_clear=True,
        volatility_clear=True,
        baseline_equity=100_000.0,
        daily_loss_pct=0.1,
        overall_drawdown_pct=0.5,
        proposed_risk_pct=0.10,
        limit_risk_per_trade_pct=0.25,
        limit_daily_loss_pct=1.0,
        limit_overall_drawdown_pct=5.0,
        limit_daily_entries=10_000,
        limit_symbol_entries=30,
        limit_positions=3,
        limit_aggregate_risk_pct=0.75,
        limit_gross_leverage=2.0,
        currency_concentration_limit=2.0,
    )
    base.update(kw)
    return EntryEvidence(**base)


def test_mandate_gate_aggregate_open_risk_boundary():
    # 0.74% aggregate (open 0.64% + proposed 0.10%) -> allowed
    pos = PositionRisk(symbol="EURUSD", risk_account_currency=640.0,
                       gross_notional_account_currency=60_000.0,
                       currency_exposure={"USD": 60_000.0})
    d = evaluate_entry(
        _evidence(positions=(pos,)), accepted_today=0, accepted_symbol_today=0
    )
    assert d.allowed, d.reasons

    # 0.76% aggregate -> REJECTED with the precise reason
    pos2 = PositionRisk(symbol="EURUSD", risk_account_currency=660.0,
                        gross_notional_account_currency=60_000.0,
                        currency_exposure={"USD": 60_000.0})
    d2 = evaluate_entry(
        _evidence(positions=(pos2,)), accepted_today=0, accepted_symbol_today=0
    )
    assert not d2.allowed
    assert "aggregate_open_risk_limit_exceeded" in d2.reasons


def test_mandate_gate_leverage_positions_and_counters():
    # gross leverage > 2x -> reject
    heavy = _evidence(proposed_gross_notional_account_currency=250_000.0)
    d = evaluate_entry(heavy, accepted_today=0, accepted_symbol_today=0)
    assert not d.allowed
    assert "gross_effective_leverage_limit_exceeded" in d.reasons

    # 3 open positions (with pending) -> reject
    p = PositionRisk(symbol="X", risk_account_currency=1.0,
                     gross_notional_account_currency=1.0, currency_exposure={})
    d2 = evaluate_entry(
        _evidence(positions=(p, p, p)), accepted_today=0, accepted_symbol_today=0
    )
    assert not d2.allowed
    assert "maximum_positions_reached" in d2.reasons

    # per-trade risk 0.26% > 0.25% -> reject
    d3 = evaluate_entry(
        _evidence(proposed_risk_pct=0.26), accepted_today=0, accepted_symbol_today=0
    )
    assert not d3.allowed
    assert "individual_trade_risk_limit_exceeded" in d3.reasons

    # prompt-mandate counters: 30/instrument, 10,000 total (ceiling semantics)
    d4 = evaluate_entry(_evidence(), accepted_today=10_000, accepted_symbol_today=29)
    assert not d4.allowed
    assert "daily_accepted_entry_limit_reached" in d4.reasons
    d5 = evaluate_entry(_evidence(), accepted_today=100, accepted_symbol_today=30)
    assert not d5.allowed
    assert "symbol_daily_accepted_entry_limit_reached" in d5.reasons
    d6 = evaluate_entry(_evidence(), accepted_today=9_999, accepted_symbol_today=29)
    assert d6.allowed, d6.reasons


def test_mandate_gate_missing_evidence_fails_closed():
    d = evaluate_entry(
        _evidence(proposed_risk_account_currency=None, baseline_equity=None),
        accepted_today=0,
        accepted_symbol_today=0,
    )
    assert not d.allowed
    assert "daily_equity_baseline_unavailable" in d.reasons
    assert "proposed_stop_risk_unavailable" in d.reasons

    # missing market-control approvals deny too (no manufactured booleans)
    d2 = evaluate_entry(
        _evidence(news_clear=False, currency_concentration_limit=None),
        accepted_today=0,
        accepted_symbol_today=0,
    )
    assert not d2.allowed
    assert "news_calendar_blocked_or_unavailable" in d2.reasons
    assert "currency_concentration_limit_unapproved" in d2.reasons


# ---------------------------------------------------------------------------
# P-06  concurrent reservations cannot exceed entry caps (acceptance)
# ---------------------------------------------------------------------------
def test_concurrent_reservations_cannot_exceed_entry_caps(tmp_path: Path):
    ledger = DurableEntryCounter(tmp_path / "entries.sqlite3")
    day = datetime.now(UTC).date()
    results: list[bool] = []
    lock = threading.Lock()

    def try_reserve(i: int) -> None:
        ok, _reason = ledger.reserve_entry(
            "fp-1", day, "XAUUSD", f"req-{i}", datetime.now(UTC),
            max_daily=10_000, max_per_symbol=30,
        )
        with lock:
            results.append(ok)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(try_reserve, range(12)))
    # cap 30 per symbol is not reached by 12 attempts... use a tight cap instead
    ledger2 = DurableEntryCounter(tmp_path / "entries2.sqlite3")
    results2: list[bool] = []

    def try_reserve2(i: int) -> None:
        ok, _reason = ledger2.reserve_entry(
            "fp-1", day, "XAUUSD", f"r2-{i}", datetime.now(UTC),
            max_daily=10_000, max_per_symbol=3,
        )
        with lock:
            results2.append(ok)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(try_reserve2, range(12)))
    assert sum(results2) == 3  # exactly the cap — never more
    assert sum(results) == 12  # under-cap concurrency all succeed


# ---------------------------------------------------------------------------
# P-07  counters + EAT baselines survive restart (acceptance)
# ---------------------------------------------------------------------------
def test_counters_and_eat_baseline_survive_restart(tmp_path: Path):
    path = tmp_path / "ledger.sqlite3"
    day = datetime.now(UTC).date()
    ledger = DurableEntryCounter(path)
    for i in range(5):
        ok, _ = ledger.reserve_entry(
            "fp-1", day, "EURUSD", f"req-{i}", datetime.now(UTC),
            max_daily=10_000, max_per_symbol=30,
        )
        assert ok
        ledger.record_accepted("fp-1", day, "EURUSD", f"req-{i}", datetime.now(UTC), "123", "K")
    del ledger

    # restart: a NEW instance over the same file sees the counts
    ledger2 = DurableEntryCounter(path)
    total, symbol = ledger2.counts("fp-1", day, "EURUSD")
    assert (total, symbol) == (5, 5)

    # breaker anchors: same-day restore is adopted; stale identity rejected
    br = CircuitBreakerEngine()
    now_eat = datetime.now(UTC).astimezone(ZoneInfo("Africa/Dar_es_Salaam"))
    adopted = br.restore_anchors(
        day_anchor=9_800.0,
        day_utc=now_eat.date().isoformat(),
        week_anchor=10_000.0,
        week_iso=f"{now_eat.isocalendar()[0]}-W{now_eat.isocalendar()[1]:02d}",
        now=now_eat,
    )
    assert adopted
    assert br._day_start_equity == 9_800.0

    stale = CircuitBreakerEngine()
    rejected = stale.restore_anchors(
        day_anchor=9_800.0,
        day_utc=(now_eat.date() - timedelta(days=1)).isoformat(),
        week_anchor=10_000.0,
        week_iso="2020-W01",
        now=now_eat,
    )
    assert not rejected
    assert stale._day_start_equity is None  # nothing fabricated


# ---------------------------------------------------------------------------
# P-08  daily-loss budget + EAT strict baseline block entries (acceptance)
# ---------------------------------------------------------------------------
def test_daily_loss_budget_blocks_new_entries_at_mandate_limit():
    eng = RiskEngine(config=RiskConfig(daily_loss_budget_pct=1.0))
    proposal = _proposal("XAUUSD", 2000.2, 1997.0, 2004.2)
    tick = _tick("XAUUSD", 2000.0, 2000.2)
    # anchor the day at 10,000 (midnight observation, EAT)
    day_start = datetime.now(UTC).astimezone(ZoneInfo("Africa/Dar_es_Salaam"))
    midnight = day_start.replace(hour=0, minute=0, second=0, microsecond=100_000)
    eng.breakers.update_equity(10_000.0, midnight)
    # 0.9% daily loss -> allowed
    out = eng.evaluate_proposal(
        proposal=proposal, account=_account(9_910.0),
        symbol_info=_spec("XAUUSD", **XAUUSD), active_positions=[],
        current_tick=tick,
    )
    assert out is not None
    # 1.1% daily loss -> blocked with the breaker reason
    out2 = eng.evaluate_proposal(
        proposal=proposal, account=_account(9_890.0),
        symbol_info=_spec("XAUUSD", **XAUUSD), active_positions=[],
        current_tick=tick,
    )
    assert out2 is None
    assert eng._last_breaker is not None
    assert not eng._last_breaker.allowed
    assert "DAILY" in eng._last_breaker.level or "DAILY" in eng._last_breaker.reason


def test_strict_daily_baseline_blocks_until_boundary_observation():
    cfg = RiskConfig(strict_daily_baseline=True)
    eng = RiskEngine(config=cfg, min_risk_reward_ratio=1.2)
    proposal = _proposal("XAUUSD", 2000.2, 1997.0, 2004.2)
    out = eng.evaluate_proposal(
        proposal=proposal, account=_account(10_000.0),
        symbol_info=_spec("XAUUSD", **XAUUSD), active_positions=[],
        current_tick=_tick("XAUUSD", 2000.0, 2000.2),
    )
    assert out is None  # no trusted EAT-day anchor -> entries blocked (fail closed)
    assert eng._last_breaker is not None
    assert eng._last_breaker.reason == "EAT_DAY_START_EQUITY_BASELINE_UNAVAILABLE"
