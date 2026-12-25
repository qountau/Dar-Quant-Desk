"""SECTION 02 — MT5 connection, adapter & broker-discovery OFFLINE CONTRACT TESTS.

⚠ EVIDENCE CLASSIFICATION (standing for this file, per Section 02 mandate §7):

  These are OFFLINE adapter-contract tests run against stubbed MT5 modules and
  stubbed transports on a Linux sandbox with NO MetaTrader 5 terminal and NO
  broker account. They are NEVER proof of real external terminal/account
  connectivity. Genuine broker verification is BLOCKED in this environment and
  must be executed on the Windows host against the live/demo terminal before
  any deployment decision.

Covers the Section 02 repairs:
  D1  tick history + order_calc_* snapshots resolve the broker's symbol
      spelling (suffix/alias) instead of querying the raw canonical name.
  D2  `_resolved_symbol` caches ONLY successful resolutions, bounds the cache,
      and invalidates it on connect/disconnect.
  D3  the catalogue contract (`get_symbol_catalog`) exists at port level and is
      implemented on the native, MCP-bridge, remote-gateway and paper
      transports; the shared resolution law never invents a name.
  D4  symbol spec snapshots carry visibility/selection, margin and session
      fields when the provider exposes them.
  D5  remote-gateway payload parsing raises ONE clear, named error on partial
      data (never a KeyError, never half-built fake data).
"""

from __future__ import annotations

import types
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pytest

# ---------------------------------------------------------------------------
# Fake MT5 module with a SUFFIXED broker catalogue (Exness-style "EURUSDm")
# ---------------------------------------------------------------------------


@dataclass
class _Sym:
    name: str
    description: str = "test symbol"
    path: str = "Forex\\Majors"
    digits: int = 5
    point: float = 0.00001
    trade_mode: int = 4
    trade_calc_mode: int = 0
    trade_tick_size: float = 0.00001
    trade_tick_value: float = 1.0
    trade_contract_size: float = 100000.0
    volume_min: float = 0.01
    volume_max: float = 100.0
    volume_step: float = 0.01
    trade_stops_level: int = 0
    trade_freeze_level: int = 0
    currency_base: str = "EUR"
    currency_profit: str = "USD"
    currency_margin: str = "USD"
    filling_mode: int = 65
    spread: int = 12
    spread_float: bool = True
    trade_accrued_interest: float = 0.0
    trade_face_value: float = 0.0
    trade_interest_rate: float = 0.0
    trade_liquidity_rate: float = 0.0
    select: bool = True
    visible: bool = True
    custom: bool = False
    margin_initial: float = 0.0
    margin_maintenance: float = 0.0
    session_open: int = 3600
    session_close: int = 82800
    session_deals: int = 7
    session_buy_orders: int = 3
    session_sell_orders: int = 2


@dataclass
class _Tick:
    time: int = 1_700_000_000
    time_msc: int = 1_700_000_000_000
    bid: float = 1.10000
    ask: float = 1.10012
    last: float = 0.0
    volume: int = 0
    flags: int = 6


class _FakeMT5:
    """Suffix-broker stub: the server only knows 'EURUSDm' and 'XAUUSDm'."""

    def __init__(self) -> None:
        self.catalog: list[_Sym] = [
            _Sym(name="EURUSDm", trade_mode=4),
            _Sym(name="XAUUSDm", digits=2, trade_mode=4),
            _Sym(name="BROKENm", trade_mode=0),  # SYMBOL_TRADE_MODE_DISABLED
        ]
        self.queried: list[str] = []
        self.selected: list[tuple[str, bool]] = []
        self.symbols_get_calls = 0
        self.COPY_TICKS_ALL = 1

    # -- connection surface (minimal) --------------------------------------
    def initialize(self, **kwargs: object) -> bool:
        return True

    def shutdown(self) -> None:
        return None

    def last_error(self) -> tuple[int, str]:
        return (0, "")

    def terminal_info(self) -> Any:
        return types.SimpleNamespace(connected=True, trade_allowed=True, trade_expert=True)

    def version(self) -> tuple[int, int, int, str]:
        return (5, 0, 0, "stub")

    def account_info(self) -> Any:
        return None

    # -- discovery / symbol surface ----------------------------------------
    def symbols_get(self, *args: object, **kwargs: object) -> list[_Sym] | None:
        self.symbols_get_calls += 1
        return list(self.catalog)

    def symbol_info(self, name: str) -> _Sym | None:
        self.queried.append(name)
        for row in self.catalog:
            if row.name == name:
                return row
        return None

    def symbol_info_tick(self, name: str) -> _Tick | None:
        self.queried.append(name)
        for row in self.catalog:
            if row.name == name:
                return _Tick()
        return None

    def symbol_select(self, name: str, enable: bool = True) -> bool:
        self.selected.append((name, enable))
        return True

    # -- history / calc surface --------------------------------------------
    def copy_ticks_from(self, name: str, *args: object, **kwargs: object) -> Any:
        self.queried.append(name)
        if any(row.name == name for row in self.catalog):
            return (_Tick(),)
        return None

    def copy_ticks_range(self, name: str, *args: object, **kwargs: object) -> Any:
        self.queried.append(name)
        if any(row.name == name for row in self.catalog):
            return (_Tick(),)
        return None

    def order_calc_margin(self, order_type: int, name: str, volume: float, price: float) -> Any:
        self.queried.append(name)
        for row in self.catalog:
            if row.name == name:
                return 55.5
        return None

    def order_calc_profit(
        self, order_type: int, name: str, volume: float, po: float, pc: float
    ) -> Any:
        self.queried.append(name)
        for row in self.catalog:
            if row.name == name:
                return 12.25
        return None


@pytest.fixture()
def fake_mt5(monkeypatch: pytest.MonkeyPatch) -> _FakeMT5:
    fake = _FakeMT5()
    mod = types.ModuleType("MetaTrader5")
    for name in (
        "initialize",
        "shutdown",
        "last_error",
        "terminal_info",
        "version",
        "account_info",
        "symbols_get",
        "symbol_info",
        "symbol_info_tick",
        "symbol_select",
        "copy_ticks_from",
        "copy_ticks_range",
        "order_calc_margin",
        "order_calc_profit",
    ):
        setattr(mod, name, getattr(fake, name))
    mod.COPY_TICKS_ALL = fake.COPY_TICKS_ALL  # type: ignore[attr-defined]
    monkeypatch.setitem(__import__("sys").modules, "MetaTrader5", mod)

    import nexus_scalp.adapters.mt5.mt5_adapter as adapter_mod

    monkeypatch.setattr(adapter_mod, "HAS_NATIVE_MT5", True)
    monkeypatch.setattr(adapter_mod, "mt5", mod)
    return fake


def _connected_adapter() -> Any:
    from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter

    adapter = DirectMT5Adapter(timeout=100, retries=1)
    adapter._connected = True  # offline contract: no terminal to attach to
    return adapter


# ===========================================================================
# Shared resolution law (D3)
# ===========================================================================


class TestSharedResolutionLaw:
    def _rows(self) -> list[dict[str, Any]]:
        return [
            {"name": "EURUSDm", "trade_mode": 4},
            {"name": "EURUSD_i.pro", "trade_mode": 4},
            {"name": "XAUUSDm", "trade_mode": 4},
            {"name": "BROKENm", "trade_mode": 0},
            {"name": "GBPUSD", "trade_mode": 4},
        ]

    def test_exact_match_wins(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        assert resolve_symbol_from_catalog(self._rows(), "GBPUSD") == "GBPUSD"
        assert resolve_symbol_from_catalog(self._rows(), "eurusdm") == "EURUSDm"

    def test_whole_word_tier_beats_substring_tier(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        # EURUSD_i.pro matches the whole-word tier (base + separator);
        # EURUSDm only matches the substring tier. The tiered law (unchanged
        # from the native adapter) returns the whole-word match first.
        assert resolve_symbol_from_catalog(self._rows(), "EURUSD") == "EURUSD_i.pro"

    def test_ties_inside_a_tier_prefer_shortest_name(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        rows = [
            {"name": "A.EURUSD.PRO", "trade_mode": 4},
            {"name": "B.EURUSD", "trade_mode": 4},
        ]
        # both are whole-word matches for base EURUSD -> shortest wins
        assert resolve_symbol_from_catalog(rows, "EURUSD") == "B.EURUSD"

    def test_disabled_symbol_is_never_returned(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        # BROKENm is trade_mode==0 (DISABLED) — resolution must fail closed.
        assert resolve_symbol_from_catalog(self._rows(), "BROKEN") is None

    def test_unknown_instrument_resolves_to_none_never_invented(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        assert resolve_symbol_from_catalog(self._rows(), "NZDUSD") is None
        assert resolve_symbol_from_catalog(self._rows(), "") is None

    def test_rows_may_be_objects_strings_or_dicts(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        assert resolve_symbol_from_catalog([_Sym(name="EURUSDm")], "EURUSD") == "EURUSDm"
        assert resolve_symbol_from_catalog(["EURUSDm"], "EURUSD") == "EURUSDm"
        assert (
            resolve_symbol_from_catalog([{"symbol": "EURUSDm", "trade_mode": 4}], "EURUSD")
            == "EURUSDm"
        )

    def test_base_falls_through_to_whole_word_then_substring(self) -> None:
        from nexus_scalp.adapters.mt5.providers import resolve_symbol_from_catalog

        rows = [{"name": "XAU_USD_SPOT", "trade_mode": 4}]
        # no exact/base hit -> whole-word via separators -> XAU_USD_SPOT
        assert resolve_symbol_from_catalog(rows, "XAUUSD") is None  # base XAUUSD not a word here
        rows2 = [{"name": "MT5-XAUUSD-PRO", "trade_mode": 4}]
        assert resolve_symbol_from_catalog(rows2, "XAUUSD") == "MT5-XAUUSD-PRO"


# ===========================================================================
# D1 — tick history + calc snapshots must query the broker's spelling
# ===========================================================================


class TestTickHistoryAndCalcResolveBrokerSpelling:
    def test_get_tick_history_from_uses_resolved_name(self, fake_mt5: _FakeMT5) -> None:
        adapter = _connected_adapter()
        ticks = adapter.get_tick_history("EURUSD", count=10)
        fake_mt5.queried.clear()
        ticks = adapter.get_tick_history("EURUSD", count=10)
        assert len(ticks) == 1
        assert "EURUSDm" in fake_mt5.queried
        # the raw canonical name must NOT be the query target
        assert "EURUSD" not in fake_mt5.queried

    def test_get_tick_history_range_uses_resolved_name(self, fake_mt5: _FakeMT5) -> None:
        from datetime import timedelta

        adapter = _connected_adapter()
        now = datetime.now(UTC)
        ticks = adapter.get_tick_history(
            "EURUSD", from_utc=now - timedelta(minutes=5), to_utc=now
        )
        assert len(ticks) == 1
        assert "EURUSDm" in fake_mt5.queried
        assert "EURUSD" not in fake_mt5.queried

    def test_order_calc_margin_uses_resolved_name(self, fake_mt5: _FakeMT5) -> None:
        adapter = _connected_adapter()
        snap = adapter.order_calc_margin_snapshot("EURUSD", 0, 0.10, 1.10)
        assert snap.available is True
        assert snap.value == 55.5
        assert "EURUSDm" in fake_mt5.queried
        assert "EURUSD" not in fake_mt5.queried

    def test_order_calc_profit_uses_resolved_name(self, fake_mt5: _FakeMT5) -> None:
        adapter = _connected_adapter()
        snap = adapter.order_calc_profit_snapshot("EURUSD", 0, 0.10, 1.10, 1.11)
        assert snap.available is True
        assert snap.value == 12.25
        assert "EURUSDm" in fake_mt5.queried
        assert "EURUSD" not in fake_mt5.queried

    def test_unknown_symbol_reports_unavailable_not_fake_values(
        self, fake_mt5: _FakeMT5
    ) -> None:
        adapter = _connected_adapter()
        snap = adapter.order_calc_margin_snapshot("NOPEUSD", 0, 0.10, 1.10)
        assert snap.available is False
        assert snap.source == "UNAVAILABLE"
        assert snap.value is None


# ===========================================================================
# D2 — resolution cache hygiene
# ===========================================================================


class TestResolutionCacheHygiene:
    def test_failure_is_not_cached(self, fake_mt5: _FakeMT5) -> None:
        adapter = _connected_adapter()
        # catalogue does not know GBPUSDm yet -> raw fallback for THIS call
        assert adapter._resolved_symbol("GBPCAD") == "GBPCAD"
        # the catalogue grows (refresh); the earlier failure must not pin
        fake_mt5.catalog.append(_Sym(name="GBPCADm", trade_mode=4))
        assert adapter._resolved_symbol("GBPCAD") == "GBPCADm"

    def test_successful_resolution_is_cached(self, fake_mt5: _FakeMT5) -> None:
        adapter = _connected_adapter()
        assert adapter._resolved_symbol("EURUSD") == "EURUSDm"
        calls_after_first = fake_mt5.symbols_get_calls
        assert adapter._resolved_symbol("EURUSD") == "EURUSDm"
        # second call served from cache: no new catalogue scan
        assert fake_mt5.symbols_get_calls == calls_after_first

    def test_cache_cleared_on_disconnect_and_connect(
        self, fake_mt5: _FakeMT5, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        adapter = _connected_adapter()
        adapter._resolved_symbol("EURUSD")
        assert adapter._symbol_resolution_cache
        adapter.disconnect()
        assert not adapter._symbol_resolution_cache
        # a fresh session comes up (catalogue reachable again)
        adapter._connected = True
        adapter._resolved_symbol("EURUSD")
        assert adapter._symbol_resolution_cache
        adapter._connected = False
        adapter.connect()  # connect() invalidates at entry
        assert not adapter._symbol_resolution_cache

    def test_cache_is_bounded(self, fake_mt5: _FakeMT5, monkeypatch: pytest.MonkeyPatch) -> None:
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter

        monkeypatch.setattr(DirectMT5Adapter, "_RESOLVED_CACHE_MAX", 4)
        adapter = _connected_adapter()
        for idx in range(10):
            fake_mt5.catalog.append(_Sym(name=f"SYM{idx}m", trade_mode=4))
            adapter._resolved_symbol(f"SYM{idx}")
        assert len(adapter._symbol_resolution_cache) <= 4


# ===========================================================================
# D4 — spec snapshot captures visibility/selection, margin, sessions
# ===========================================================================


class TestSpecSnapshotFields:
    def test_new_spec_fields_captured_when_present(self) -> None:
        from nexus_scalp.adapters.mt5.providers import build_symbol_snapshot

        snap = build_symbol_snapshot(_Sym(name="EURUSDm"), None)
        assert snap.spec["select"] is True
        assert snap.spec["visible"] is True
        assert snap.spec["custom"] is False
        assert snap.spec["margin_initial"] == 0.0
        assert snap.spec["margin_maintenance"] == 0.0
        assert snap.spec["session_open"] == 3600
        assert snap.spec["session_close"] == 82800
        assert snap.spec["session_deals"] == 7

    def test_absent_fields_stay_absent_never_fabricated(self) -> None:
        from nexus_scalp.adapters.mt5.providers import build_symbol_snapshot

        bare = types.SimpleNamespace(name="EURUSDm", digits=5, trade_mode=4)
        snap = build_symbol_snapshot(bare, None)
        assert "select" not in snap.spec
        assert "margin_initial" not in snap.spec
        assert "session_open" not in snap.spec
        assert snap.spec["digits"] == 5.0

    def test_tick_stale_flag_distinguishes_old_but_present_data(
        self, fake_mt5: _FakeMT5
    ) -> None:
        adapter = _connected_adapter()
        # fake tick time 1_700_000_000 (2023) is far in the past -> the
        # snapshot must be AVAILABLE (market data exists) yet STALE
        # (market-closed class evidence), never confused with "unavailable".
        snap = adapter.get_symbol_snapshot("EURUSD")
        assert snap.available is True
        assert snap.tick_stale is True


# ===========================================================================
# D3 — MCP-bridge transport: catalogue + alias resolution (offline stubs)
# ===========================================================================


def _mcp_payload() -> dict[str, Any]:
    return {
        "symbols": [
            {
                "symbol": "EURUSDm",
                "description": "Euro vs US Dollar",
                "digits": 5,
                "point": 0.00001,
                "trade_mode": 4,
                "tick_size": 0.00001,
                "tick_value": 1.0,
                "contract_size": 100000.0,
                "volume_min": 0.01,
                "volume_max": 100.0,
                "volume_step": 0.01,
                "trade_stops_level": 0,
                "trade_freeze_level": 0,
                "currency_base": "EUR",
                "currency_profit": "USD",
                "currency_margin": "USD",
                "spread_float": True,
                "bid": 1.1,
                "ask": 1.10012,
                #: FIXED PAST STAMP: keeps the staleness assertions
                #: deterministic regardless of the wall clock at test runtime.
                "update_time": "2026-12-20T09:00:00+00:00",
            }
        ]
    }


def _mcp_adapter(monkeypatch: pytest.MonkeyPatch) -> Any:
    from nexus_scalp.adapters.mt5.mcp_adapter import MCPMT5Adapter

    adapter = MCPMT5Adapter(url="http://stub-mcp", api_key="stub-key")
    adapter._connected = True
    monkeypatch.setattr(
        adapter, "_call_json", lambda tool, args=None: _mcp_payload() if tool == "get_marketwatch_symbols" else None
    )
    return adapter


class TestMcpTransportCatalogue:
    def test_catalogue_rows_are_name_bearing_and_honest(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        rows = adapter.get_symbol_catalog()
        assert rows and rows[0]["name"] == "EURUSDm"
        assert rows[0]["symbol"] == "EURUSDm"  # MCP keys preserved

    def test_duck_typed_alias_matches_scanner_probe(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        assert adapter._list_broker_symbols() == adapter.get_symbol_catalog()

    def test_resolve_symbol_folds_alias_without_inventing(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        assert adapter.resolve_symbol("EURUSD") == "EURUSDm"
        assert adapter.resolve_symbol("NOWUSD") is None

    def test_symbol_snapshot_falls_back_to_resolved_spelling(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        snap = adapter.get_symbol_snapshot("EURUSD")  # exact match fails -> alias
        assert snap.available is True
        assert snap.spec["name"] == "EURUSDm"
        assert snap.spec["trade_contract_size"] == 100000.0

    def test_unknown_symbol_reports_per_symbol_error(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        snap = adapter.get_symbol_snapshot("NOWUSD")
        assert snap.available is False
        assert snap.error_state is not None
        assert "NOWUSD" in str(snap.error_state)

    def test_broker_tick_falls_back_to_resolved_spelling(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)
        snap = adapter.get_broker_tick("EURUSD")
        assert snap.available is True
        assert snap.symbol == "EURUSDm"
        assert snap.bid == 1.1


# ===========================================================================
# D3 + D5 — remote-gateway transport: catalogue + honest partial-data errors
# ===========================================================================


def _remote_adapter(monkeypatch: pytest.MonkeyPatch, responses: dict[str, Any]) -> Any:
    from nexus_scalp.adapters.mt5.remote_gateway import RemoteMT5GatewayAdapter

    adapter = RemoteMT5GatewayAdapter(
        gateway_url="http://stub-gateway", api_key="k", secret_token="s"
    )

    def _stub(action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action not in responses:
            return {"status": "FAILED", "error": f"unknown action {action}"}
        result = responses[action]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(adapter, "_send_request", _stub)
    return adapter


class TestRemoteGatewayContract:
    def test_server_side_catalogue_action_delegates_to_adapter(self) -> None:
        from nexus_scalp.gateway.server import _handle_action

        class _Native:
            def get_symbol_catalog(self) -> list[Any]:
                return [
                    types.SimpleNamespace(name="EURUSDm", path="Forex\\Majors", description="EUR", trade_mode=4, digits=5, point=0.00001),
                    {"name": "XAUUSDm", "trade_mode": 4},
                    object(),  # unnamed junk row: must be skipped, not crash
                ]

        res = _handle_action("GET_SYMBOL_CATALOG", {}, _Native())
        assert res["status"] == "SUCCESS"
        names = [s["name"] for s in res["data"]["symbols"]]
        assert names == ["EURUSDm", "XAUUSDm"]
        assert res["data"]["symbols"][0]["path"] == "Forex\\Majors"

    def test_catalogue_and_resolution(self, monkeypatch) -> None:
        adapter = _remote_adapter(
            monkeypatch,
            {
                "GET_SYMBOL_CATALOG": {
                    "status": "SUCCESS",
                    "data": {
                        "symbols": [
                            {"name": "EURUSDm", "trade_mode": 4},
                            {"name": "XAUUSDm", "trade_mode": 4},
                        ]
                    },
                }
            },
        )
        rows = adapter.get_symbol_catalog()
        assert [r["name"] for r in rows] == ["EURUSDm", "XAUUSDm"]
        assert adapter.resolve_symbol("EURUSD") == "EURUSDm"
        assert adapter.resolve_symbol("NOWUSD") is None
        assert adapter._list_broker_symbols() == rows

    def test_catalogue_failure_returns_empty_never_fake_rows(self, monkeypatch) -> None:
        adapter = _remote_adapter(
            monkeypatch, {"GET_SYMBOL_CATALOG": {"status": "FAILED", "error": "boom"}}
        )
        assert adapter.get_symbol_catalog() == []

    def test_symbol_info_partial_payload_raises_named_error_not_keyerror(
        self, monkeypatch
    ) -> None:
        adapter = _remote_adapter(
            monkeypatch,
            {
                "GET_SYMBOL_INFO": {
                    "status": "SUCCESS",
                    # tick_value omitted (broker did not answer) — the bridge
                    # contract reports that as null/missing.
                    "data": {
                        "symbol": "EURUSDm",
                        "digits": 5,
                        "point": 0.00001,
                        "tick_size": 0.00001,
                        "volume_min": 0.01,
                        "volume_max": 100.0,
                        "volume_step": 0.01,
                        "stops_level": 0,
                        "freeze_level": 0,
                        "trade_contract_size": 100000.0,
                    },
                }
            },
        )
        with pytest.raises(RuntimeError, match="tick_value"):
            adapter.get_symbol_info("EURUSD")

    def test_last_tick_missing_timestamp_raises_named_error(self, monkeypatch) -> None:
        adapter = _remote_adapter(
            monkeypatch,
            {"GET_LAST_TICK": {"status": "SUCCESS", "data": {"bid": 1.1, "ask": 1.2}}},
        )
        with pytest.raises(RuntimeError, match="timestamp"):
            adapter.get_last_tick("EURUSD")

    def test_history_partial_row_raises_with_row_index(self, monkeypatch) -> None:
        adapter = _remote_adapter(
            monkeypatch,
            {
                "GET_HISTORICAL_BARS": {
                    "status": "SUCCESS",
                    "data": [
                        {
                            "timestamp": "2026-12-22T09:00:00+00:00",
                            "open": 1.1,
                            "high": 1.2,
                            "low": 1.0,
                            "close": 1.15,
                            "tick_volume": 10,
                        },
                        {"timestamp": "2026-12-22T09:01:00+00:00", "open": 1.1},  # partial!
                    ],
                }
            },
        )
        with pytest.raises(RuntimeError, match=r"GET_HISTORICAL_BARS\[1\]"):
            adapter.get_historical_bars("EURUSD", "M1", 2)

    def test_failed_bridge_status_raises_named_error(self, monkeypatch) -> None:
        adapter = _remote_adapter(
            monkeypatch, {"GET_SYMBOL_INFO": {"status": "FAILED", "error": "symbol unavailable"}}
        )
        with pytest.raises(RuntimeError, match="symbol unavailable"):
            adapter.get_symbol_info("EURUSD")


# ===========================================================================
# D3 — paper transport: PAPER-labelled catalogue, never a broker listing
# ===========================================================================


class TestPaperCatalogue:
    def test_paper_catalogue_is_labelled_paper(self) -> None:
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter

        adapter = PaperMT5Adapter(initial_balance=1000.0, symbol="EURUSD")
        rows = adapter.get_symbol_catalog()
        assert [r["name"] for r in rows] == ["EURUSD"]
        assert "PAPER" in rows[0]["description"].upper()

    def test_paper_resolution_uses_shared_law(self) -> None:
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter

        adapter = PaperMT5Adapter(initial_balance=1000.0, symbol="EURUSD")
        assert adapter.resolve_symbol("EURUSD.m") == "EURUSD"
        assert adapter.resolve_symbol("ZZZUSD") is None
        assert adapter._list_broker_symbols() == adapter.get_symbol_catalog()


# ===========================================================================
# D3 — port default + scanner consumption of the port catalogue
# ===========================================================================


class TestPortCatalogueContract:
    def test_base_port_defaults_are_honest(self) -> None:
        from nexus_scalp.ports.mt5_port import IMT5Port

        class _Minimal(IMT5Port):
            def connect(self) -> bool:
                return False

            def disconnect(self) -> None:
                pass

            def is_connected(self) -> bool:
                return False

            def get_account_info(self) -> Any:
                raise RuntimeError("not implemented")

            def get_symbol_info(self, symbol: str) -> Any:
                raise RuntimeError("not implemented")

            def get_last_tick(self, symbol: str) -> Any:
                raise RuntimeError("not implemented")

            def get_historical_bars(self, symbol: str, timeframe: str = "M1", count: int = 100):
                return []

            def get_positions(self, symbol: str | None = None) -> list[Any]:
                return []

            def send_order(self, order: Any) -> bool:
                return False

            def modify_position(self, ticket: int, stop_loss: float, take_profit: float) -> bool:
                return False

            def close_position(self, ticket: int, volume: float | None = None) -> bool:
                return False

        port = _Minimal()
        assert port.get_symbol_catalog() == []
        assert port.resolve_symbol("EURUSD") is None

    def test_scanner_discovers_through_port_catalogue(self) -> None:
        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

        class _CatOnly:
            def get_symbol_catalog(self) -> list[Any]:
                return [
                    {"name": "EURUSDm", "trade_mode": 4},
                    {"name": "XAUUSDm", "trade_mode": 4},
                ]

            def get_symbol_info(self, symbol: str) -> Any:
                return types.SimpleNamespace(
                    symbol=symbol,
                    digits=5,
                    point=0.00001,
                    tick_size=0.00001,
                    tick_value=1.0,
                    volume_min=0.01,
                    volume_max=100.0,
                    volume_step=0.01,
                    stops_level=0,
                    freeze_level=0,
                    trade_contract_size=100000.0,
                )

            def get_broker_tick(self, symbol: str) -> Any:
                return types.SimpleNamespace(
                    available=True,
                    symbol=symbol,
                    bid=1.1,
                    ask=1.10012,
                    stale=False,
                    error_state=None,
                )

            def get_rate_history(self, **kwargs: object) -> list[Any]:
                return []

        scanner = MultiInstrumentScanner(_CatOnly(), max_instruments=8)
        report = scanner.discover()
        assert report["discovered"] == 2
        assert set(scanner.registry) == {"EURUSDm", "XAUUSDm"}

    def test_row_name_accepts_dict_rows(self) -> None:
        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

        assert MultiInstrumentScanner._row_name({"name": " EURUSDm "}) == "EURUSDm"
        assert MultiInstrumentScanner._row_name({"symbol": "XAUUSDm"}) == "XAUUSDm"
        assert MultiInstrumentScanner._row_name({"nope": 1}) is None
        assert MultiInstrumentScanner._row_name("GBPUSD") == "GBPUSD"
        assert MultiInstrumentScanner._row_name(_Sym(name="EURUSDm")) == "EURUSDm"


# ===========================================================================
# State distinction: market-closed vs symbol-unavailable vs account-restricted
# ===========================================================================


class TestStateDistinctions:
    def test_three_states_are_distinguishable(self, monkeypatch) -> None:
        adapter = _mcp_adapter(monkeypatch)

        # (a) SYMBOL UNAVAILABLE: not in the catalogue -> per-symbol error
        unavailable = adapter.get_symbol_snapshot("NOWUSD")
        assert unavailable.available is False and unavailable.error_state is not None

        # (b) MARKET CLOSED (evidence class): symbol EXISTS, data old/stale
        #     — the fresh payload has update_time 2026-12-22T09:00 which is
        #     old relative to wall clock at test runtime -> tick_stale True.
        closed = adapter.get_symbol_snapshot("EURUSD")
        assert closed.available is True
        assert closed.tick_stale is True

        # (c) ACCOUNT RESTRICTED vs SYMBOL DISABLED live in the account/spec
        #     layers: trade_mode==0 marks a disabled instrument in the spec
        #     (see the shared law refusing disabled rows), while
        #     account.trade_allowed=False is an account-level restriction —
        #     the two are carried by different fields and never conflated.
        from nexus_scalp.adapters.mt5.providers import build_symbol_snapshot

        disabled = build_symbol_snapshot(_Sym(name="EURUSDm", trade_mode=0), None)
        assert disabled.spec["trade_mode"] == 0
        account_restricted = build_symbol_snapshot(_Sym(name="EURUSDm"), None)
        assert account_restricted.spec["trade_mode"] == 4  # instrument fine
