"""WMT5-C1 regression pins (2026-12-25, found by the Windows-commissioning
selftest with the REAL production domain model).

Defect: multi_scanner._specs_dict() collected a ``contract_size`` ATTRIBUTE,
but every production adapter returns the domain SymbolInfo model whose field
is ``trade_contract_size`` -- so on every real adapter the specs dict lacked
contract_size and _structural_eligibility rejected EVERY instrument as
BAD_CONTRACT_SIZE (empty active universe at boot). Invisible to the suite
because scanner tests used dict fixtures with a literal "contract_size" key.

These tests pin the repaired name binding through the REAL production model
and adapter-shaped seams (fixture adapter labelled FIXTURE).
"""

from __future__ import annotations

from nexus_scalp.application.live.multi_scanner import (
    MultiInstrumentScanner,
    _specs_dict,
)
from nexus_scalp.domain.models import SymbolInfo


def _real_symbol_info(name: str = "EURUSD", size: float = 100000.0) -> SymbolInfo:
    """The EXACT model every production adapter returns from get_symbol_info."""
    return SymbolInfo(
        symbol=name, digits=5, point=1e-5, tick_size=1e-5, tick_value=1.0,
        volume_min=0.01, volume_max=100.0, volume_step=0.01, stops_level=0,
        freeze_level=0, trade_contract_size=size, currency_profit="USD",
    )


class _ZeroSizeInfo:
    """Model-shaped object whose contract size is genuinely zero/absent."""

    def __init__(self, name: str, size: float = 0.0) -> None:
        self.symbol = name
        self.digits = 5
        self.point = 1e-5
        self.tick_size = 1e-5
        self.tick_value = 1.0
        self.volume_min = 0.01
        self.volume_max = 100.0
        self.volume_step = 0.01
        self.stops_level = 0
        self.freeze_level = 0
        self.trade_contract_size = size


class TestSpecsDictBindsRealSymbolInfoModel:
    def test_symbolinfo_model_contract_size_is_bound(self) -> None:
        sp = _specs_dict(_real_symbol_info())
        assert sp.get("contract_size") == 100000.0  # WMT5-C1 pin
        assert sp.get("digits") == 5

    def test_dict_transport_alias_is_bound_too(self) -> None:
        sp = _specs_dict({"digits": 5, "trade_contract_size": 100.0})
        assert sp.get("contract_size") == 100.0

    def test_genuinely_missing_size_still_fails_closed(self) -> None:
        """The BAD_CONTRACT_SIZE gate itself is UNCHANGED -- a real zero/missing
        size must still be rejected (this repair is not a weakening)."""
        sp = _specs_dict(_ZeroSizeInfo("BROKEN", 0.0))
        assert float(sp.get("contract_size") or 0) <= 0
        sp2 = _specs_dict(object())  # model with NO size fields at all
        assert float(sp2.get("contract_size") or 0) <= 0


class _ModelAdapter:
    """FIXTURE-labelled adapter returning the REAL SymbolInfo model shape."""

    def __init__(self, sizes: dict[str, float]) -> None:
        self._sizes = sizes

    def get_symbol_catalog(self):
        return [{"name": n} for n in self._sizes]

    def get_symbol_info(self, name: str):
        if name not in self._sizes:
            raise RuntimeError("unknown")
        size = self._sizes[name]
        if size <= 0:
            return _ZeroSizeInfo(name, size)
        return _real_symbol_info(name, size)

    def get_last_tick(self, symbol: str):
        from datetime import UTC, datetime

        from nexus_scalp.domain.models import TickData

        return TickData(symbol=symbol, timestamp=datetime.now(UTC), bid=1.1, ask=1.1002)


class TestScannerAdmitsInstrumentsWithRealModelShape:
    def test_discovery_admits_real_symbolinfo_instruments(self) -> None:
        sc = MultiInstrumentScanner(_ModelAdapter({"EURUSD": 100000.0, "XAUUSD": 100.0}))
        rep = sc.discover()
        assert rep["eligible"] == 2, rep  # WMT5-C1: was 0 for EVERY adapter
        assert sc.registry["EURUSD"].specs["contract_size"] == 100000.0
        assert sc.registry["XAUUSD"].eligible is True

    def test_zero_contract_size_still_rejected_bad_contract_size(self) -> None:
        sc = MultiInstrumentScanner(_ModelAdapter({"BROKEN": 0.0, "EURUSD": 100000.0}))
        rep = sc.discover()
        assert rep["eligible"] == 1
        assert sc.registry["BROKEN"].eligible is False
        assert rep["ineligible"].get("BROKEN") == "BAD_CONTRACT_SIZE"
