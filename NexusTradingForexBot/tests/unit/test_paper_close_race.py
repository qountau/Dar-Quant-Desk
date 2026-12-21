"""DL-009 regression: concurrent closes of one ticket credit exactly once.

FIXTURE adapter state (NEXUS_PAPER_PERSIST=0) — never broker activity.
"""

import os
import threading

os.environ.setdefault("NEXUS_PAPER_PERSIST", "0")

from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
from nexus_scalp.execution.order_manager import OrderType


def _open_one(paper):
    px = float(paper.get_tick("XAUUSD").bid)
    ticket = paper._open_simulated_position(
        symbol="XAUUSD",
        order_type=OrderType.BUY,
        volume=0.5,
        price=px,
        stop_loss=px * 0.99,
        take_profit=px * 1.02,
        magic=777001,
    )
    assert ticket, "fixture open refused"
    return ticket


def test_concurrent_manual_closes_credit_exactly_once():
    paper = PaperMT5Adapter(symbol="XAUUSD")
    paper.connect()
    ticket = _open_one(paper)
    balance_before = float(paper.balance)

    results: list[bool] = []
    lock = threading.Lock()

    def closer():
        ok = paper.close_position(ticket)
        with lock:
            results.append(ok)

    threads = [threading.Thread(target=closer) for _ in range(24)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sum(1 for r in results if r) == 1, f"close credited more than once: {results}"
    delta = float(paper.balance) - balance_before
    assert delta != 0.0  # the one legitimate credit happened
    assert len([p for p in paper._positions if p.ticket == ticket]) == 0
    assert int(ticket) in paper._closed_tickets


def test_sequential_double_close_never_double_credits():
    paper = PaperMT5Adapter(symbol="XAUUSD")
    paper.connect()
    ticket = _open_one(paper)
    balance_before = float(paper.balance)
    assert paper.close_position(ticket) is True
    mid = float(paper.balance)
    assert paper.close_position(ticket) is False
    assert float(paper.balance) == mid
    assert mid != balance_before
