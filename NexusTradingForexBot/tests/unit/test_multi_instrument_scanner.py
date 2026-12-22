"""Multi-instrument scanner tests + RGC-001 exposure-governance coupling.

ALL broker data here is FIXTURE data (class name says so). Fixtures are never
presented as authentic broker activity.
"""

import asyncio
from typing import ClassVar

from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner


class FixtureBrokerAdapter:
    """Labeled fixture: simulates an MT5 adapter catalogue (NOT broker data)."""

    CATALOG: ClassVar[list[str]] = ["EURUSDm", "GBPUSDm", "XAUUSDm", "USDJPYm", "XAUUSD.a"]

    def _list_broker_symbols(self):
        return list(self.CATALOG)

    def resolve_symbol(self, name: str) -> str:
        return name[:-1] if name.endswith("m") else name.split(".", maxsplit=1)[0]

    def get_symbol_info(self, name: str):
        xau = "XAU" in name
        return {
            "digits": 2 if xau else (3 if "JPY" in name else 5),
            "contract_size": 100 if xau else 100000,
            "tick_size": 0.01 if xau else 0.00001,
            "tick_value": 1.0,
            "volume_min": 0.01,
            "volume_step": 0.01,
            "volume_max": 5.0,
            "trade_mode": 4,
        }


def _tick(bid, ask):
    return {"bid": bid, "ask": ask, "timestamp": 1700000000.0}


def test_discovery_suffix_alias_and_no_merge():
    sc = MultiInstrumentScanner(FixtureBrokerAdapter())
    rep = sc.discover()
    assert rep["discovered"] == 5
    # original broker symbols preserved as primary keys
    assert set(sc.registry) == set(FixtureBrokerAdapter.CATALOG)
    # canonical identity resolved (suffix/prefix aware) but NEVER merged:
    assert sc.registry["XAUUSDm"].canonical == "XAUUSD"
    assert sc.registry["XAUUSD.a"].canonical == "XAUUSD"
    assert sc.registry["XAUUSDm"] is not sc.registry["XAUUSD.a"]
    assert sc.registry["XAUUSDm"].specs["contract_size"] == 100
    assert rep["eligible"] == 5


def test_per_instrument_state_isolation():
    sc = MultiInstrumentScanner(FixtureBrokerAdapter())
    sc.discover()
    sc.registry["EURUSDm"].regime = "TREND"
    sc.registry["EURUSDm"].signal_history.append({"s": 1})
    assert sc.registry["GBPUSDm"].regime == "UNKNOWN"
    assert len(sc.registry["GBPUSDm"].signal_history) == 0


def test_scan_cycle_concurrency_metrics_and_staleness():
    sc = MultiInstrumentScanner(FixtureBrokerAdapter(), concurrency=4, stale_after_sec=5.0)
    sc.discover()

    def fetch(sym):
        return None if sym == "GBPUSDm" else _tick(1.10, 1.10010)

    rep = asyncio.run(sc.scan_cycle(fetch))
    assert rep["queue_depth"] == 5
    assert "GBPUSDm" in rep["stale"]
    assert rep["dropped"] == 1
    assert isinstance(rep["cycle_ms"], float) and rep["cycle_ms"] >= 0
    assert set(rep["per_symbol_ms"]) == set(FixtureBrokerAdapter.CATALOG)
    # fresh instruments are eligible for monitoring; stale one drops out
    assert "EURUSDm" in sc.eligible_symbols()
    assert "GBPUSDm" not in sc.eligible_symbols()


def test_spread_gate_controls_execution_ready():
    sc = MultiInstrumentScanner(FixtureBrokerAdapter(), spread_caps={"XAU": 25.0, "FX": 8.0})
    sc.discover()
    sc.eligible_symbols()

    def fetch(sym):
        if sym == "XAUUSDm":
            return _tick(4400.0, 4401.0)  # $1 spread = 100 display pips > 25
        return _tick(1.10000, 1.10008)  # 0.8 pips OK

    asyncio.run(sc.scan_cycle(fetch))
    assert sc.registry["XAUUSDm"].execution_ready is False
    assert sc.registry["EURUSDm"].execution_ready is True


def test_registry_persistence_roundtrip(tmp_path):
    sc = MultiInstrumentScanner(FixtureBrokerAdapter())
    sc.discover()
    path = str(tmp_path / "registry.json")
    sc.save(path)
    sc2 = MultiInstrumentScanner(FixtureBrokerAdapter())
    assert sc2.load(path) == 5
    assert sc2.registry["XAUUSDm"].canonical == "XAUUSD"


def test_rgc001_exposure_constant_is_shared_by_both_gates():
    """Every enforcement point reads ONE shared engine-wide exposure constant
    (policy + dispatch). Value: MANDATE E (owner-approved 2026-12-22)
    RESOLVED the 1-vs-3 conflict -> 3 concurrent positions; pin updated
    together with the constant as this docstring requires (RGC-001
    addendum, docs/live_scalping/RISK_GOVERNANCE_DECISION_RECORD.md)."""
    from nexus_scalp.execution import order_manager as om
    from nexus_scalp.execution.lifecycle import dispatch as disp
    from nexus_scalp.signals import policy as pol

    assert pol.MAX_TOTAL_EXPOSURE == om.MAX_TOTAL_EXPOSURE  # single source of truth
    assert om.MAX_TOTAL_EXPOSURE == 3  # owner-resolved value (mandate E, 2026-12-22)
    hard_max, total = disp._om_dispatch_symbols()
    assert total == om.MAX_TOTAL_EXPOSURE and hard_max == om.HARD_MAX_LOTS
