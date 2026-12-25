"""SECTION 08 — CIRCLE 2: contract-based integration on live input shapes.

Wires the REAL `LivePortfolioRiskAuthority` + REAL `LiveExecutionAuthorization`
+ REAL `DurableEntryCounter` + REAL `portfolio_guard` over a deterministic fake
read adapter that speaks the exact 9-callable broker-snapshot contract
(`get_account_snapshot`, `get_terminal_state`, `get_all_positions`,
`get_pending_orders_snapshot`, `get_history_orders`, `get_history_deals`,
`get_symbol_catalog`, `get_symbol_snapshot`, `order_calc_profit_snapshot`).
The dispatch pre-submit gate (`DispatchEngine._final_entry_risk_check`) is exercised with real
reserve/record hooks. Acceptance anchors: unknown broker risk inputs are
REJECTED; conversions that cannot be proven are REJECTED; min lot never
silently overrides the risk limit when the override is disabled; reservations
and counters survive restart; unresolved reservations block new entries.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from nexus_scalp.configuration.config import RiskConfig
from nexus_scalp.domain.models import AccountInfo, SymbolInfo
from nexus_scalp.execution.lifecycle.dispatch import DispatchEngine
from nexus_scalp.execution.local_authorization import (
    LiveExecutionAuthorization,
    account_fingerprint,
)
from nexus_scalp.risk.live_portfolio_authority import (
    AGGREGATE_OPEN_RISK_LIMIT_PCT,
    DAILY_ENTRY_LIMIT,
    DAILY_LOSS_LIMIT_PCT,
    GROSS_LEVERAGE_LIMIT,
    INSTRUMENT_ENTRY_LIMIT,
    OVERALL_DRAWDOWN_LIMIT_PCT,
    POSITION_LIMIT,
    RISK_PER_TRADE_PCT,
    LivePortfolioRiskAuthority,
)
from nexus_scalp.risk.risk_engine import RiskEngine

DIGEST = "a" * 64
APPROVE_PHRASE = "APPROVE DAR QUANT ACCOUNT"

FX_CATALOG = (
    ("EURUSD", "EUR", "USD", 100_000.0, 0.00001, 1.10),
    ("GBPUSD", "GBP", "USD", 100_000.0, 0.00001, 1.30),
    ("USDJPY", "USD", "JPY", 100_000.0, 0.001, 150.0),
    ("USDCHF", "USD", "CHF", 100_000.0, 0.00001, 0.80),
    ("AUDUSD", "AUD", "USD", 100_000.0, 0.00001, 0.65),
    ("USDCAD", "USD", "CAD", 100_000.0, 0.00001, 1.40),
    ("NZDUSD", "NZD", "USD", 100_000.0, 0.00001, 0.62),
    ("GBPJPY", "GBP", "JPY", 100_000.0, 0.001, 195.0),
    ("EURJPY", "EUR", "JPY", 100_000.0, 0.001, 170.0),
)
GOLD = ("XAUUSD", "XAU", "USD", 100.0, 0.01, 2000.0)


class FakeReadAdapter:
    """Broker-snapshot contract fake: live INPUT shapes, no risk arithmetic."""

    def __init__(
        self,
        *,
        currency: str = "USD",
        equity: float = 10_000.0,
        stop_value: float = -22.4,
        calc_available: bool = True,
        tick_age_seconds: float = 1.0,
    ) -> None:
        self.currency = currency
        self.equity = equity
        self.stop_value = stop_value
        self.calc_available = calc_available
        self.tick_age_seconds = tick_age_seconds

    def get_account_snapshot(self):
        return SimpleNamespace(
            available=True,
            login=10011755849,
            server="Markets-Demo",
            trade_mode=0,
            currency=self.currency,
            company="Test Broker",
            balance=self.equity,
            equity=self.equity,
        )

    def get_terminal_state(self):
        return {
            "available": True,
            "connected": True,
            "company": "Test Broker",
            "server": "Markets-Demo",
            "path": "C:\\Program Files\\MetaTrader 5\\terminal64.exe",
        }

    def get_all_positions(self):
        return []

    def get_pending_orders_snapshot(self):
        return []

    def get_history_orders(self, from_utc=None, to_utc=None):
        return []

    def get_history_deals(self, from_utc=None, to_utc=None):
        return []

    def get_symbol_catalog(self):
        return [
            {"name": name, "currency_base": base, "currency_profit": quote}
            for name, base, quote, _c, _p, _px in (GOLD, *FX_CATALOG)
        ]

    def get_symbol_snapshot(self, name: str):
        for sym, base, quote, contract, point, px in (GOLD, *FX_CATALOG):
            if sym == name:
                stamp = datetime.now(UTC) - timedelta(seconds=self.tick_age_seconds)
                return {
                    "available": True,
                    "spec": {
                        "currency_base": base,
                        "currency_profit": quote,
                        "trade_contract_size": contract,
                        "point": point,
                    },
                    "tick": {
                        "bid": px,
                        "ask": px,
                        "spread_points": 0.0,
                        "time_utc": stamp.isoformat(),
                    },
                }
        return {"available": False, "spec": {}, "tick": {}}

    def order_calc_profit_snapshot(self, symbol, side, volume, entry, stop):
        return SimpleNamespace(
            available=self.calc_available,
            value=self.stop_value if self.calc_available else None,
        )


def _fp(currency: str = "USD") -> str:
    value = account_fingerprint(
        account={
            "login": 10011755849,
            "server": "Markets-Demo",
            "trade_mode": 0,
            "currency": currency,
            "company": "Test Broker",
        },
        terminal={
            "available": True,
            "connected": True,
            "company": "Test Broker",
            "server": "Markets-Demo",
            "path": "C:\\Program Files\\MetaTrader 5\\terminal64.exe",
        },
    )
    assert value
    return value


def _approved_auth(currency: str = "USD") -> LiveExecutionAuthorization:
    auth = LiveExecutionAuthorization(mandate_digest=DIGEST)
    fp = _fp(currency)
    auth.observe_account(fp)
    auth.approve_account(fingerprint=fp, confirmation=APPROVE_PHRASE)
    return auth


def _controls() -> dict:
    return {
        "broker_session_ok": True,
        "news_clear": True,
        "volatility_clear": True,
        "currency_concentration_limit": 2.0,
    }


def _authority(
    tmp_path: Path,
    adapter: FakeReadAdapter,
    auth: LiveExecutionAuthorization,
    *,
    market_controls: dict | None = None,
    engine: RiskEngine | None = None,
) -> LivePortfolioRiskAuthority:
    engine = engine or RiskEngine(config=RiskConfig())
    midnight = datetime.now(UTC).astimezone(ZoneInfo("Africa/Dar_es_Salaam")).replace(
        hour=0, minute=0, second=0, microsecond=100_000
    )
    engine.breakers.update_equity(adapter.equity, midnight)  # trusted EAT anchor
    return LivePortfolioRiskAuthority(
        read_adapter=adapter,
        risk_engine=engine,
        authorization=auth,
        mandate_digest=DIGEST,
        ledger_path=tmp_path / "ledger.sqlite3",
        market_controls=market_controls,
        test_only_market_controls=market_controls is not None,
        peak_equity_provider=lambda: adapter.equity,
    )


def _intent(request_id: str = "req-1", symbol: str = "XAUUSD"):
    return SimpleNamespace(
        request_id=request_id,
        symbol=symbol,
        order_type="BUY",
        price=2000.2,
        stop_loss=1997.0,
    )


GOLD_VOLUME = 0.07  # 0.25% x 10k / (3.20 x 100) -> 0.07 (S05 gold geometry)


# ---------------------------------------------------------------------------
# the authority embeds the owner's mandate limits (acceptance: effective
# runtime limits match the mandate or the mismatch is reported)
# ---------------------------------------------------------------------------
def test_authority_embeds_mandate_limits():
    assert RISK_PER_TRADE_PCT == 0.25
    assert DAILY_LOSS_LIMIT_PCT == 1.0
    assert OVERALL_DRAWDOWN_LIMIT_PCT == 5.0
    assert AGGREGATE_OPEN_RISK_LIMIT_PCT == 0.75
    assert GROSS_LEVERAGE_LIMIT == 2.0
    assert POSITION_LIMIT == 3
    assert DAILY_ENTRY_LIMIT == 6  # stricter-wins vs table 10,000 (recorded)
    assert INSTRUMENT_ENTRY_LIMIT == 2  # stricter-wins vs table 30 (recorded)


# ---------------------------------------------------------------------------
# live-input contract: incomplete adapter fails closed
# ---------------------------------------------------------------------------
def test_read_adapter_contract_fail_closed(tmp_path: Path):
    class Partial:
        def get_account_snapshot(self):  # pragma: no cover - contract probe
            return None

    auth = _approved_auth()
    authority = LivePortfolioRiskAuthority(
        read_adapter=Partial(),
        risk_engine=RiskEngine(config=RiskConfig()),
        authorization=auth,
        mandate_digest=DIGEST,
        ledger_path=tmp_path / "ledger.sqlite3",
    )
    with pytest.raises(RuntimeError, match="read adapter incomplete"):
        authority.read_snapshot()


# ---------------------------------------------------------------------------
# identity gate: unapproved account identity denies entries (fail closed)
# ---------------------------------------------------------------------------
def test_identity_gate_fail_closed(tmp_path: Path):
    adapter = FakeReadAdapter()
    unapproved = LiveExecutionAuthorization(mandate_digest=DIGEST)  # never approved
    authority = _authority(tmp_path, adapter, unapproved, market_controls=_controls())
    snap = authority.read_snapshot()
    assert "account_identity_not_locally_approved" in snap.validation_errors
    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert not decision.allowed


# ---------------------------------------------------------------------------
# production stance: no market controls = DENY_ALL (test-only injection is
# the ONLY way to supply them; production cannot enable via config/profile)
# ---------------------------------------------------------------------------
def test_market_controls_absent_is_deny_all(tmp_path: Path):
    adapter = FakeReadAdapter()
    auth = _approved_auth()
    with pytest.raises(ValueError, match="test-only"):
        LivePortfolioRiskAuthority(
            read_adapter=adapter,
            risk_engine=RiskEngine(config=RiskConfig()),
            authorization=auth,
            mandate_digest=DIGEST,
            ledger_path=tmp_path / "l.sqlite3",
            market_controls=_controls(),  # without test_only flag
        )
    authority = _authority(tmp_path, adapter, auth, market_controls=None)
    assert authority.status["state"] == "DENY_ALL"
    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert not decision.allowed
    assert "broker_session_closed_or_unknown" in decision.reasons


# ---------------------------------------------------------------------------
# full allow path: evidence gate -> dispatch reservation -> record -> restart
# ---------------------------------------------------------------------------
def test_gate_allow_reservation_record_and_restart_survival(tmp_path: Path):
    adapter = FakeReadAdapter()
    auth = _approved_auth()
    authority = _authority(tmp_path, adapter, auth, market_controls=_controls())

    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert decision.allowed, decision.reasons

    # dispatch pre-submit gate with REAL reserve/record hooks (contract wiring)
    class OM:
        entry_risk_decider = authority.evaluate_entry
        entry_risk_result = authority.record_result
        release_entry_risk = authority.release_entry
        reserve_entry_risk = authority.reserve_entry

    gate = DispatchEngine(OM())
    assert gate._final_entry_risk_check(_intent("req-1"), GOLD_VOLUME) is True

    fp = _fp()
    day = datetime.now(UTC).astimezone(ZoneInfo("Africa/Dar_es_Salaam")).date()
    counts = authority.ledger.counts(fp, day, "XAUUSD")
    assert counts == (1, 1)  # reservation counted durably BEFORE broker submit

    # outcome recording (broker accept) keeps the count — never double
    assert authority.record_result(
        intent=_intent("req-1"), volume=GOLD_VOLUME, accepted=True,
        broker_ticket=111, outcome_known=True,
    )
    assert authority.ledger.counts(fp, day, "XAUUSD") == (1, 1)

    # second entry allowed (1 of 2 used), third blocked at the instrument
    # cap (2/EAT day) — every entry resolves before the next is attempted,
    # matching the dispatch contract (unresolved reservations block new work)
    assert gate._final_entry_risk_check(_intent("req-2"), GOLD_VOLUME) is True
    assert authority.ledger.counts(fp, day, "XAUUSD") == (2, 2)
    assert authority.record_result(
        intent=_intent("req-2"), volume=GOLD_VOLUME, accepted=True,
        broker_ticket=112, outcome_known=True,
    )
    assert gate._final_entry_risk_check(_intent("req-3"), GOLD_VOLUME) is False

    # RESTART: a fresh ledger over the same file sees the same counts
    from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

    fresh = DurableEntryCounter(tmp_path / "ledger.sqlite3")
    assert fresh.counts(fp, day, "XAUUSD") == (2, 2)


# ---------------------------------------------------------------------------
# acceptance: unknown broker risk inputs must be REJECTED
# ---------------------------------------------------------------------------
def test_unknown_broker_stop_risk_rejected(tmp_path: Path):
    adapter = FakeReadAdapter(calc_available=False)  # order_calc_profit unavailable
    authority = _authority(tmp_path, adapter, _approved_auth(), market_controls=_controls())
    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert not decision.allowed
    assert "broker_stop_risk_calculation_unavailable" in decision.reasons


def test_unprovable_conversion_rejected(tmp_path: Path):
    adapter = FakeReadAdapter(currency="ZAR")  # no route ZAR->XAU/USD in the graph
    authority = _authority(
        tmp_path, adapter, _approved_auth("ZAR"), market_controls=_controls()
    )
    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert not decision.allowed
    assert "account_currency_conversion_unavailable" in decision.reasons


def test_stale_tick_rejected(tmp_path: Path):
    adapter = FakeReadAdapter(tick_age_seconds=60.0)  # > MAX_EVIDENCE_AGE_SECONDS
    authority = _authority(tmp_path, adapter, _approved_auth(), market_controls=_controls())
    decision = authority.evaluate_entry(intent=_intent(), volume=GOLD_VOLUME)
    assert not decision.allowed
    assert any("stale_tick" in r for r in decision.reasons)


# ---------------------------------------------------------------------------
# acceptance: an unresolved reservation blocks new entries until reconciled
# (restart-survival: "never silently expired")
# ---------------------------------------------------------------------------
def test_unresolved_reservation_blocks_new_entries(tmp_path: Path):
    adapter = FakeReadAdapter()
    authority = _authority(tmp_path, adapter, _approved_auth(), market_controls=_controls())
    assert authority.reserve_entry(_intent("req-A"), GOLD_VOLUME, "req-A") is True
    # a DIFFERENT entry while req-A has no broker outcome -> blocked
    decision = authority.evaluate_entry(intent=_intent("req-B", "EURUSD"), volume=0.1)
    assert not decision.allowed
    assert any("unresolved" in r for r in decision.reasons)
    # once the outcome is recorded the block lifts
    assert authority.record_result(
        intent=_intent("req-A"), volume=GOLD_VOLUME, accepted=True,
        broker_ticket=7, outcome_known=True,
    )
    decision2 = authority.evaluate_entry(intent=_intent("req-B", "EURUSD"), volume=0.1)
    assert decision2.allowed, decision2.reasons


# ---------------------------------------------------------------------------
# acceptance: min lot must NOT override the risk limit (override disabled)
# ---------------------------------------------------------------------------
def test_min_lot_never_overrides_risk_limit_when_disabled():
    eng = RiskEngine(config=RiskConfig(allow_min_lot_risk_override=False))
    tiny = AccountInfo(
        login=1, trade_mode=0, leverage=100, balance=25.0, equity=25.0,
        margin=0.0, margin_free=25.0, currency="USD",
    )
    spec = SymbolInfo(
        symbol="XAUUSD", digits=2, point=0.01, tick_size=0.01, tick_value=1.0,
        volume_min=0.10, volume_max=100.0, volume_step=0.01, stops_level=0,
        freeze_level=0, trade_contract_size=100.0,
    )
    # 0.25% of $25 = $0.0625 risk -> 0.0002 lots, far under min 0.10
    volume, reason = eng.calculate_dynamic_volume(
        entry=2000.2, sl=1997.0, account=tiny, symbol_info=spec, risk_pct=0.25,
    )
    assert volume == 0.0  # NEVER raised to the broker minimum
    assert reason == "INSUFFICIENT_EQUITY_FOR_MIN_LOT"


# ---------------------------------------------------------------------------
# margin verification provenance (mandate: verify margin ... before accepting
# the calculation): broker-native when available, explicit fallback otherwise,
# never claiming broker-exactness it does not have
# ---------------------------------------------------------------------------
def test_margin_verification_provenance_contract():
    eng = RiskEngine(config=RiskConfig())

    # no snapshot API -> FALLBACK_ESTIMATE, explicit provenance
    out = eng.verify_margin_with_broker(
        symbol="XAUUSD", order_type="BUY", volume=0.07, price=2000.2,
        adapter=FakeReadAdapter(), fallback_estimate=1400.14,
    )
    assert out["source"] == "FALLBACK_ESTIMATE"
    assert out["margin_required"] == pytest.approx(1400.14)
    assert out["available"] is True

    # broker snapshot API -> BROKER_NATIVE
    class Native(FakeReadAdapter):
        def order_calc_margin_snapshot(self, *, symbol, order_type, volume, price):
            return SimpleNamespace(available=True, value=1401.0, error_code=None, error_message=None)

    out2 = eng.verify_margin_with_broker(
        symbol="XAUUSD", order_type="BUY", volume=0.07, price=2000.2,
        adapter=Native(), fallback_estimate=1400.14,
    )
    assert out2["source"] == "BROKER_NATIVE"
    assert out2["margin_required"] == pytest.approx(1401.0)

    # broker failure -> degraded with EXPLICIT error, fallback provenance kept
    class Broken(FakeReadAdapter):
        def order_calc_margin_snapshot(self, *, symbol, order_type, volume, price):
            raise RuntimeError("terminal gone")

    out3 = eng.verify_margin_with_broker(
        symbol="XAUUSD", order_type="BUY", volume=0.07, price=2000.2,
        adapter=Broken(), fallback_estimate=1400.14,
    )
    assert out3["source"] == "FALLBACK_ESTIMATE"
    assert out3["available"] is True
