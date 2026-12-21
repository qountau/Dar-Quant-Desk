"""Mandatory live-runtime scenarios (FIXTURE adapter — never broker activity).

Covers: partial fills, rejected orders + execution-ledger evidence, SL/TP
protection (single credit), restart recovery with no double credit, scanner
transient-failure recovery, and decision dedup + signal expiry/re-arm.
"""

import asyncio
import os
import time
from types import SimpleNamespace

os.environ.setdefault("NEXUS_PAPER_PERSIST", "0")

from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner
from nexus_scalp.execution.order_manager import OrderType
from nexus_scalp.signals.decision_dedup import ReplayDecisionDedup

try:
    from nexus_scalp.execution.order_manager import ActionType
except Exception:  # pragma: no cover - defensive import
    ActionType = SimpleNamespace(BUY="BUY", SELL="SELL")


def _open(paper, *, volume=0.5, sl_factor=0.99, tp_factor=1.02):
    px = float(paper.get_tick("XAUUSD").bid)
    ticket = paper._open_simulated_position(
        symbol="XAUUSD",
        order_type=OrderType.BUY,
        volume=volume,
        price=px,
        stop_loss=px * sl_factor,
        take_profit=px * tp_factor,
        magic=666001,
    )
    return ticket, px


# ---------------------------------------------------------------- partial fills
def test_partial_close_credits_proportionally_then_full_close():
    paper = PaperMT5Adapter(symbol="XAUUSD")
    paper.connect()
    ticket, px = _open(paper, volume=0.5)
    assert ticket
    bal0 = float(paper.balance)
    assert paper.close_position(ticket, volume=0.2) is True  # partial
    remaining = [p for p in paper._positions if p.ticket == ticket]
    assert len(remaining) == 1 and abs(float(remaining[0].volume) - 0.3) < 1e-6
    bal1 = float(paper.balance)
    assert bal1 != bal0  # partial credit happened
    assert ticket not in paper._closed_tickets  # not fully closed yet
    assert paper.close_position(ticket) is True  # full close of remainder
    assert not [p for p in paper._positions if p.ticket == ticket]
    assert int(ticket) in paper._closed_tickets
    bal2 = float(paper.balance)
    assert bal2 != bal1
    assert paper.close_position(ticket) is False  # third close refused
    assert float(paper.balance) == bal2


# ------------------------------------------------------------ rejected orders
def test_rejected_orders_return_zero_and_record_ledger():
    paper = PaperMT5Adapter(symbol="XAUUSD")
    paper.connect()
    bal0 = float(paper.balance)
    n0 = len(paper.get_execution_ledger())
    # invalid size
    t1 = paper._open_simulated_position(
        symbol="XAUUSD",
        order_type=OrderType.BUY,
        volume=0.0,
        price=2000.0,
        stop_loss=1900.0,
        take_profit=2100.0,
        magic=666002,
    )
    # margin/contract refusal (absurd size)
    t2 = paper._open_simulated_position(
        symbol="XAUUSD",
        order_type=OrderType.BUY,
        volume=1000.0,
        price=float(paper.get_tick("XAUUSD").bid),
        stop_loss=0.0,
        take_profit=0.0,
        magic=666003,
    )
    assert not t1 and not t2  # refusals, never fake tickets
    assert float(paper.balance) == bal0  # no money moved
    assert not [p for p in paper._positions if p.magic in {666002, 666003}]
    entries = list(paper.get_execution_ledger())
    assert len(entries) > n0  # refusals are recorded
    tail = entries[-2:]
    for e in tail:
        joined = " ".join(f"{k}={v}" for k, v in e.items()).lower()
        assert (
            "reject" in joined or "refus" in joined or "invalid" in joined or "margin" in joined
        ), e


# --------------------------------------------------------- SL/TP protection
def _fake_tick(bid, ask=None, symbol="XAUUSD"):
    return SimpleNamespace(
        symbol=symbol,
        bid=float(bid),
        ask=float(ask if ask is not None else bid + 0.01),
        volume=0.0,
        timestamp=None,
    )


def test_sl_and_tp_close_exactly_once():
    paper = PaperMT5Adapter(symbol="XAUUSD")
    paper.connect()
    # TP scenario: BUY with tight tp, tick gapped above tp
    t_tp, px = _open(paper, volume=0.5, tp_factor=1.001)
    assert t_tp
    bal0 = float(paper.balance)
    tp_level = px * 1.001
    events = paper.process_tick_execution(_fake_tick(tp_level + 5.0))
    assert any(e.get("event") == "TP_HIT" and e.get("ticket") == t_tp for e in events), events
    bal1 = float(paper.balance)
    assert bal1 != bal0
    # same tick again -> no second credit (already-fired guard + close lock)
    paper.process_tick_execution(_fake_tick(tp_level + 5.0))
    assert float(paper.balance) == bal1

    # SL scenario: BUY with sl below, tick gapped below sl
    t_sl, px2 = _open(paper, volume=0.5, sl_factor=0.999)
    assert t_sl
    bal2 = float(paper.balance)
    events2 = paper.process_tick_execution(_fake_tick(px2 * 0.999 - 5.0))
    assert any(e.get("event") == "SL_HIT" and e.get("ticket") == t_sl for e in events2), events2
    bal3 = float(paper.balance)
    assert bal3 != bal2
    paper.process_tick_execution(_fake_tick(px2 * 0.999 - 5.0))
    assert float(paper.balance) == bal3


# ------------------------------------------------------- restart recovery
def test_restart_recovery_restores_positions_and_never_double_credits(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXUS_PAPER_PERSIST", "1")
    monkeypatch.setenv("NEXUS_DATA_ROOT", str(tmp_path))
    p1 = PaperMT5Adapter(symbol="XAUUSD")
    p1.connect()
    ticket, px = _open(p1, volume=0.5)
    assert ticket
    bal_open = float(p1.balance)

    # restart 1: position and balance survive
    p2 = PaperMT5Adapter(symbol="XAUUSD")
    p2.connect()
    assert any(p.ticket == ticket for p in p2._positions), "position lost on restart"
    assert round(float(p2.balance), 2) == round(bal_open, 2)
    assert p2.close_position(ticket) is True
    bal_closed = float(p2.balance)

    # restart 2: the closed ticket must NEVER re-credit
    p3 = PaperMT5Adapter(symbol="XAUUSD")
    p3.connect()
    assert p3.close_position(ticket) is False
    assert round(float(p3.balance), 2) == round(bal_closed, 2)
    assert int(ticket) in p3._closed_tickets


# ------------------------------------------------- scanner failure recovery
class FlakyAdapter:
    def __init__(self):
        self.down = True

    def _list_broker_symbols(self):
        return ["EURUSDm", "XAUUSDm"]

    def resolve_symbol(self, name):
        return name[:-1] if name.endswith("m") else name

    def get_symbol_info(self, name):
        return {
            "digits": 5,
            "contract_size": 100000,
            "volume_min": 0.01,
            "volume_step": 0.01,
            "volume_max": 5.0,
            "trade_mode": 4,
        }

    def get_broker_tick(self, sym):
        if self.down:
            raise ConnectionError("broker feed down")
        return {"bid": 1.10, "ask": 1.10010, "timestamp": 1700000000.0}


def test_scanner_survives_transient_failure_and_recovers():
    ad = FlakyAdapter()
    sc = MultiInstrumentScanner(ad)
    sc.discover()
    r1 = asyncio.run(sc.scan_cycle(ad.get_broker_tick))
    assert isinstance(r1.get("cycle_ms"), float)  # cycle survives the outage
    assert all(st.last_tick is None for st in sc.registry.values())
    ad.down = False
    r2 = asyncio.run(sc.scan_cycle(ad.get_broker_tick))
    assert all(st.last_tick is not None for st in sc.registry.values())
    assert isinstance(r2.get("cycle_ms"), float)


# ------------------------------------------------- decision dedup + expiry
def _proposal(rid, price=2000.0):
    return SimpleNamespace(
        request_id=rid,
        action=ActionType.BUY,
        symbol="XAUUSD",
        proposed_entry=price,
        stop_loss=price - 10.0,
        take_profit=price + 20.0,
        volume=0.5,
        generated_at=None,
        magic=12345,
    )


def test_decision_dedup_blocks_repeat_and_expires():
    dd = ReplayDecisionDedup(max_idle_sec=0.25)
    p = _proposal("RID-1")
    v1 = dd.check(p)
    assert v1.duplicate is False
    v2 = dd.check(_proposal("RID-2", price=2000.0))  # same intent, new rid
    assert v2.duplicate is True  # fingerprint-level dedup
    time.sleep(0.35)  # idle window elapses -> re-arm
    v3 = dd.check(_proposal("RID-3", price=2000.0))
    assert v3.duplicate is False
    v4 = dd.check(_proposal("RID-4", price=2050.0))  # different price = new intent
    assert v4.duplicate is False
