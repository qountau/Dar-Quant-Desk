"""Scanner<->engine interlink tests (FIXTURE engine/adapter — never broker data)."""

import asyncio
from types import SimpleNamespace
from typing import ClassVar

from nexus_scalp.application.live import scanner_integration as si
from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner


class FixtureBrokerAdapter:
    CATALOG: ClassVar[list[str]] = ["EURUSDm", "GBPUSDm", "XAUUSDm"]

    def _list_broker_symbols(self):
        return list(self.CATALOG)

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
        return {"bid": 1.10, "ask": 1.10010, "timestamp": 1700000000.0}

    def get_account_snapshot(self):
        return {"equity": 10000.0, "balance": 10000.0}


class _Policy:
    enabled_symbols: ClassVar[list[str]] = ["XAUUSD"]


class StubEngine:
    def __init__(self, fail_for=None):
        self.adapter = FixtureBrokerAdapter()
        # SECTION 1 (mandate D): empty enabled_symbols = NO operator scope —
        # the active universe is the broker catalogue (per-instance, so the
        # govern write-back never leaks across tests).
        self.config = SimpleNamespace(
            execution=SimpleNamespace(enabled_symbols=[]), multi_symbol=SimpleNamespace()
        )
        self.signal_policy = SimpleNamespace(enabled_symbols=["XAUUSD"])
        self.calls = []
        self.fail_for = fail_for or set()

    def _process_tick_pipeline(self, tick, account):
        sym = tick["symbol"] if isinstance(tick, dict) else tick.symbol
        self.calls.append(sym)
        if sym in self.fail_for:
            raise RuntimeError("pipeline exploded for " + sym)


def test_govern_universe_expands_enabled_symbols_and_policy():
    eng = StubEngine()
    sc = MultiInstrumentScanner(eng.adapter)
    rep = si.govern_universe(eng, sc)
    assert rep["discovered"] == 3 and rep["eligible"] == 3
    # governed union: original + discovered broker symbols + canonicals
    assert set(eng.config.execution.enabled_symbols) >= {"XAUUSD", "EURUSDm", "XAUUSDm"}
    assert eng.signal_policy.enabled_symbols == eng.config.execution.enabled_symbols


def test_scan_and_feed_uses_existing_pipeline_per_symbol():
    eng = StubEngine()
    sc = MultiInstrumentScanner(eng.adapter)
    si.govern_universe(eng, sc)
    rep = asyncio.run(si.scan_and_feed(eng, sc))
    assert rep["feed"]["fed"] == 3
    assert sorted(eng.calls) == ["EURUSDm", "GBPUSDm", "XAUUSDm"]
    assert set(rep["feed"]["pipeline_ms"]) == set(FixtureBrokerAdapter.CATALOG)
    assert isinstance(rep["cycle_ms"], float)


def test_feed_failure_is_reported_never_fatal():
    eng = StubEngine(fail_for={"GBPUSDm"})
    sc = MultiInstrumentScanner(eng.adapter)
    si.govern_universe(eng, sc)
    rep = asyncio.run(si.scan_and_feed(eng, sc))
    assert rep["feed"]["fed"] == 2
    assert "GBPUSDm" in rep["feed"]["errors"]
    assert sorted(eng.calls) == ["EURUSDm", "GBPUSDm", "XAUUSDm"]


def test_scan_and_feed_honest_without_account():
    eng = StubEngine()
    sc = MultiInstrumentScanner(eng.adapter)
    si.govern_universe(eng, sc)
    asyncio.run(si.scan_and_feed(eng, sc, account=None))
    # stub adapter HAS a snapshot -> account resolved; force the no-account path:
    eng2 = StubEngine()
    eng2.adapter.get_account_snapshot = None  # getattr finds it otherwise
    sc2 = MultiInstrumentScanner(eng2.adapter)
    si.govern_universe(eng2, sc2)
    rep2 = asyncio.run(si.scan_and_feed(eng2, sc2))
    assert rep2["feed"]["skipped_no_account"] == 3
    assert eng2.calls == []
