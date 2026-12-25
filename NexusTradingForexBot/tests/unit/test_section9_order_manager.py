"""SECTION 09 — OrderManager / broker-execution regression pins (tests-only).

Isolated fake-MT5 units: NO real broker, NO orders. Pins the C1 repairs:
S9-1 write-path broker-spelling resolution + dual-name ambiguous-fill probe;
S9-3 send_order uncertain-outcome recovery; S9-2 executor-agent fail-closed
broker-mutation seam; S9-4 gateway mutations deny-by-default; S9-5 one-
pending-per-symbol semantics (pinned as CURRENT behavior).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


class FakeMT5:
    """Capturing fake for the MetaTrader5 module surface the adapter uses."""

    ORDER_TYPE_BUY = 0
    ORDER_TYPE_SELL = 1
    ORDER_TYPE_BUY_LIMIT = 2
    ORDER_TYPE_SELL_LIMIT = 3
    ORDER_TYPE_BUY_STOP = 4
    ORDER_TYPE_SELL_STOP = 5
    TRADE_ACTION_DEAL = 1
    TRADE_ACTION_PENDING = 5
    TRADE_ACTION_REMOVE = 2
    ORDER_TIME_GTC = 0
    ORDER_FILLING_FOK = 0
    ORDER_FILLING_IOC = 1
    ORDER_FILLING_RETURN = 2
    TRADE_RETCODE_DONE = 10009

    def __init__(self):
        self.sent: list[dict] = []
        self.asked_symbols: list[str] = []
        self.ours: dict[str, list] = {}
        self.send_result = SimpleNamespace(retcode=10009, order=777, price=1.1002, comment="ok")

    def symbol_info(self, name):
        self.asked_symbols.append(name)
        return SimpleNamespace(
            visible=True,
            margins_min=0.0,
            trade_stops_level=10,
            freeze_level=10,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            point=0.00001,
            digits=5,
            filling_mode=self.ORDER_FILLING_FOK,
        )

    def symbol_info_tick(self, name):
        self.asked_symbols.append(name)
        return SimpleNamespace(bid=1.1000, ask=1.1002)

    def symbol_select(self, *_a, **_k):
        return True

    def positions_get(self, symbol=None):
        if symbol is not None:
            self.asked_symbols.append(symbol)
        return self.ours.get(symbol, [])

    def orders_get(self, symbol=None):
        return ()

    def order_check(self, request):
        return SimpleNamespace(retcode=0, comment="ok")

    def order_send(self, request):
        self.sent.append(dict(request))
        return self.send_result

    def last_error(self):
        return (0, "no error")


@pytest.fixture()
def adapter(monkeypatch):
    from nexus_scalp.adapters.mt5 import mt5_adapter as mod

    fake = FakeMT5()
    monkeypatch.setattr(mod, "mt5", fake, raising=False)
    ad = object.__new__(mod.DirectMT5Adapter)
    monkeypatch.setattr(ad, "_assert_connected", lambda: None)
    monkeypatch.setattr(ad, "_magic", 234000, raising=False)
    monkeypatch.setattr(ad, "_owns_position", lambda p: True)
    monkeypatch.setattr(
        ad, "_resolved_symbol", lambda sym: {"EURUSD": "EURUSDm"}.get(sym, sym)
    )
    return ad, fake


class TestS91WritePathSymbolResolution:
    def test_send_order_uses_resolved_broker_spelling(self, adapter):
        from nexus_scalp.ports.mt5_port import OrderType, TradeOrder

        ad, fake = adapter
        order = TradeOrder(
            order_id="s9-pin",
            symbol="EURUSD",
            order_type=OrderType.BUY,
            volume=0.01,
            price=1.1002,
            stop_loss=1.0950,
            take_profit=1.1100,
            magic_number=234000,
            comment="s9",
        )
        assert ad.send_order(order) is True
        assert fake.sent and fake.sent[0]["symbol"] == "EURUSDm"

    def test_execute_market_order_uses_resolved_broker_spelling(self, adapter):
        from nexus_scalp.ports.mt5_port import OrderType

        ad, fake = adapter
        ticket = ad.execute_market_order(
            symbol="EURUSD",
            order_type=OrderType.BUY,
            volume=0.01,
            price=1.1002,
            stop_loss=1.0950,
            take_profit=1.1100,
            comment="s9",
        )
        assert ticket == 777
        assert fake.sent and fake.sent[0]["symbol"] == "EURUSDm"

    def test_execute_market_order_ambiguous_fill_probes_both_names(self, adapter):
        """A fill recorded under the CALLER's raw spelling must be found
        even when the broker-spelling probe is empty (dual-name check)."""
        from nexus_scalp.ports.mt5_port import OrderType

        ad, fake = adapter
        fake.send_result = SimpleNamespace(retcode=10019, order=0, price=0.0, comment="nope")
        fake.ours["EURUSD"] = [SimpleNamespace(ticket=888, magic=234000)]
        fake.ours["EURUSDm"] = []
        ticket = ad.execute_market_order(
            symbol="EURUSD",
            order_type=OrderType.BUY,
            volume=0.01,
            price=1.1002,
            stop_loss=1.0950,
            take_profit=1.1100,
            comment="s9",
        )
        assert ticket == 888, "ambiguous fill under raw spelling must be recovered"


class TestS93SendOrderUncertainRecovery:
    def test_send_order_ambiguous_fill_not_false_failure(self, adapter):
        from nexus_scalp.ports.mt5_port import OrderType, TradeOrder

        ad, fake = adapter
        fake.send_result = SimpleNamespace(retcode=10019, order=0, price=0.0, comment="nope")
        fake.ours["EURUSDm"] = [SimpleNamespace(ticket=999, magic=234000)]
        order = TradeOrder(
            order_id="s9-pin",
            symbol="EURUSD",
            order_type=OrderType.BUY,
            volume=0.01,
            price=1.1002,
            stop_loss=1.0950,
            take_profit=1.1100,
            magic_number=234000,
            comment="s9",
        )
        assert ad.send_order(order) is True, (
            "a fill must never be reported as FAILED (blind-retry invitation)"
        )

    def test_send_order_true_rejection_still_false(self, adapter):
        from nexus_scalp.ports.mt5_port import OrderType, TradeOrder

        ad, fake = adapter
        fake.send_result = SimpleNamespace(retcode=10019, order=0, price=0.0, comment="nope")
        order = TradeOrder(
            order_id="s9-pin",
            symbol="EURUSD",
            order_type=OrderType.BUY,
            volume=0.01,
            price=1.1002,
            stop_loss=1.0950,
            take_profit=1.1100,
            magic_number=234000,
            comment="s9",
        )
        assert ad.send_order(order) is False


class TestS92AgentCannotWriteAroundOrderManager:
    def _run_agent(self, monkeypatch, authorized: bool):
        from nexus_scalp.agents import executor_agent as ea

        monkeypatch.setattr(ea, "_broker_mutation_authorizer", None)
        calls: list = []

        class RecAdapter:
            stats = SimpleNamespace(mode="mt5", ok=True, errors=0)
            connected = True
            execution_mode = "MT5_DEMO"

            def execute_market_order(self, *a, **kw):
                calls.append((a, kw))
                return 777

        class RecStore:
            def query(self, *_a, **_k):
                return [{"verdict": "PASS", "notes": "{}"}]

            def get_state(self, *_a, **_k):
                return {
                    "mode": "MT5_DEMO",
                    "armed_by": None,
                    "armed_at": None,
                    "fingerprint": None,
                    "fingerprint_approved": False,
                }

            def execute(self, *_a, **_k):
                return 1

            def event(self, *_a, **_k):
                return None

        _rec = RecAdapter()
        agent = ea.ExecutorAgent(
            SimpleNamespace(
                adapter=_rec,
                status=SimpleNamespace(mode="MT5", ok=True, errors=0),
                require=lambda: (_rec, None),
            ),
            RecStore(),
        )
        setup = {
            "execution_mode": "MT5_DEMO",
            "symbol": "EURUSD",
            "side": "BUY",
            "volume": 0.01,
            "entry": 1.1002,
            "sl": 1.0950,
            "tp": 1.1100,
        }
        if authorized:
            ea.set_broker_mutation_authorizer(lambda setup, mode: True)
        try:
            out = agent.execute(setup, 1)
        finally:
            ea.set_broker_mutation_authorizer(None)
        return out, calls

    def test_broker_mutation_fail_closed_without_authorizer(self, monkeypatch):
        out, calls = self._run_agent(monkeypatch, authorized=False)
        assert calls == [], "agent must NOT reach the adapter's write method"
        assert out.get("ok") is False

    def test_broker_mutation_allowed_only_via_installed_authorizer(self, monkeypatch):
        out, calls = self._run_agent(monkeypatch, authorized=True)
        assert len(calls) == 1
        assert out.get("ok") is True


class TestS94GatewayMutationsDenyByDefault:
    def test_no_authorizer_means_no_mutation(self):
        from nexus_scalp.gateway import server

        cb = server._mutation_authorizer
        try:
            server.set_mutation_authorizer(None)
            assert server._mutation_authorized("SEND_ORDER", {}, None) is False
            assert server._mutation_authorized("CLOSE_POSITION", {}, None) is False
        finally:
            server.set_mutation_authorizer(cb)


class TestC3AttackScenarios:
    """C3 attack battery (safe isolated units — no real broker)."""

    def test_duplicate_pending_reused_not_resent(self, adapter, monkeypatch):
        """Ambiguous first send + server-side acceptance => retry must find the
        equivalent pending and reuse its ticket, never resend (no duplicate)."""
        ad, fake = adapter
        monkeypatch.setattr(ad, "cancel_all_pending_orders", lambda sym: None)
        monkeypatch.setattr(ad, "_validate_pending_request", lambda **kw: (True, []))
        monkeypatch.setattr(ad, "_find_equivalent_pending", lambda **kw: 555)
        fake.send_result = SimpleNamespace(retcode=10004, order=0, price=0.0, comment="requote")
        out = ad.place_pending_order(
            symbol="EURUSD",
            order_type="BUY_LIMIT",
            volume=0.01,
            price=1.0900,
            stop_loss=1.0850,
            take_profit=1.1000,
            comment="c3",
        )
        assert out == 555, "retry must reuse the server-side accepted order"
        assert ad._last_pending_reused is True
        assert len(fake.sent) == 1, "exactly one send — no blind duplicate retry"

    def test_invalid_volume_rejected(self, adapter):
        ad, _fake = adapter
        tick = SimpleNamespace(bid=1.1000, ask=1.1002)
        sym_info = SimpleNamespace(
            visible=True, margins_min=0.0, trade_stops_level=10, freeze_level=10,
            volume_min=0.01, volume_max=100.0, volume_step=0.01, point=0.00001,
            digits=5,
        )
        ok, reasons = ad._validate_pending_request(
            symbol="EURUSDm", order_type="BUY_LIMIT", price=1.0900,
            stop_loss=1.0850, take_profit=1.1000, volume=0.005,
            tick=tick, sym_info=sym_info,
        )
        assert ok is False and reasons

    def test_invalid_stop_rejected(self, adapter):
        ad, _fake = adapter
        tick = SimpleNamespace(bid=1.1000, ask=1.1002)
        sym_info = SimpleNamespace(
            visible=True, margins_min=0.0, trade_stops_level=100, freeze_level=10,
            volume_min=0.01, volume_max=100.0, volume_step=0.01, point=0.00001,
            digits=5,
        )
        # BUY_LIMIT SL 5 points below entry: inside trade_stops_level=100 points.
        ok, reasons = ad._validate_pending_request(
            symbol="EURUSDm", order_type="BUY_LIMIT", price=1.0900,
            stop_loss=1.08995, take_profit=1.1000, volume=0.01,
            tick=tick, sym_info=sym_info,
        )
        assert ok is False and reasons

    def test_disconnect_mid_send_fails_loud_not_false_success(self, adapter, monkeypatch):
        from nexus_scalp.ports.mt5_port import OrderType, TradeOrder

        ad, fake = adapter

        def boom(_req):
            raise ConnectionError("broker link lost mid-send")

        monkeypatch.setattr(fake, "order_send", boom)
        order = TradeOrder(
            order_id="c3-disc", symbol="EURUSD", order_type=OrderType.BUY,
            volume=0.01, price=1.1002, stop_loss=1.0950, take_profit=1.1100,
            magic_number=234000, comment="c3",
        )
        with pytest.raises(ConnectionError):
            ad.send_order(order)


class TestS95PendingPlacementSemantics:
    def test_pending_placement_cancels_symbol_pendings_first(self, adapter, monkeypatch):
        """PINNED CURRENT SEMANTIC (S9-5, recorded not changed): placing a
        pending order first cancels ALL of our pendings for that symbol."""
        ad, fake = adapter
        order_seq: list[str] = []
        monkeypatch.setattr(
            ad,
            "cancel_all_pending_orders",
            lambda sym: order_seq.append(("cancel", sym)),
        )
        monkeypatch.setattr(
            ad, "_find_equivalent_pending", lambda req: None
        )
        monkeypatch.setattr(ad, "_validate_pending_request", lambda **kw: (True, []))
        real_send = fake.order_send

        def send(request):
            order_seq.append(("send", request["symbol"]))
            return real_send(request)

        monkeypatch.setattr(fake, "order_send", send)

        out = ad.place_pending_order(
            symbol="EURUSD",
            order_type="BUY_LIMIT",
            volume=0.01,
            price=1.0900,
            stop_loss=1.0850,
            take_profit=1.1000,
            comment="s9",
        )
        assert out, "pending placement should succeed against fake broker"
        assert order_seq[0] == ("cancel", "EURUSDm"), (
            "pending placement must cancel our symbol pendings first (pinned semantics)"
        )
        assert ("send", "EURUSDm") in order_seq
