"""SECTION 10 — position management & trade lifecycle regression pins.

Isolated fixture units (fake adapters, in-memory SQLite audit) — NO real
broker, NO orders. Pins the C1 repairs S10-1..S10-8 plus the C3 attack
battery (partial close, manual edits, stop/freeze restrictions, disconnect,
duplicate events, restart).
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from nexus_scalp.adapters.database.audit_repository import AuditRepository
from nexus_scalp.configuration.config import AlgoConfig
from nexus_scalp.domain.enums import OrderType
from nexus_scalp.domain.models import Position, SymbolInfo, TickData
from nexus_scalp.execution.order_manager import OrderLifecycleManager


def make_tick(symbol, bid, ask=None, ts=None):
    return TickData(
        symbol=symbol,
        timestamp=ts or datetime.now(UTC),
        bid=bid,
        ask=ask if ask is not None else bid + 0.20,
        volume=1.0,
    )


def make_pos(ticket, symbol, order_type, entry, sl, tp, profit, volume=0.10):
    return Position(
        ticket=ticket,
        symbol=symbol,
        type=order_type,
        volume=volume,
        price_open=entry,
        sl=sl,
        tp=tp,
        profit=profit,
        magic=888101,
    )


def eurusd_info():
    return SymbolInfo(
        symbol="EURUSD", digits=5, point=0.00001, tick_size=0.00001,
        tick_value=1.0, volume_min=0.01, volume_max=100.0, volume_step=0.01,
        stops_level=10, freeze_level=5, trade_contract_size=100000.0,
    )


def xauusd_info():
    return SymbolInfo(
        symbol="XAUUSD", digits=2, point=0.01, tick_size=0.01,
        tick_value=1.0, volume_min=0.01, volume_max=50.0, volume_step=0.01,
        stops_level=10, freeze_level=0, trade_contract_size=100.0,
    )


class MockAdapter:
    def __init__(self):
        self.positions = []
        self.pending = []
        self.deals = []
        self.closed = []          # (ticket, volume|None)
        self.modifications = []   # (ticket, sl, tp)
        self.close_result = True
        self.modify_result = True
        self.raise_on_close = False

    def get_positions(self, symbol=None):
        if symbol is None:
            return list(self.positions)
        return [p for p in self.positions if p.symbol == symbol]

    def get_pending_orders(self, symbol=None):
        return list(self.pending)

    def get_closed_deals_history(self, symbol, hours_back=24):
        return list(self.deals)

    def close_position(self, ticket, volume=None):
        if self.raise_on_close:
            raise ConnectionError("link lost mid-close")
        if not self.close_result:
            return False
        self.closed.append((ticket, volume))
        for i, p in enumerate(list(self.positions)):
            if p.ticket == ticket:
                if volume is None or volume >= p.volume - 1e-9:
                    self.positions.remove(p)
                else:
                    self.positions[i] = p.model_copy(
                        update={"volume": round(p.volume - volume, 8)}
                    )
        return True

    def modify_position(self, ticket, stop_loss, take_profit):
        if not self.modify_result:
            return False
        self.modifications.append((ticket, stop_loss, take_profit))
        for i, p in enumerate(list(self.positions)):
            if p.ticket == ticket:
                self.positions[i] = p.model_copy(
                    update={"sl": stop_loss, "tp": take_profit}
                )
        return True

    def get_symbol_info(self, symbol):
        return xauusd_info() if symbol == "XAUUSD" else eurusd_info()

    def get_account_info(self):
        return None


def manager(adapter=None):
    return OrderLifecycleManager(
        adapter=adapter or MockAdapter(),
        audit_repo=AuditRepository(db_url="sqlite:///:memory:"),
        algo_config=AlgoConfig(),
    )


class TestS101SweepSymbolScope:
    def test_foreign_symbol_ticket_is_not_swept_as_dead(self):
        """A live EURUSD ticket must survive an XAUUSD manage pass (S10-1)."""
        ad = MockAdapter()
        om = manager(ad)
        eu = make_pos(111, "EURUSD", OrderType.BUY, 1.1000, 1.0950, 1.1100, 2.0)
        xa = make_pos(222, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 5.0)
        ad.positions = [eu, xa]
        # Bootstrap both through their own symbol passes.
        om.manage_active_positions("EURUSD", make_tick("EURUSD", 1.1000, 1.1002), symbol_info=eurusd_info())
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.0, 2600.2), symbol_info=xauusd_info())
        assert 111 in om._entry_timestamps and 222 in om._entry_timestamps
        # XAUUSD pass again — the EURUSD ticket must NOT be declared dead.
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2601.0, 2601.2), symbol_info=xauusd_info())
        assert 111 in om._entry_timestamps, "cross-symbol ticket was swept as dead!"
        assert not om._is_closed_ticket(111)

    def test_own_symbol_vanish_is_still_swept(self):
        ad = MockAdapter()
        om = manager(ad)
        eu = make_pos(111, "EURUSD", OrderType.BUY, 1.1000, 1.0950, 1.1100, 2.0)
        ad.positions = [eu]
        om.manage_active_positions("EURUSD", make_tick("EURUSD", 1.1000, 1.1002), symbol_info=eurusd_info())
        assert 111 in om._entry_timestamps
        # Broker no longer holds it — the EURUSD pass must sweep it.
        ad.positions = []
        om.manage_active_positions("EURUSD", make_tick("EURUSD", 1.1010, 1.1012), symbol_info=eurusd_info())
        assert 111 not in om._entry_timestamps


class TestS102LifecycleReadResolution:
    def _adapter(self, monkeypatch):
        from nexus_scalp.adapters.mt5 import mt5_adapter as mod

        fake = SimpleNamespace(
            ORDER_TYPE_BUY=0, ORDER_TYPE_SELL=1, TRADE_RETCODE_DONE=10009,
            DEAL_ENTRY_OUT=1,
        )
        asked = {"positions": [], "orders": [], "deals_group": []}
        fake.positions_get = lambda symbol=None, ticket=None: (
            asked["positions"].append(symbol) or ()
        )
        fake.orders_get = lambda symbol=None: asked["orders"].append(symbol) or ()
        fake.history_deals_get = lambda f, t, group=None: asked["deals_group"].append(group) or ()
        monkeypatch.setattr(mod, "mt5", fake, raising=False)
        ad = object.__new__(mod.DirectMT5Adapter)
        monkeypatch.setattr(ad, "_assert_connected", lambda: None)
        monkeypatch.setattr(ad, "_owns_position", lambda p: True)
        monkeypatch.setattr(ad, "_resolved_symbol", lambda s: {"EURUSD": "EURUSDm"}.get(s, s))
        monkeypatch.setattr(ad, "_conn_state", SimpleNamespace(
            record_failure=lambda *a: None, record_success=lambda *a: None),
            raising=False)
        monkeypatch.setattr(ad, "_record_call", lambda *a: None, raising=False)
        return ad, asked

    def test_get_positions_resolves_broker_spelling(self, monkeypatch):
        ad, asked = self._adapter(monkeypatch)
        ad.get_positions(symbol="EURUSD")
        assert asked["positions"] == ["EURUSDm"]

    def test_get_pending_orders_resolves_broker_spelling(self, monkeypatch):
        ad, asked = self._adapter(monkeypatch)
        ad.get_pending_orders(symbol="EURUSD")
        assert asked["orders"] == ["EURUSDm"]

    def test_closed_deals_history_uses_resolved_group(self, monkeypatch):
        ad, asked = self._adapter(monkeypatch)
        ad.get_closed_deals_history(symbol="EURUSD", hours_back=1)
        assert asked["deals_group"] == ["EURUSDm"]


class TestS103PartialCloseIdempotency:
    def _adapter(self, monkeypatch):
        from nexus_scalp.adapters.mt5 import mt5_adapter as mod

        fake = SimpleNamespace(
            ORDER_TYPE_BUY=0, ORDER_TYPE_SELL=1, TRADE_ACTION_DEAL=1,
            ORDER_TIME_GTC=0, ORDER_FILLING_FOK=0, TRADE_RETCODE_DONE=10009,
        )
        monkeypatch.setattr(mod, "mt5", fake, raising=False)
        ad = object.__new__(mod.DirectMT5Adapter)
        monkeypatch.setattr(ad, "_assert_connected", lambda: None)
        monkeypatch.setattr(ad, "_owns_position", lambda p: True)
        monkeypatch.setattr(ad, "_magic", 888101, raising=False)
        monkeypatch.setattr(ad, "_resolve_filling_mode", lambda s: 0)
        return ad, fake

    def test_ambiguous_partial_close_confirmed_by_volume_drop(self, monkeypatch):
        """Partial accepted server-side + ambiguous retcode => SUCCESS, one send."""
        ad, fake = self._adapter(monkeypatch)
        pos_full = SimpleNamespace(ticket=7, volume=1.0, type=0, magic=888101, symbol="EURUSDm")
        pos_half = SimpleNamespace(ticket=7, volume=0.5, type=0, magic=888101, symbol="EURUSDm")
        calls = {"n": 0}
        fake.positions_get = lambda symbol=None, ticket=None: (
            [pos_full] if calls["n"] == 0 else [pos_half]
        )
        fake.symbol_info_tick = lambda s: SimpleNamespace(bid=1.1, ask=1.1002)
        fake.last_error = lambda: (0, "")
        sent = []
        def send(req):
            sent.append(dict(req))
            calls["n"] += 1  # next positions_get sees the REDUCED volume
            return SimpleNamespace(retcode=10004, order=0, price=0.0, comment="requote")
        fake.order_send = send
        assert ad.close_position(ticket=7, volume=0.5) is True
        assert len(sent) == 1, "ambiguous partial close must not be re-sent"

    def test_rejected_partial_close_still_fails(self, monkeypatch):
        ad, fake = self._adapter(monkeypatch)
        pos_full = SimpleNamespace(ticket=7, volume=1.0, type=0, magic=888101, symbol="EURUSDm")
        fake.positions_get = lambda symbol=None, ticket=None: [pos_full]
        fake.symbol_info_tick = lambda s: SimpleNamespace(bid=1.1, ask=1.1002)
        fake.last_error = lambda: (0, "")
        sent = []
        fake.order_send = lambda req: (
            sent.append(dict(req))
            or SimpleNamespace(retcode=10004, order=0, price=0.0, comment="requote")
        )
        assert ad.close_position(ticket=7, volume=0.5) is False
        assert len(sent) == 3  # retries allowed when volume did NOT drop


class TestS104RestartPartialClose:
    def test_partial_state_reconstructed_from_ledger(self):
        ad = MockAdapter()
        om = manager(ad)
        opened = make_pos(333, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 4.0, volume=1.0)
        ad.positions = [opened]
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.0, 2600.2), symbol_info=xauusd_info())
        # Restart simulation: fresh manager over the SAME in-memory ledger is
        # not possible (new sqlite) — so re-use the manager but drop ALL
        # per-ticket state (what a restart loses) and shrink broker volume.
        om._cleanup_ticket_state(333)
        assert not om._partial_closed_tickets.get(333, False)
        ad.positions[0] = make_pos(333, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 4.0, volume=0.5)
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2601.0, 2601.2), symbol_info=xauusd_info())
        assert om._partial_closed_tickets.get(333, False) is True, (
            "restart must reconstruct the already-partially-closed state"
        )

    def test_manual_volume_drop_marks_partial(self):
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(334, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 4.0, volume=1.0)
        ad.positions = [pos]
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.0, 2600.2), symbol_info=xauusd_info())
        assert not om._partial_closed_tickets.get(334, False)
        ad.positions[0] = make_pos(334, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 4.0, volume=0.6)
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.5, 2600.7), symbol_info=xauusd_info())
        assert om._partial_closed_tickets.get(334, False) is True


class TestS105InstrumentScaledProtection:
    def test_min_step_scales_by_point_gold_identical(self):
        om = manager()
        prot = om._protection
        assert prot._effective_min_step(xauusd_info()) == pytest.approx(0.20)
        assert prot._effective_min_step(eurusd_info()) == pytest.approx(0.001)
        assert prot._effective_min_step(None) == pytest.approx(0.20)

    def test_fx_sl_improvement_below_old_constant_now_sends(self):
        """A 0.5-pip EURUSD trail step was blocked by the 0.20 price-unit gate."""
        ad = MockAdapter()
        om = manager(ad)
        assert om._protection._should_modify_sl(9, 1.10005, eurusd_info()) is True
        om._last_modify_sl[9] = 1.10000
        assert om._protection._should_modify_sl(9, 1.10005, eurusd_info()) is False  # below 0.001
        assert om._protection._should_modify_sl(9, 1.10150, eurusd_info()) is True

    def test_be_lock_scales_by_point_gold_identical(self):
        om = manager()
        assert om._protection._effective_be_lock(xauusd_info()) == pytest.approx(0.25)
        assert om._protection._effective_be_lock(eurusd_info()) == pytest.approx(0.001)

    def test_atr_trailing_distance_not_destroyed_on_fx(self):
        """EURUSD ATR 0.001 x 1.15 must survive (was rounded to 0.0)."""
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(55, "EURUSD", OrderType.BUY, 1.1000, 1.0950, 1.1100, 12.0)
        ad.positions = [pos]
        om._initial_risks[55] = 50.0
        om._last_modify_sl[55] = 1.09500
        ok = om._protection.apply_atr_trailing_stop(
            pos, price_current=1.1050, atr=0.0010, symbol_info=eurusd_info(),
            min_stop_gap=0.0002,
        )
        assert ok is True
        (_, new_sl, _), = ad.modifications[-1:]
        assert new_sl == pytest.approx(1.1050 - 0.00115, abs=2e-5)


class TestS106PartialVolumeRules:
    def _plan(self):
        from nexus_scalp.execution.order_manager import ExecutionPlan

        return ExecutionPlan(
            action="PARTIAL_CLOSE", scenario="S32_HIGH_PROFIT_SCALE_OUT",
            ticket=66, symbol="BTCUSD", rule_target_sl=0.0, mechanism=None,
        )

    def test_sub_cent_volume_step_never_sends_zero_volume(self):
        info = SymbolInfo(
            symbol="BTCUSD", digits=2, point=0.01, tick_size=0.01,
            tick_value=1.0, volume_min=0.001, volume_max=10.0, volume_step=0.001,
            stops_level=0, freeze_level=0, trade_contract_size=1.0,
        )
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(66, "BTCUSD", OrderType.BUY, 60000.0, 59000.0, 62000.0, 10.0, volume=0.005)
        ad.positions = [pos]
        om._execute_position_action(
            plan=self._plan(), pos=pos, ticket=66, now=datetime.now(UTC),
            atr=100.0, spread=1.0, min_stop_gap=0.0, price_current=60100.0,
            rule_target_sl=0.0, hold_score=80, protection=om.get_protection_state(66),
            symbol_info=info, current_tick=make_tick("BTCUSD", 60100.0, 60101.0),
            scenario="S32", action="PARTIAL_CLOSE",
        )
        assert ad.closed, "a valid partial must execute"
        (_, vol), = ad.closed[-1:]
        assert vol and vol > 0.0
        assert abs(round(vol / 0.001) * 0.001 - vol) < 1e-9, "volume must stay step-aligned"

    def test_inexpressible_partial_is_skipped_not_zero(self):
        info = SymbolInfo(
            symbol="BTCUSD", digits=2, point=0.01, tick_size=0.01,
            tick_value=1.0, volume_min=0.004, volume_max=10.0, volume_step=0.001,
            stops_level=0, freeze_level=0, trade_contract_size=1.0,
        )
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(67, "BTCUSD", OrderType.BUY, 60000.0, 59000.0, 62000.0, 10.0, volume=0.005)
        ad.positions = [pos]
        om._execute_position_action(
            plan=self._plan(), pos=pos, ticket=67, now=datetime.now(UTC),
            atr=100.0, spread=1.0, min_stop_gap=0.0, price_current=60100.0,
            rule_target_sl=0.0, hold_score=80, protection=om.get_protection_state(67),
            symbol_info=info, current_tick=make_tick("BTCUSD", 60100.0, 60101.0),
            scenario="S32", action="PARTIAL_CLOSE",
        )
        # 0.005 x 0.5 = 0.0025 -> floored 0.002 < volume_min 0.004 -> SKIP
        assert ad.closed == [], "must never send below-minimum/0-volume close"


class TestS108StateRetention:
    def test_cleanup_releases_message_ids_snapshots_and_protection_ledger(self):
        om = manager()
        om._order_message_ids[77] = 1234
        om._entry_setup_snapshots[77] = {"k": 1}
        st = om.get_protection_state(77)
        st.close_requested = True
        assert om._is_closed_ticket(77) is True
        om._cleanup_ticket_state(77)
        assert 77 not in om._order_message_ids
        assert 77 not in om._entry_setup_snapshots
        assert 77 not in om._protection_ledger
        assert om._is_closed_ticket(77) is False, (
            "a reused ticket id must start clean (no inherited close_requested)"
        )


class TestC3LifecycleAttacks:
    def test_disconnect_mid_close_keeps_ticket_tracked(self):
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(88, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, -5.0)
        ad.positions = [pos]
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.0, 2600.2), symbol_info=xauusd_info())
        ad.raise_on_close = True
        from nexus_scalp.execution.order_manager import ExecutionPlan

        om._execute_position_action(
            plan=ExecutionPlan(action="CLOSE", scenario="S10", ticket=88,
                               symbol="XAUUSD", rule_target_sl=0.0, mechanism=None),
            pos=pos, ticket=88, now=datetime.now(UTC), atr=5.0, spread=0.2,
            min_stop_gap=0.1, price_current=2599.0, rule_target_sl=0.0,
            hold_score=5, protection=om.get_protection_state(88),
            symbol_info=xauusd_info(), current_tick=make_tick("XAUUSD", 2599.0, 2599.2),
            scenario="S10", action="CLOSE",
        )
        assert 88 not in om._closed_tickets or not om._closed_tickets.get(88, False)
        assert 88 in om._entry_timestamps, "raised close must leave the ticket tracked"

    def test_manual_sl_edit_detected_and_entry_sl_frozen(self):
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(99, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 3.0)
        ad.positions = [pos]
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.0, 2600.2), symbol_info=xauusd_info())
        entry_sl_before = om._entry_sls[99]
        # Operator moves the stop on the broker terminal.
        ad.positions[0] = make_pos(99, "XAUUSD", OrderType.BUY, 2600.0, 2595.0, 2650.0, 3.0)
        om.manage_active_positions("XAUUSD", make_tick("XAUUSD", 2600.5, 2600.7), symbol_info=xauusd_info())
        assert om._last_modify_sl[99] == pytest.approx(2595.0), "broker SL must win"
        assert om._entry_sls[99] == pytest.approx(entry_sl_before), "entry SL stays frozen"

    def test_duplicate_manage_pass_single_partial_close(self):
        ad = MockAdapter()
        om = manager(ad)
        pos = make_pos(91, "XAUUSD", OrderType.BUY, 2600.0, 2590.0, 2650.0, 50.0, volume=1.0)
        ad.positions = [pos]
        from nexus_scalp.execution.order_manager import ExecutionPlan

        for _ in range(3):
            cur = ad.positions[0] if ad.positions else pos
            om._execute_position_action(
                plan=ExecutionPlan(action="PARTIAL_CLOSE", scenario="S32",
                                   ticket=91, symbol="XAUUSD", rule_target_sl=0.0,
                                   mechanism=None),
                pos=cur, ticket=91, now=datetime.now(UTC), atr=5.0, spread=0.2,
                min_stop_gap=0.1, price_current=2650.0, rule_target_sl=0.0,
                hold_score=80, protection=om.get_protection_state(91),
                symbol_info=xauusd_info(), current_tick=make_tick("XAUUSD", 2650.0, 2650.2),
                scenario="S32", action="PARTIAL_CLOSE",
            )
        assert len([c for c in ad.closed if c[0] == 91]) == 1, "one scale-out only"

    def test_stop_freeze_restriction_blocks_invalid_be(self):
        """BE target inside the broker stop gap must NOT be sent."""
        ad = MockAdapter()
        om = manager(ad)
        from nexus_scalp.execution.order_manager import ExecutionPlan

        # price barely above entry: any BE lock at entry+0.25 sits inside the
        # min_stop_gap when stops_level is huge.
        info = SymbolInfo(
            symbol="XAUUSD", digits=2, point=0.01, tick_size=0.01,
            tick_value=1.0, volume_min=0.01, volume_max=50.0, volume_step=0.01,
            stops_level=100000, freeze_level=0, trade_contract_size=100.0,
        )
        pos = make_pos(92, "XAUUSD", OrderType.BUY, 2600.00, 2590.0, 2650.0, 1.0)
        ad.positions = [pos]
        om._execute_position_action(
            plan=ExecutionPlan(action="BREAK_EVEN", scenario="S47", ticket=92,
                               symbol="XAUUSD", rule_target_sl=0.0, mechanism=None),
            pos=pos, ticket=92, now=datetime.now(UTC), atr=5.0, spread=0.2,
            min_stop_gap=1000.0, price_current=2600.50, rule_target_sl=0.0,
            hold_score=60, protection=om.get_protection_state(92),
            symbol_info=info, current_tick=make_tick("XAUUSD", 2600.50, 2600.70),
            scenario="S47", action="BREAK_EVEN",
        )
        assert ad.modifications == [], "invalid-stop BE modify must not be sent"
