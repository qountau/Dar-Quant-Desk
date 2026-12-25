"""SECTION 15 (2026-12-24) — Dashboard, Monitoring, Logging and Reporting.

Pins for the S15-1 repair (07:00 EAT wall-clock daily report + EAT day
boundary for the report, canonical UTC accounting untouched) and the
section's acceptance contracts: genuine-source dashboard counts, honest
API degradation, status distinctions, timezone/day boundaries.
All fixtures are in-process fakes and disposable databases — no broker,
no orders.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# 1. S15-1: 07:00 EAT schedule + EAT day boundary
# ---------------------------------------------------------------------------


class TestEatDailyReportSchedule:
    def test_due_only_at_or_after_0700_eat(self):
        from nexus_scalp.risk.time_policy import daily_report_due

        assert daily_report_due(datetime(2026, 12, 24, 3, 59, tzinfo=UTC), None) is None
        assert daily_report_due(datetime(2026, 12, 24, 4, 0, tzinfo=UTC), None) == "2026-12-24"

    def test_once_per_eat_day_restart_safe(self):
        from nexus_scalp.risk.time_policy import daily_report_due

        k = daily_report_due(datetime(2026, 12, 24, 4, 0, tzinfo=UTC), None)
        assert daily_report_due(datetime(2026, 12, 24, 9, 0, tzinfo=UTC), k) is None
        assert daily_report_due(datetime(2026, 12, 25, 4, 5, tzinfo=UTC), k) == "2026-12-25"

    def test_eat_has_no_dst_so_boundary_is_stable(self):
        from nexus_scalp.accounting import PeriodKind
        from nexus_scalp.accounting.periods import period_bounds

        # EAT is UTC+3 year-round: the EAT day is always [21:00Z, 21:00Z)
        for month in (1, 7):
            b = period_bounds(
                PeriodKind.DAY,
                at=datetime(2026, month, 15, 12, 0, tzinfo=UTC),
                tz="Africa/Dar_es_Salaam",
            )
            assert b.start.hour == 21 and b.end.hour == 21
            assert (b.end - b.start).total_seconds() == 24 * 3600

    def test_report_uses_eat_day_boundary_utc_accounting_untouched(self):
        from nexus_scalp.accounting import PeriodKind
        from nexus_scalp.accounting.periods import period_bounds

        at = datetime(2026, 12, 23, 22, 0, tzinfo=UTC)  # 01:00 EAT Dec 24
        eat = period_bounds(PeriodKind.DAY, at=at, tz="Africa/Dar_es_Salaam")
        utc = period_bounds(PeriodKind.DAY, at=at)
        assert eat.key == "2026-12-24"  # trade belongs to the EAT day it happened
        assert utc.key == "2026-12-23"  # canonical UTC bucketing unchanged (BUG-070)

    def test_maintenance_wires_eat_schedule_and_durable_marker(self):
        src = Path("src/nexus_scalp/application/live/maintenance.py").read_text()
        assert "_eat_report_due" in src and "_mark_report_sent" in src
        assert 'report_tz="Africa/Dar_es_Salaam"' in src
        assert "last_daily_report_eat_day" in src and "last_operational_digest_eat_day" in src

    def test_marker_survives_restart_and_corruption_is_isolated(self, tmp_path, monkeypatch):
        from nexus_scalp.application.live.maintenance import MaintenanceCycle

        p = tmp_path / "state.json"
        monkeypatch.setenv("NEXUS_DAILY_REPORT_STATE", str(p))
        mc = MaintenanceCycle(om=object())
        mc._mark_report_sent("last_daily_report_eat_day", "2026-12-24")
        mc2 = MaintenanceCycle(om=object())  # simulated restart
        assert mc2._load_report_state()["last_daily_report_eat_day"] == "2026-12-24"
        p.write_text("{corrupt")  # corrupt marker file -> honest empty, no crash
        mc3 = MaintenanceCycle(om=object())
        assert mc3._load_report_state() == {}

    def test_report_engine_accepts_report_tz_and_keeps_default(self):
        import inspect

        from nexus_scalp.reporting.engine import PerformanceReportEngine

        sig = inspect.signature(PerformanceReportEngine.__init__)
        assert "report_tz" in sig.parameters
        assert sig.parameters["report_tz"].default is None  # default = canonical UTC


# ---------------------------------------------------------------------------
# 2. Dashboard reconciles to genuine scanner/broker records (no hardcoding)
# ---------------------------------------------------------------------------


class _Info:
    def __init__(self, name):
        self.name = name
        self.trade_contract_size = 100.0
        self.digits = 2
        self.point = 0.01
        self.volume_min = 0.01
        self.volume_step = 0.01
        self.trade_mode = 4
        self.visible = True
        self.spread = 10


class _Adapter:
    def __init__(self, symbols):
        self.symbols = list(symbols)

    def get_broker_symbols(self):
        return list(self.symbols)

    def get_symbol_info(self, s):
        return _Info(s)


def _scanner(symbols, tmp_path):
    from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

    return MultiInstrumentScanner(_Adapter(symbols), journal_path=str(tmp_path / "h.jsonl"))


class TestDashboardGenuineSources:
    def test_multi_symbol_status_counts_reconcile_to_scanner_registry(self, tmp_path):
        """The API's instrument totals EQUAL the scanner registry — computed
        from records, never a hardcoded market count."""
        from nexus_scalp.web.api_v1 import multi_symbol as ms

        sc = _scanner([f"SYM{i}" for i in range(40)], tmp_path)
        sc.discover()

        from types import SimpleNamespace

        cfg = SimpleNamespace(
            execution=SimpleNamespace(
                enabled_symbols=["SYM1", "SYM2", "SYM3", "SYM4"],
                mode=SimpleNamespace(value="SHADOW"),
            ),
            multi_symbol=SimpleNamespace(max_instruments=512, enabled=True),
        )
        engine = SimpleNamespace(
            config=cfg,
            _multi_scanner=sc,
            _multi_scanner_last_report={"scanned": 4},
            adapter=None,
            _symbol_contexts={},
        )
        req = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(engine=engine)),
            headers={},
            state=SimpleNamespace(request_id="t1"),
        )
        resp = ms.multi_symbol_status(req)
        body = json.loads(resp.body if hasattr(resp, "body") else json.dumps(resp))
        payload = body.get("data", body)
        blob = json.dumps(body)
        states = sc.state_histogram()
        # every histogram count reported by the API equals the registry truth
        rec = payload.get("scanner") or payload.get("scanner_records") or {}
        assert rec.get("states") == states or str(states) in blob
        assert sum(states.values()) == 40  # catalogue total = registry size, not decoration

    def test_large_catalogue_histogram_is_exact(self, tmp_path):
        sc = _scanner([f"FX{i:03d}" for i in range(512)], tmp_path)
        assert sc.max_instruments == 512  # S15-2: mandate default, never 64
        sc.discover()
        hist = sc.state_histogram()
        assert sum(hist.values()) == 512  # large catalogue: every symbol counted once

    def test_api_degrades_honestly_without_engine(self):
        """API outage / missing engine -> explicit error, never invented data."""
        from types import SimpleNamespace

        from nexus_scalp.web.api_v1 import multi_symbol as ms

        req = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(engine=None)),
            headers={},
            state=SimpleNamespace(request_id="t2"),
        )
        resp = ms.multi_symbol_status(req)
        body = json.loads(resp.body if hasattr(resp, "body") else json.dumps(resp))
        blob = json.dumps(body).lower()
        assert "error" in blob or "unavailable" in blob or "offline" in blob

    def test_scanner_state_vocabulary_is_explicit_not_decorative(self, tmp_path):
        from nexus_scalp.application.live.multi_scanner import ALL_INSTRUMENT_STATES

        for state in ("DISCOVERED", "SCANNING", "BROKER_RESTRICTED",
                      "INSTRUMENT_DISABLED", "INSUFFICIENT_DATA",
                      "REJECTED_WITH_REASON", "RETIRED"):
            assert state in ALL_INSTRUMENT_STATES
        sc = _scanner(["XAUUSD"], tmp_path)
        sc.discover()
        st = sc.registry["XAUUSD"]
        assert st.state_reason  # every state carries a recorded reason
        assert st.state_ts >= 0.0


# ---------------------------------------------------------------------------
# 3. Status distinctions + honest surfaces
# ---------------------------------------------------------------------------


class TestStatusDistinctions:
    def test_execution_status_distinguishes_mode_sources(self):
        import inspect

        # genuine configured mode when readable; None (omitted) when not —
        # never a guessed badge
        from types import SimpleNamespace

        from nexus_scalp.web.api_v1.positions import _safe_mode

        eng = SimpleNamespace(
            config=SimpleNamespace(execution=SimpleNamespace(mode=SimpleNamespace(value="SHADOW")))
        )
        assert _safe_mode(eng) == "SHADOW"
        assert _safe_mode(object()) is None  # honest omission, not "LIVE"

    def test_grok_research_routes_read_persisted_stores_not_fake(self):
        src = Path("src/nexus_scalp/web/debug_research_routes.py").read_text()
        assert "never fake timestamps" in src
        for fn in ("get_research_registry", "get_research_health", "get_research_gates"):
            assert f"def {fn}" in src

    def test_agents_router_health_comes_from_event_journal(self):
        src = Path("src/nexus_scalp/web/agents_router.py").read_text()
        assert "never hardcoded health" in src  # append-only tf_events journal

    def test_no_fake_fill_or_decorative_success_in_dashboard_layer(self):
        for f in ("src/nexus_scalp/web/debug_snapshot.py", "src/nexus_scalp/web/command_center_routes.py"):
            src = Path(f).read_text().lower()
            assert "fake_fill" not in src and "simulated_success" not in src

    def test_daily_report_state_never_contains_market_claims(self, tmp_path, monkeypatch):
        from nexus_scalp.application.live.maintenance import MaintenanceCycle

        monkeypatch.setenv("NEXUS_DAILY_REPORT_STATE", str(tmp_path / "s.json"))
        mc = MaintenanceCycle(om=object())
        mc._mark_report_sent("last_daily_report_eat_day", "2026-12-24")
        doc = json.loads((tmp_path / "s.json").read_text())
        assert set(doc) == {"last_daily_report_eat_day"}  # schedule markers only, no invented data
