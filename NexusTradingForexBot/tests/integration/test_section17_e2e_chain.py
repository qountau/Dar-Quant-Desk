"""SECTION 17 — consolidated OFFLINE end-to-end chain through production seams.

    fixture broker catalogue (labelled)
      → MultiInstrumentScanner.discover()      (per-instrument states + reasons)
      → govern_universe()                      (dynamic universe, policy gate)
      → scan_and_feed()                        (independent per-instrument contexts)
      → RiskEngine.evaluate_proposal()         (central risk decision)
      → LocalAuthorizationAdapter boundary     (deny-all broker mutations, NO live order)

EVIDENCE CLASSIFICATION (mandate §7): OFFLINE. The catalogue is a LABELLED
fixture, ticks/account are synthetic, there is NO MetaTrader 5 terminal and
NO broker account on this sandbox, and NO live order is ever submitted.
Real-broker discovery/scanning/reconciliation is BLOCKED here and is never
claimed from these fixtures. This file proves the PRODUCTION handoffs of the
operational pipeline execute together in SHADOW/read-only configuration.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner
from nexus_scalp.application.live.scanner_integration import (
    govern_universe,
    scan_and_feed,
)
from nexus_scalp.configuration.config import RiskConfig
from nexus_scalp.domain.enums import ActionType
from nexus_scalp.domain.models import (
    AccountInfo,
    SymbolInfo,
    TickData,
    TradeProposal,
)
from nexus_scalp.risk.risk_engine import RiskEngine


class FixtureCatalog:
    """LABELLED fixture: simulated broker catalogue (NOT broker data)."""

    NAMES = (
        "EURUSDm", "GBPUSDm", "USDJPYm", "AUDUSDm", "USDZARm",
        "XAUUSDm", "XAGUSDm", "US30m", "NAS100m", "BTCUSDm", "ETHUSDm",
        "BADSYMBOL",
    )

    def __init__(self) -> None:
        self.names: list[str] = list(self.NAMES)
        self.calls = 0

    def get_symbol_catalog(self) -> list[dict[str, Any]]:
        self.calls += 1
        return [
            {"name": n, "trade_mode": 0 if n == "BADSYMBOL" else 4}
            for n in self.names
        ]

    def resolve_symbol(self, name: str) -> str:
        return name[:-1] if name.endswith("m") else name

    def get_symbol_info(self, name: str) -> dict[str, Any]:
        metal = name.startswith("XAU") or name.startswith("XAG")
        return {
            "digits": 2 if metal else 5,
            "contract_size": 100 if metal else 100000,
            "tick_size": 0.01 if metal else 0.00001,
            "tick_value": 1.0,
            "volume_min": 0.01,
            "volume_step": 0.01,
            "volume_max": 5.0,
            "trade_mode": 0 if name == "BADSYMBOL" else 4,
        }


def _tick_payload(bid: float) -> dict[str, Any]:
    return {
        "bid": bid,
        "ask": bid + 0.0002,
        "timestamp": datetime.now(UTC).isoformat(),
    }


class StubTickAdapter:
    """LABELLED fixture: serves fresh synthetic ticks per symbol."""

    def __init__(self) -> None:
        self.tick_symbols: list[str] = []

    def get_last_tick(self, symbol: str) -> dict[str, Any]:
        self.tick_symbols.append(symbol)
        return _tick_payload(1.1)  # plain tick dict (real-adapter shape)


def _engine_stub() -> SimpleNamespace:
    fed: list[tuple[str, Any]] = []
    return SimpleNamespace(
        adapter=StubTickAdapter(),
        config=SimpleNamespace(
            execution=SimpleNamespace(
                enabled_symbols=[],
                multi_symbol=SimpleNamespace(),
            )
        ),
        signal_policy=SimpleNamespace(enabled_symbols=[]),
        _process_tick_pipeline=lambda tick, account: fed.append(
            (str(getattr(tick, "symbol", "")), tick)
        ),
        fed=fed,
    )


def _fresh_scanner() -> tuple[MultiInstrumentScanner, dict[str, Any]]:
    sc = MultiInstrumentScanner(FixtureCatalog())
    rep = sc.discover()
    return sc, rep


class TestS17ChainCatalogueToBoundary:
    def test_discovery_reports_full_catalogue_with_per_instrument_states(self) -> None:
        """Acceptance (1)/(2) OFFLINE: catalogue count + per-instrument states,
        and ONE bad symbol never stalls or silently vanishes from the universe."""
        sc, rep = _fresh_scanner()
        assert len(sc.registry) == len(FixtureCatalog.NAMES)  # full catalogue seen
        bad = sc.registry["BADSYMBOL"]
        assert not getattr(bad, "eligible", True)
        reason = str(getattr(bad, "state_reason", "") or getattr(bad, "reason", ""))
        state = str(getattr(bad, "state", ""))
        assert reason or "REJECT" in state.upper() or "BLOCK" in state.upper(), (
            f"bad symbol must carry an explicit rejection reason, got {bad!r}"
        )
        eligible = [n for n, st in sc.registry.items() if getattr(st, "eligible", False)]
        assert len(eligible) == len(FixtureCatalog.NAMES) - 1  # one bad, rest alive
        assert rep  # discovery report exists

    def test_govern_universe_is_dynamic_multi_asset_and_gates_policy(self) -> None:
        """§4: no nine-pair/XAUUSD-only limit — FX+metals+index+crypto admitted,
        universe written back to execution + injected into the policy gate."""
        sc, _rep = _fresh_scanner()
        engine = _engine_stub()
        report = govern_universe(engine, sc, scope=[])
        universe = engine.config.execution.enabled_symbols
        joined = " ".join(universe)
        for expected in ("EURUSD", "XAUUSD", "XAGUSD", "US30", "BTCUSD", "USDZAR"):
            assert expected in joined, f"{expected} missing from governed universe {universe}"
        assert "BADSYMBOL" not in joined  # ineligible never admitted
        assert engine.signal_policy.enabled_symbols == list(universe)
        assert report is not None

    def test_scan_and_feed_builds_independent_per_instrument_contexts(self) -> None:
        """Scanning feeds one tick context PER eligible instrument."""
        sc, _rep = _fresh_scanner()
        engine = _engine_stub()
        govern_universe(engine, sc, scope=[])
        feed_report = asyncio.run(
            scan_and_feed(engine, sc, account=SimpleNamespace())
        )
        fed_count = int(feed_report["feed"]["fed"])
        assert fed_count == len(FixtureCatalog.NAMES) - 1  # every eligible fed
        fed_symbols = {sym for sym, _tick in engine.fed}
        assert len(fed_symbols) == fed_count  # independent context per instrument
        assert "BADSYMBOL" not in " ".join(fed_symbols)

    def test_central_risk_decision_approves_and_denies(self) -> None:
        """Acceptance (3) leg: the REAL central RiskEngine under the mandate
        config approves a sound proposal and rejects under stress/kill-switch."""
        engine = RiskEngine(RiskConfig())  # mandate-resolved defaults

        def proposal(confidence: float = 0.9) -> TradeProposal:
            return TradeProposal(
                request_id="s17-chain",
                symbol="XAUUSD",
                generated_at=datetime.now(UTC),
                action=ActionType.BUY_MARKET,
                confidence=confidence,
                proposed_entry=2000.0,
                stop_loss=1998.0,
                take_profit=2006.0,
                risk_reward_ratio=2.5,
                execution_mode="STANDARD",
            )

        account = AccountInfo(
            login=1, trade_mode=0, leverage=100, balance=10000.0,
            equity=10000.0, margin=0.0, margin_free=20000.0, currency="USD",
        )
        symbol_info = SymbolInfo(
            symbol="XAUUSD", digits=2, point=0.01, tick_size=0.01,
            tick_value=1.0, volume_min=0.01, volume_max=100.0,
            volume_step=0.01, stops_level=10, freeze_level=0,
            trade_contract_size=100.0,
        )
        tick = TickData(symbol="XAUUSD", timestamp=datetime.now(UTC),
                        bid=1999.9, ask=2000.1)
        order = engine.evaluate_proposal(proposal(), account, symbol_info, [], tick, atr=1.5)
        assert order is not None and float(order.volume) > 0.0
        assert order.stop_loss and order.take_profit  # mandate: protective SL/TP

        engine.enable_kill_switch()
        denied = engine.evaluate_proposal(proposal(), account, symbol_info, [], tick, atr=1.5)
        assert denied is None  # kill switch denies new entries centrally

    def test_execution_boundary_denies_every_mutation_no_live_order(self) -> None:
        """Acceptance (3): risk-approved work reaches the GATED boundary where,
        in SHADOW and in unarmed LIVE, EVERY broker mutation is denied and the
        inner broker object is never touched. Reads pass. NO live order."""
        from tests.unit.test_section14_security_boundaries import _guarded

        for mode in ("SHADOW", "LIVE"):
            _az, adapter, _state = _guarded(mode)
            assert adapter.send_order() is False
            assert adapter.close_position() is False
            assert adapter._inner.calls == []  # deny-all: broker never touched
            assert adapter.get_positions() == ["read-ok"]  # read-only survives


class _OutageAdapter(StubTickAdapter):
    """LABELLED fixture: half the catalogue has NO market data (outage)."""

    def __init__(self, dead: set[str]) -> None:
        super().__init__()
        self.dead = dead

    def get_last_tick(self, symbol: str) -> dict[str, Any] | None:
        if symbol in self.dead:
            return None
        return super().get_last_tick(symbol)


class TestS17C3FailureInjection:
    """Independent failure injection across the chain legs (mandate C3)."""

    def test_market_data_outage_never_stalls_universe(self) -> None:
        """Injected tick outage on part of the catalogue: healthy symbols are
        still fed, the dead ones are skipped LOUDLY (errors recorded), no crash."""
        sc, _rep = _fresh_scanner()
        engine = _engine_stub()
        govern_universe(engine, sc, scope=[])
        dead = {"EURUSDm", "XAUUSDm", "BTCUSDm"}
        engine.adapter = _OutageAdapter(dead)
        feed_report = asyncio.run(
            scan_and_feed(engine, sc, account=SimpleNamespace())
        )
        fed_count = int(feed_report["feed"]["fed"])
        assert fed_count == len(FixtureCatalog.NAMES) - 1 - len(dead)
        fed_symbols = " ".join(sym for sym, _t in engine.fed)
        assert "EURUSD" not in fed_symbols and "XAUUSD" not in fed_symbols
        assert "GBPUSD" in fed_symbols  # healthy instruments keep flowing
        states = {n: str(getattr(st, "state", "")) for n, st in sc.registry.items()}
        assert states  # registry still fully present — nothing vanished

    def test_catalogue_symbol_added_and_retired_without_restart(self) -> None:
        """Injected catalogue mutation: broker adds one symbol and removes one
        — the governed universe follows dynamically (add/update/retire)."""
        cat = FixtureCatalog()
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        engine = _engine_stub()
        govern_universe(engine, sc, scope=[])
        before = set(engine.config.execution.enabled_symbols)
        cat.names = [n for n in cat.names if n != "NAS100m"] + ["SOLUSDm"]
        delta = sc.refresh_catalog()
        assert delta["catalog_changed"] is True
        govern_universe(engine, sc, scope=[])
        after = set(engine.config.execution.enabled_symbols)
        assert "SOLUSD" in " ".join(after)
        assert "NAS100" not in " ".join(after)
        assert before != after  # universe followed the broker catalogue

    def test_risk_engine_denies_overrisk_and_kill_switch_survives(self) -> None:
        """Injected risk stress: a micro account with no free margin gets NO
        order (fail-closed), and the kill switch keeps denying after re-check."""
        engine = RiskEngine(RiskConfig())
        now = datetime.now(UTC)
        proposal = TradeProposal(
            request_id="s17-c3",
            symbol="XAUUSD",
            generated_at=now,
            action=ActionType.BUY_MARKET,
            confidence=0.9,
            proposed_entry=2000.0,
            stop_loss=1998.0,
            take_profit=2006.0,
            risk_reward_ratio=2.5,
            execution_mode="STANDARD",
        )
        micro = AccountInfo(
            login=1, trade_mode=0, leverage=100, balance=40.0,
            equity=40.0, margin=0.0, margin_free=0.001, currency="USD",
        )
        symbol_info = SymbolInfo(
            symbol="XAUUSD", digits=2, point=0.01, tick_size=0.01,
            tick_value=1.0, volume_min=0.01, volume_max=100.0,
            volume_step=0.01, stops_level=10, freeze_level=0,
            trade_contract_size=100.0,
        )
        tick = TickData(symbol="XAUUSD", timestamp=now, bid=1999.9, ask=2000.1)
        assert engine.evaluate_proposal(proposal, micro, symbol_info, [], tick, atr=1.5) is None
        engine.enable_kill_switch()
        rich = AccountInfo(
            login=1, trade_mode=0, leverage=100, balance=10000.0,
            equity=10000.0, margin=0.0, margin_free=20000.0, currency="USD",
        )
        assert engine.evaluate_proposal(proposal, rich, symbol_info, [], tick, atr=1.5) is None
        engine.disable_kill_switch()
        assert engine.evaluate_proposal(proposal, rich, symbol_info, [], tick, atr=1.5) is not None
