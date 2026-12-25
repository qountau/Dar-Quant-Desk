"""SECTION 03 — dynamic full-universe scanning & scheduling contract tests.

⚠ EVIDENCE CLASSIFICATION (standing, mandate §7): these are OFFLINE tests
against labelled fixtures/stubs on a Linux sandbox with NO MetaTrader 5
terminal and NO broker account. They are NEVER proof of real broker
connectivity (that verification is BLOCKED here). Fixtures are labelled and
never presented as broker data.

Covers the Section 03 repairs:
  E1  periodic catalogue refresh: new symbols admitted / vanished retired
      without restart; steady state costs one catalogue read.
  E2  explicit per-instrument lifecycle states (DISCOVERED … SIGNAL_GENERATED
      + precise blocked states) with reasons.
  E3  class-aware spread gate (indices/energy/crypto never gated by FX caps).
  E4  remote tick reads offloaded from the event loop (mirror of _poll_tick).
  E5  discover_universe port-catalogue probe + honest row names.
  E6/E7 dashboard counts reconcile to scanner/runtime records.
  E9  agents-stack scanner derives its watchlist from the broker catalogue.
  E10 per-pass scan budget with fair round-robin rotation + prioritisation.
  E11 dead static-universe constants removed (this file imports nothing of them).
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from nexus_scalp.application.live.multi_scanner import (
    InstrumentStateName,
    MultiInstrumentScanner,
    instrument_class,
)


class FixtureCatalog:
    """LABELLED fixture: simulated broker catalogue (NOT broker data)."""

    def __init__(self, names: list[str], trade_modes: dict[str, int] | None = None):
        self.names = list(names)
        self.trade_modes = trade_modes or {}
        self.calls = 0

    def get_symbol_catalog(self) -> list[dict[str, Any]]:
        self.calls += 1
        return [{"name": n, "trade_mode": self.trade_modes.get(n, 4)} for n in self.names]

    def resolve_symbol(self, name: str) -> str:
        return name[:-1] if name.endswith("m") else name

    def get_symbol_info(self, name: str) -> dict[str, Any]:
        xau = "XAU" in name
        return {
            "digits": 2 if xau else 5,
            "contract_size": 100 if xau else 100000,
            "tick_size": 0.01 if xau else 0.00001,
            "tick_value": 1.0,
            "volume_min": 0.01,
            "volume_step": 0.01,
            "volume_max": 5.0,
            "trade_mode": self.trade_modes.get(name, 4),
        }


def _tick(bid: float, ask: float) -> dict[str, Any]:
    return {"bid": bid, "ask": ask, "timestamp": 1700000000.0}


# ===========================================================================
# E2 — explicit lifecycle states
# ===========================================================================


class TestInstrumentStates:
    def test_discovered_then_analysis_ready_on_fresh_tick(self) -> None:
        cat = FixtureCatalog(["EURUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        st = sc.registry["EURUSDm"]
        assert st.state == InstrumentStateName.DISCOVERED
        asyncio.run(sc.scan_cycle(lambda s: _tick(1.10, 1.1001)))
        assert st.state == InstrumentStateName.ANALYSIS_READY
        assert st.state_reason == "SPECS_OK_FRESH_DATA"

    def test_fetch_failure_marks_temporarily_unavailable(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "GBPUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()

        def fetch(sym: str) -> Any:
            return None if sym == "GBPUSDm" else _tick(1.1, 1.2)

        asyncio.run(sc.scan_cycle(fetch))
        assert sc.registry["GBPUSDm"].state == InstrumentStateName.TEMPORARILY_UNAVAILABLE
        assert sc.registry["GBPUSDm"].state_reason == "FETCH_FAILED"
        assert sc.registry["EURUSDm"].state == InstrumentStateName.ANALYSIS_READY

    def test_exception_isolated_per_symbol_with_reason(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "GBPUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()

        def fetch(sym: str) -> Any:
            if sym == "GBPUSDm":
                raise RuntimeError("adapter exploded")
            return _tick(1.1, 1.2)

        rep = asyncio.run(sc.scan_cycle(fetch))
        assert "GBPUSDm" in rep["stale"]
        assert sc.registry["GBPUSDm"].state_reason == "FETCH_FAILED"
        assert "adapter exploded" in sc.registry["GBPUSDm"].last_fetch_error
        # the healthy sibling is unaffected
        assert sc.registry["EURUSDm"].state == InstrumentStateName.ANALYSIS_READY

    def test_disabled_instrument_is_state_instrument_disabled(self) -> None:
        cat = FixtureCatalog(["BROKENm"], trade_modes={"BROKENm": 0})
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        st = sc.registry["BROKENm"]
        assert st.eligible is False
        assert st.ineligible_reason == "TRADE_DISABLED"
        assert st.state == InstrumentStateName.INSTRUMENT_DISABLED

    def test_operator_scope_rejected_with_reason(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "US30"])
        sc = MultiInstrumentScanner(cat, allowlist=["EURUSD"])
        sc.discover()
        assert sc.registry["US30"].state == InstrumentStateName.REJECTED_WITH_REASON
        assert sc.registry["US30"].state_reason == "OPERATOR_RESTRICTED"

    def test_missing_specs_is_insufficient_data(self) -> None:
        class _NoSpecs(FixtureCatalog):
            def get_symbol_info(self, name: str) -> Any:
                raise RuntimeError("probe failed")

        sc = MultiInstrumentScanner(_NoSpecs(["EURUSDm"]))
        sc.discover()
        st = sc.registry["EURUSDm"]
        assert st.eligible is False
        assert st.state == InstrumentStateName.INSUFFICIENT_DATA

    def test_inverted_quote_never_marks_ready(self) -> None:
        cat = FixtureCatalog(["XAUUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(4500.0, 4400.0)  # ask < bid — broken feed

        rep = asyncio.run(sc.scan_cycle(fetch))
        st = sc.registry["XAUUSDm"]
        assert rep["stale"] == ["XAUUSDm"]
        assert st.state == InstrumentStateName.TEMPORARILY_UNAVAILABLE
        assert st.state_reason == "TICK_INVERTED_QUOTE"
        assert st.execution_ready is False

    def test_non_finite_tick_never_marks_ready(self) -> None:
        cat = FixtureCatalog(["XAUUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(float("nan"), 4400.0)

        asyncio.run(sc.scan_cycle(fetch))
        st = sc.registry["XAUUSDm"]
        assert st.state == InstrumentStateName.TEMPORARILY_UNAVAILABLE
        assert st.state_reason == "TICK_MISSING_BID_ASK"
        assert st.execution_ready is False

    def test_unknown_state_rejected_never_silently_accepted(self) -> None:
        cat = FixtureCatalog(["EURUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        with pytest.raises(ValueError, match="unknown instrument state"):
            sc.registry["EURUSDm"].set_state("MADE_UP_STATE", "x")

    def test_states_histogram_is_reconciliation_source(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "BROKENm"], trade_modes={"BROKENm": 0})
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        hist = sc.state_histogram()
        assert hist[InstrumentStateName.DISCOVERED] == 1
        assert hist[InstrumentStateName.INSTRUMENT_DISABLED] == 1


# ===========================================================================
# E3 — class-aware spread gate
# ===========================================================================


class TestClassAwareGates:
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("EURUSDm", "FX"),
            ("USDJPYm", "FX_JPY"),
            ("XAUUSDm", "XAU"),
            ("XAGUSD", "METAL"),
            ("US30", "INDEX"),
            ("GER40", "INDEX"),
            ("UKOIL", "ENERGY"),
            ("BTCUSD", "CRYPTO"),
            ("WEIRDTHING42", "OTHER"),
        ],
    )
    def test_instrument_class(self, name: str, expected: str) -> None:
        assert instrument_class(name, {}) == expected

    def test_index_never_gated_by_fx_cap(self) -> None:
        cat = FixtureCatalog(["US30"])
        sc = MultiInstrumentScanner(cat)  # default caps XAU/FX only
        sc.discover()

        def fetch(sym: str) -> Any:
            # 0.25 index points = 0.25 "display pips" on the INDEX scale; on
            # the OLD FX scale this would compute 2500 pips and gate forever.
            return _tick(45000.00, 45000.25)

        asyncio.run(sc.scan_cycle(fetch))
        st = sc.registry["US30"]
        assert st.instrument_class == "INDEX"
        assert st.spread_gate == "SKIPPED_NO_CAP"
        assert st.execution_ready is True  # never wrong-class gated

    def test_xau_cap_still_enforced(self) -> None:
        cat = FixtureCatalog(["XAUUSDm"])
        sc = MultiInstrumentScanner(cat, spread_caps={"XAU": 25.0, "FX": 8.0})
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(4400.0, 4401.0)  # $1 = 100 display pips > 25

        asyncio.run(sc.scan_cycle(fetch))
        assert sc.registry["XAUUSDm"].spread_gate == "FAIL"
        assert sc.registry["XAUUSDm"].execution_ready is False

    def test_metal_silver_uses_metal_scale_not_fx(self) -> None:
        cat = FixtureCatalog(["XAGUSD"])
        sc = MultiInstrumentScanner(cat, spread_caps={"XAU": 25.0, "FX": 8.0})
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(31.20, 31.23)  # $0.03 = 3 metal pips

        asyncio.run(sc.scan_cycle(fetch))
        st = sc.registry["XAGUSD"]
        assert st.instrument_class == "METAL"
        assert st.spread_gate == "PASS"  # old code: 300 "FX pips" -> FAIL

    def test_unclassifiable_is_labelled(self) -> None:
        cat = FixtureCatalog(["WEIRDTHING42"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(1.0, 1.5)

        asyncio.run(sc.scan_cycle(fetch))
        st = sc.registry["WEIRDTHING42"]
        assert st.instrument_class == "OTHER"
        assert st.spread_gate == "SKIPPED_NO_CLASS"
        assert st.execution_ready is True


# ===========================================================================
# E10 — budget + fair rotation + prioritisation
# ===========================================================================


class TestSchedulingBudget:
    def _catalog(self, n: int) -> FixtureCatalog:
        return FixtureCatalog([f"SYM{i}m" for i in range(n)])

    def test_budget_bounds_a_pass_but_queue_depth_reports_population(self) -> None:
        sc = MultiInstrumentScanner(self._catalog(10), concurrency=4)
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(1.0, 1.1)

        rep = asyncio.run(sc.scan_cycle(fetch, budget=4))
        assert rep["queue_depth"] == 10  # full eligible population
        assert rep["scanned"] == 4  # this pass touched 4
        assert len(rep["per_symbol_ms"]) == 4

    def test_zero_budget_scans_everyone(self) -> None:
        sc = MultiInstrumentScanner(self._catalog(7))
        sc.discover()
        rep = asyncio.run(sc.scan_cycle(lambda s: _tick(1.0, 1.1), budget=0))
        assert rep["scanned"] == 7

    def test_rotation_is_fair_no_starvation(self) -> None:
        sc = MultiInstrumentScanner(self._catalog(10))
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(1.0, 1.1)

        touched: list[str] = []
        for _ in range(3):
            rep = asyncio.run(sc.scan_cycle(fetch, budget=4))
            touched.extend(rep["per_symbol_ms"].keys())
        # 3 passes x 4 slots = 12 touches over 10 instruments: every single
        # instrument must have been reached (round-robin, no starvation).
        assert set(touched) == {f"SYM{i}m" for i in range(10)}

    def test_never_scanned_instruments_are_prioritised(self) -> None:
        from nexus_scalp.application.live.multi_scanner import InstrumentState

        sc = MultiInstrumentScanner(self._catalog(6))
        sc.discover()

        def fetch(sym: str) -> Any:
            return _tick(1.0, 1.1)

        asyncio.run(sc.scan_cycle(fetch))  # everyone scanned once
        sc.registry["NEW1m"] = InstrumentState(broker_symbol="NEW1m", canonical="NEW1m")
        sc.registry["NEW1m"].eligible = True
        sc.registry["NEW2m"] = InstrumentState(broker_symbol="NEW2m", canonical="NEW2m")
        sc.registry["NEW2m"].eligible = True
        rep = asyncio.run(sc.scan_cycle(fetch, budget=2))
        selected = set(rep["per_symbol_ms"])
        assert selected == {"NEW1m", "NEW2m"}  # data established first


# ===========================================================================
# E1 — catalogue refresh: add / retire / reappear without restart
# ===========================================================================


class TestCatalogueRefresh:
    def test_steady_state_costs_one_catalogue_read(self) -> None:
        cat = FixtureCatalog(["EURUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        calls = cat.calls
        delta = sc.refresh_catalog()
        assert delta["catalog_changed"] is False
        assert cat.calls == calls + 1  # exactly one catalogue read

    def test_new_symbol_is_admitted_without_restart(self) -> None:
        cat = FixtureCatalog(["EURUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        cat.names.append("BTCUSD")  # broker adds a symbol
        delta = sc.refresh_catalog()
        assert delta["catalog_changed"] is True
        assert delta["added"] == 1
        assert "BTCUSD" in sc.registry
        assert sc.registry["BTCUSD"].eligible is True

    def test_vanished_symbol_is_retired_with_reason(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "GBPUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        cat.names.remove("GBPUSDm")  # broker removes it
        delta = sc.refresh_catalog()
        assert delta["catalog_changed"] is True
        assert delta["retired"] == 1
        st = sc.registry["GBPUSDm"]
        assert st.state == InstrumentStateName.RETIRED
        assert st.state_reason == "CATALOGUE_REMOVED"
        assert st.eligible is False
        assert "GBPUSDm" not in sc.eligible_symbols()

    def test_reappearing_symbol_is_readmitted(self) -> None:
        cat = FixtureCatalog(["EURUSDm", "GBPUSDm"])
        sc = MultiInstrumentScanner(cat)
        sc.discover()
        cat.names.remove("GBPUSDm")
        sc.refresh_catalog()
        cat.names.append("GBPUSDm")  # back
        sc.refresh_catalog()
        st = sc.registry["GBPUSDm"]
        assert st.state != InstrumentStateName.RETIRED
        assert st.eligible is True

    def test_cap_out_symbols_are_not_churn(self) -> None:
        cat = FixtureCatalog([f"SYM{i}m" for i in range(6)])
        sc = MultiInstrumentScanner(cat, max_instruments=3)
        sc.discover()  # admits 3; 3 are beyond the cap
        delta = sc.refresh_catalog()
        # nothing appeared within the cap and nothing vanished -> no churn
        assert delta["catalog_changed"] is False
        assert delta["retired"] == 0


# ===========================================================================
# E4 — remote fetches offloaded (mirror of RuntimeLoop._poll_tick)
# ===========================================================================


class TestRemoteFetchOffload:
    def test_scan_and_feed_offloads_remote_reads(self, monkeypatch) -> None:
        import asyncio as aio

        from nexus_scalp.adapters.mt5.remote_gateway import RemoteMT5GatewayAdapter
        from nexus_scalp.application.live import scanner_integration as si

        adapter = RemoteMT5GatewayAdapter(
            gateway_url="http://stub-gateway", api_key="k", secret_token="s"
        )
        threads: list[str] = []

        def _stub(action: str, payload: dict[str, Any]) -> dict[str, Any]:
            if action == "GET_LAST_TICK":
                threads.append(str(payload))
                return {
                    "status": "SUCCESS",
                    "data": {
                        "timestamp": "2026-12-22T09:00:00+00:00",
                        "bid": 1.10,
                        "ask": 1.1001,
                    },
                }
            return {"status": "FAILED", "error": "nope"}

        monkeypatch.setattr(adapter, "_send_request", _stub)
        real_to_thread = aio.to_thread
        offloaded: list[bool] = []

        async def spy_to_thread(fn, *args, **kwargs):  # type: ignore[no-untyped-def]
            offloaded.append(True)
            return await real_to_thread(fn, *args, **kwargs)

        monkeypatch.setattr(aio, "to_thread", spy_to_thread)

        engine = SimpleNamespace(
            adapter=adapter,
            config=SimpleNamespace(execution=SimpleNamespace(multi_symbol=SimpleNamespace())),
            _process_tick_pipeline=lambda tick, account: None,
        )
        sc = MultiInstrumentScanner(
            FixtureCatalog(["EURUSDm"])
        )  # registry via fixture catalogue
        sc.discover()
        rep = asyncio.run(si.scan_and_feed(engine, sc, account=SimpleNamespace()))
        assert rep["feed"]["fed"] == 1
        assert offloaded  # the remote read went through to_thread


# ===========================================================================
# E5 — discover_universe: port catalogue + honest row names
# ===========================================================================


class TestDiscoverUniverseRows:
    def test_port_catalogue_dict_rows_resolve_honestly(self) -> None:
        from nexus_scalp.application.live.multi_symbol import discover_universe

        class _Port:
            def get_symbol_catalog(self) -> list[dict[str, Any]]:
                return [{"name": "EURUSDm", "trade_mode": 4}, {"name": "US30", "trade_mode": 4}]

            def resolve_symbol(self, name: str) -> str:
                return name[:-1] if name.endswith("m") else name

        rep = discover_universe(_Port(), None)
        assert rep["discovery"] == "REAL"
        assert set(rep["approved"]) == {"EURUSD", "US30"}
        assert rep["resolved"]["EURUSD"] == "EURUSDm"

    def test_without_resolver_the_row_name_is_the_truth_never_invented(self) -> None:
        from nexus_scalp.application.live.multi_symbol import discover_universe

        class _Port:
            def get_symbol_catalog(self) -> list[dict[str, Any]]:
                return [{"name": "EURUSDm"}]

        rep = discover_universe(_Port(), None)
        # no resolver -> the broker row name IS the canonical; never fold it
        assert rep["approved"] == ["EURUSDm"]

    def test_scope_matches_resolved_canonical_too(self) -> None:
        from nexus_scalp.application.live.multi_symbol import discover_universe

        class _Port:
            def get_symbol_catalog(self) -> list[dict[str, Any]]:
                return [{"name": "GOLD"}, {"name": "US30"}]

            def resolve_symbol(self, name: str) -> str:
                return "XAUUSD" if name == "GOLD" else name

        cfg = SimpleNamespace(execution=SimpleNamespace(enabled_symbols=["XAUUSD"]))
        rep = discover_universe(_Port(), cfg)
        # the alias row is admitted via its canonical — never wrongly restricted
        assert rep["approved"] == ["XAUUSD"]
        assert rep["resolved"]["XAUUSD"] == "GOLD"
        assert rep["restricted"] == {"US30": "OPERATOR_RESTRICTED"}

    def test_scope_still_restricts_loudly(self) -> None:
        from nexus_scalp.application.live.multi_symbol import discover_universe

        class _Port:
            def get_symbol_catalog(self) -> list[dict[str, Any]]:
                return [{"name": "EURUSDm"}, {"name": "US30"}]

            def resolve_symbol(self, name: str) -> str:
                return name[:-1] if name.endswith("m") else name

        cfg = SimpleNamespace(execution=SimpleNamespace(enabled_symbols=["EURUSD"]))
        rep = discover_universe(_Port(), cfg)
        assert set(rep["approved"]) == {"EURUSD"}
        assert rep["restricted"] == {"US30": "OPERATOR_RESTRICTED"}


# ===========================================================================
# E6/E7 — dashboard reconciliation
# ===========================================================================


class _StubScanStatus:
    def snapshot(self) -> dict[str, Any]:
        return {"symbol": "EURUSD", "feed_status": "LIVE"}


def _dashboard_engine() -> SimpleNamespace:
    scanner = MultiInstrumentScanner(FixtureCatalog(["EURUSDm", "US30"]))
    scanner.discover()
    ctx = SimpleNamespace(scan=_StubScanStatus())
    engine = SimpleNamespace(
        config=SimpleNamespace(
            execution=SimpleNamespace(
                enabled_symbols=["EURUSD", "EURUSDm", "US30"],
                multi_symbol=SimpleNamespace(enabled=True, deterministic_signals=True),
                symbol="EURUSD",
            )
        ),
        adapter=None,
        mt5_adapter=None,
        signal_policy=SimpleNamespace(enabled_symbols=[]),
        _primary_symbol="EURUSD",
        _symbol_contexts={"EURUSD": ctx, "US30": ctx},
        _multi_scanner=scanner,
        _multi_scanner_last_report={"cycle_ms": 1.0, "queue_depth": 2, "scanned": 2, "stale": []},
    )
    return engine


def _fake_request(engine: Any) -> SimpleNamespace:
    return SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(engine=engine)),
        state=SimpleNamespace(),
        headers={},
    )


class TestDashboardReconciliation:
    def test_multi_symbol_status_reports_scanner_counts_and_states(self) -> None:
        from nexus_scalp.web.api_v1.multi_symbol import multi_symbol_status

        engine = _dashboard_engine()
        resp = multi_symbol_status(_fake_request(engine))
        import json

        body = json.loads(resp.body)
        data = body["data"]
        # fold-deduped universe: EURUSD + EURUSDm are ONE instrument
        assert len(data["approved_universe"]) == 2
        assert data["scanner"]["available"] is True
        assert data["scanner"]["registered"] == 2
        assert data["scanner"]["eligible"] == 2
        assert data["scanner"]["last_queue_depth"] == 2
        # per-instrument scanner state is merged from the registry
        assert "scanner_state" in data["instruments"][0]

    def test_market_symbols_returns_active_universe_not_just_primary(self) -> None:
        from nexus_scalp.web.api_v1.market import market_symbols

        engine = _dashboard_engine()
        resp = market_symbols(_fake_request(engine))
        import json

        body = json.loads(resp.body)
        data = body["data"]
        assert data["count"] == 2  # fold-deduped
        assert data["primary"] == "EURUSD"
        assert set(data["symbols"]) == {"EURUSD", "US30"}


# ===========================================================================
# E9 — agents-stack scanner watchlist from the broker catalogue
# ===========================================================================


class TestAgentsScannerWatchlist:
    def test_watchlist_derived_from_catalogue(self) -> None:
        from nexus_scalp.agents.scanner_agent import MarketScannerAgent

        gateway = SimpleNamespace(catalog_symbols=lambda: ["EURUSDm", "XAUUSDm", "US30"])
        agent = MarketScannerAgent(gateway, store=None)
        assert agent.watchlist == ["EURUSDm", "XAUUSDm", "US30"]
        assert agent.watchlist_source == "BROKER_CATALOGUE"

    def test_static_list_is_labelled_fallback(self) -> None:
        from nexus_scalp.agents.scanner_agent import DEFAULT_WATCHLIST, MarketScannerAgent

        gateway = SimpleNamespace(catalog_symbols=lambda: [])
        agent = MarketScannerAgent(gateway, store=None)
        assert agent.watchlist == DEFAULT_WATCHLIST
        assert agent.watchlist_source == "FALLBACK_STATIC"

    def test_explicit_watchlist_wins(self) -> None:
        from nexus_scalp.agents.scanner_agent import MarketScannerAgent

        gateway = SimpleNamespace(catalog_symbols=lambda: ["EURUSDm"])
        agent = MarketScannerAgent(gateway, store=None, watchlist=["ONLYME"])
        assert agent.watchlist == ["ONLYME"]
        assert agent.watchlist_source == "EXPLICIT"


# ===========================================================================
# E1/E8 — live_engine._multi_scanner_cycle: re-govern + seeding source
# ===========================================================================


class TestEngineCycleContracts:
    def _stub_engine(self, scanner: Any) -> SimpleNamespace:
        resynced: list[str] = []
        ctxs: dict[str, Any] = {}
        stub = SimpleNamespace(
            config=SimpleNamespace(
                execution=SimpleNamespace(
                    enabled_symbols=[],
                    multi_symbol=SimpleNamespace(
                        catalog_refresh_sec=60,
                        catalog_full_probe_sec=600,
                        max_symbols_per_pass=0,
                    ),
                )
            ),
            adapter=None,
            mt5_adapter=None,
            signal_policy=SimpleNamespace(enabled_symbols=[]),
            _primary_symbol="EURUSDm",
            _multi_scanner=scanner,
            _multi_scanner_next_at=0.0,
            _multi_scanner_refreshed_at=None,  # force a refresh on first cycle
            _multi_scanner_full_probe_at=0.0,
            _history_seeded_symbols=None,
            _ctx_for=lambda s: ctxs.setdefault(s, SimpleNamespace(symbol=s)),
            _resync_from_broker=None,  # filled below (must be async)
        )

        async def _resync(sym: str) -> None:
            resynced.append(sym)

        stub._resync_from_broker = _resync
        stub._process_tick_pipeline = lambda tick, account: None
        stub._resynced = resynced
        return stub

    def test_broker_added_symbol_is_discovered_and_governed_without_restart(self) -> None:
        from nexus_scalp.application.live_engine import LiveEngine

        cat = FixtureCatalog(["EURUSDm"])
        scanner = MultiInstrumentScanner(cat)
        scanner.discover()
        stub = self._stub_engine(scanner)
        cat.names.append("BTCUSD")  # broker adds a symbol at runtime
        asyncio.run(LiveEngine._multi_scanner_cycle(stub, now_t=100.0))
        # E1: discovered + active + written into the governed universe —
        # all without an application restart.
        assert "BTCUSD" in scanner.registry
        assert scanner.registry["BTCUSD"].eligible is True
        assert "BTCUSD" in stub.config.execution.enabled_symbols

    def test_history_seeding_iterates_the_governed_universe_not_the_scope(self) -> None:
        from nexus_scalp.application.live_engine import LiveEngine

        cat = FixtureCatalog(["EURUSDm", "GBPUSDm", "XAUUSDm"])
        scanner = MultiInstrumentScanner(cat)  # allowlist EMPTY (default)
        scanner.discover()
        stub = self._stub_engine(scanner)
        asyncio.run(LiveEngine._multi_scanner_cycle(stub, now_t=100.0))
        # primary seeded at boot; exactly ONE more seeded per cycle
        assert len(stub._resynced) == 1
        assert stub._resynced[0] in {"GBPUSDm", "XAUUSDm", "EURUSDm"}
        asyncio.run(LiveEngine._multi_scanner_cycle(stub, now_t=200.0))
        assert len(stub._resynced) == 2  # one per cycle (bounded)


# ===========================================================================
# E11 — dead static-universe constants are gone
# ===========================================================================


class TestNoStaticUniverseAuthority:
    def test_multi_symbol_module_has_no_approved_constants(self) -> None:
        import nexus_scalp.application.live.multi_symbol as ms

        assert not hasattr(ms, "APPROVED_FOREX_UNIVERSE")
        assert not hasattr(ms, "APPROVED_METALS_UNIVERSE")
        assert not hasattr(ms, "_APPROVED_FOREX")
        assert not hasattr(ms, "_APPROVED_METALS")
