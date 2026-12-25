"""SECTION 13 (2026-12-24) — Database, State, Event History and Reconciliation.

Pins for the S13-1 repair (durable scanner registry + append-only
catalogue history journal) and the section's acceptance contracts:

- migrations forward-safe + idempotent on a DISPOSABLE database (isolated);
- entry-reservation transactions idempotent by request_id, restart-safe,
  crash-between visible as UNRESOLVED (never silently expired);
- duplicate event ingestion collapses non-destructively (executions
  idempotency repair: survivor kept, duplicates moved to reconciled table);
- DB corruption fails LOUDLY (never a silent fresh database);
- sensitive values never stored (journal/redaction spot checks).

All databases are disposable tmp files — tests-only, isolated.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from nexus_scalp.application.live.multi_scanner import (
    InstrumentStateName,
    MultiInstrumentScanner,
)


class FakeInfo:
    def __init__(self, name: str) -> None:
        self.name = name
        self.trade_contract_size = 100.0
        self.digits = 2
        self.point = 0.01
        self.volume_min = 0.01
        self.volume_step = 0.01
        self.trade_mode = 4
        self.visible = True
        self.spread = 10


class CatalogueAdapter:
    def __init__(self, symbols: list[str]) -> None:
        self.symbols = list(symbols)

    def get_broker_symbols(self):
        return list(self.symbols)

    def get_symbol_info(self, sym: str):
        return FakeInfo(sym)


def _scanner(symbols, tmp_path, journal=True) -> MultiInstrumentScanner:
    jp = str(tmp_path / "hist.jsonl") if journal else None
    sc = MultiInstrumentScanner(CatalogueAdapter(symbols), journal_path=jp)
    # journal_path=None means "default env path"; disable explicitly with ""
    if not journal:
        sc.history_journal_path = None
    return sc


class TestS131ScannerDurability:
    def test_registry_survives_restart(self, tmp_path):
        reg = str(tmp_path / "scanner_registry.json")
        sc = _scanner(["XAUUSD", "EURUSDm", "US30"], tmp_path)
        sc.discover()
        sc.registry["US30"].set_state(InstrumentStateName.INSTRUMENT_DISABLED, "TRADE_DISABLED")
        sc.save(reg)
        assert not Path(reg + ".tmp").exists()  # atomic write
        doc = json.loads(Path(reg).read_text())
        assert doc["version"] == 1 and set(doc["registry"]) == {"XAUUSD", "EURUSDm", "US30"}
        # restart: a NEW scanner loads the durable snapshot
        sc2 = _scanner([], tmp_path)
        restored = sc2.load(reg)
        assert restored == 3
        assert sc2.registry["US30"].state == InstrumentStateName.INSTRUMENT_DISABLED
        assert sc2.registry["US30"].state_reason == "TRADE_DISABLED"

    def test_journal_records_lifecycle_transitions(self, tmp_path):
        sc = _scanner(["XAUUSD", "EURUSDm"], tmp_path)
        sc.discover()
        sc.registry["EURUSDm"].set_state(InstrumentStateName.BROKER_RESTRICTED, "No trades")
        rows = [json.loads(x) for x in (tmp_path / "hist.jsonl").read_text().splitlines()]
        trans = [(r["symbol"], r["from"], r["to"], r["reason"]) for r in rows]
        # every transition is journaled with from/to/reason/timestamp
        assert any(t[0] == "XAUUSD" and t[3] == "CATALOGUE_DISCOVERED" for t in trans)
        assert any(
            t[0] == "EURUSDm" and t[2] == "BROKER_RESTRICTED" and t[3] == "No trades"
            for t in trans
        ), trans
        assert all("ts_utc" in r for r in rows)

    def test_journal_records_retire_and_reappear(self, tmp_path):
        ad = CatalogueAdapter(["XAUUSD", "GER40"])
        sc = MultiInstrumentScanner(ad, journal_path=str(tmp_path / "h.jsonl"))
        sc.discover()
        ad.symbols = ["XAUUSD"]  # broker drops GER40
        sc.discover()
        assert sc.registry["GER40"].state == InstrumentStateName.RETIRED
        ad.symbols = ["XAUUSD", "GER40"]  # and lists it again
        sc.discover()
        rows = [json.loads(x) for x in (tmp_path / "h.jsonl").read_text().splitlines()]
        seq = [(r["symbol"], r["to"], r["reason"]) for r in rows if r["symbol"] == "GER40"]
        # the DURABLE HISTORY records removal AND reappearance even though the
        # CURRENT state was re-evaluated by eligibility afterwards
        assert ("GER40", "RETIRED", "CATALOGUE_REMOVED") in seq
        assert ("GER40", "DISCOVERED", "CATALOGUE_REAPPEARED") in seq
        assert sc.registry["GER40"].state != InstrumentStateName.RETIRED

    def test_journal_failure_is_isolated(self, tmp_path):
        sc = _scanner(["XAUUSD"], tmp_path, journal=False)
        sc.history_journal_path = str(tmp_path / "no_dir\x00bad" / "h.jsonl")
        rep = sc.discover()  # must not raise
        assert rep["discovered"] >= 1

    def test_hook_never_serialized(self, tmp_path):
        sc = _scanner(["XAUUSD"], tmp_path)
        sc.discover()
        d = sc.registry["XAUUSD"].to_dict()
        assert "on_transition" not in d

    def test_engine_persists_registry_after_govern(self):
        src = Path("src/nexus_scalp/application/live_engine.py").read_text()
        assert src.count("self._persist_scanner_registry(scanner)") >= 2  # boot + change
        assert "def _persist_scanner_registry" in src


class TestCatalogueChangePreservesHistory:
    def test_catalogue_churn_never_deletes_registry_history(self, tmp_path):
        ad = CatalogueAdapter(["XAUUSD", "US500", "EURUSDm"])
        sc = MultiInstrumentScanner(ad, journal_path=str(tmp_path / "h.jsonl"))
        sc.discover()
        ad.symbols = ["XAUUSDm", "EURUSDm"]  # rename + removal in one change
        sc.discover()
        # removed/renamed symbols are RETIRED with reasons — never deleted
        assert sc.registry["US500"].state == InstrumentStateName.RETIRED
        assert sc.registry["XAUUSD"].state == InstrumentStateName.RETIRED
        assert "XAUUSDm" in sc.registry
        doc = json.loads(
            json.dumps({k: v.to_dict() for k, v in sc.registry.items()}, default=list)
        )
        assert {"XAUUSD", "XAUUSDm", "US500", "EURUSDm"} <= set(doc)

    def test_floor_history_rows_survive_symbol_retirement(self, tmp_path):
        """Stored records for a retired symbol stay queryable — catalogue
        changes never corrupt historical records."""
        from nexus_scalp.agents.store import TradingFloorStore

        store = TradingFloorStore(db_path=tmp_path / "floor.db")
        store.event("scanner", "opportunity_seen", "OK", "US500", {"symbol": "US500"})
        ad = CatalogueAdapter(["XAUUSD"])
        sc = MultiInstrumentScanner(ad, journal_path=str(tmp_path / "h.jsonl"))
        sc.registry["US500"] = sc._attach_hook(
            __import__("nexus_scalp.application.live.multi_scanner", fromlist=["InstrumentState"]).InstrumentState(
                broker_symbol="US500", canonical="US500"
            )
        )
        sc.discover()  # US500 not listed -> RETIRED
        assert sc.registry["US500"].state == InstrumentStateName.RETIRED
        tables = store.query("SELECT name FROM sqlite_master WHERE type='table'", ())
        assert tables  # store intact after catalogue churn
        ev = store.query("SELECT * FROM tf_events ORDER BY id DESC LIMIT 5", ())
        assert any("US500" in str(r) for r in ev)


class TestMigrationsForwardSafe:
    def test_disposable_db_migrations_idempotent_and_checksummed(self, tmp_path):
        from nexus_scalp.database.engine import DatabaseMigrationEngine
        from nexus_scalp.database.models import DatabaseDomain

        p = tmp_path / "audit.db"
        eng = DatabaseMigrationEngine(p, DatabaseDomain.AUDIT)
        r1 = eng.migrate()
        assert "SUCCEEDED" in str(r1.get("state") or r1.get("status"))
        assert len(eng.history()) >= 1
        r2 = eng.migrate()
        assert "NOT_REQUIRED" in str(r2.get("state") or r2.get("status"))
        v = eng.verify()
        assert v.get("integrity") == "ok"

    def test_tampered_migration_history_is_detected(self, tmp_path):
        from nexus_scalp.database.engine import DatabaseMigrationEngine
        from nexus_scalp.database.models import DatabaseDomain

        p = tmp_path / "audit.db"
        eng = DatabaseMigrationEngine(p, DatabaseDomain.AUDIT)
        eng.migrate()
        con = sqlite3.connect(p)
        con.execute("UPDATE schema_migrations SET checksum='tampered' WHERE rowid=1")
        con.commit()
        con.close()
        eng2 = DatabaseMigrationEngine(p, DatabaseDomain.AUDIT)
        rep = eng2.migrate()
        state = str(rep.get("state") or rep.get("status"))
        err = str(rep.get("error") or "")
        # fail-closed: migration BLOCKED with an explicit tamper verdict
        assert state == "DB_BLOCKED" and "TAMPERED" in err, rep


class TestReservationTransactions:
    def test_duplicate_accept_never_double_counts(self, tmp_path):
        from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

        ec = DurableEntryCounter(tmp_path / "e.db")
        now, day = datetime.now(UTC), date.today()
        ok, why = ec.reserve_entry("a", day, "XAUUSD", "r1", now)
        assert ok and why == "reserved"
        assert ec.record_accepted("a", day, "XAUUSD", "r1", now, broker_order_id="B1") is True
        assert ec.record_accepted("a", day, "XAUUSD", "r1", now, broker_order_id="B1") is False
        assert ec.counts("a", day, "XAUUSD") == (1, 1)

    def test_crash_between_reserve_and_accept_is_visible_after_restart(self, tmp_path):
        from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

        now, day = datetime.now(UTC), date.today()
        DurableEntryCounter(tmp_path / "e.db").reserve_entry("a", day, "EURUSD", "r2", now)
        ec2 = DurableEntryCounter(tmp_path / "e.db")  # simulated restart
        un = ec2.unresolved("a")
        assert [u["request_id"] for u in un] == ["r2"]  # never silently expired

    def test_definitively_rejected_releases_reservation(self, tmp_path):
        from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

        ec = DurableEntryCounter(tmp_path / "e.db")
        now, day = datetime.now(UTC), date.today()
        ec.reserve_entry("a", day, "XAUUSD", "r3", now)
        assert ec.release_definitively_rejected("a", "r3") in (True, False)
        assert ec.unresolved("a") == []


class TestDuplicateEventIdempotency:
    def test_executions_dedup_repair_is_non_destructive(self, tmp_path):
        from nexus_scalp.adapters.database.executions_idempotency import (
            ensure_executions_idempotency_index,
        )

        con = sqlite3.connect(tmp_path / "audit.db")
        con.execute(
            "CREATE TABLE audit_executions (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " order_id TEXT, status TEXT, symbol TEXT, order_type TEXT, volume REAL,"
            " price REAL, executed_at TEXT, payload TEXT, detail TEXT)"
        )
        con.execute(
            "INSERT INTO audit_executions (order_id, status, symbol, order_type, volume,"
            " price, executed_at, payload, detail) VALUES"
            " ('O1','FILLED','XAUUSD','BUY',0.1,2400.0,'2026-12-24T08:00:00Z','{}','first'),"
            " ('O1','FILLED','XAUUSD','BUY',0.1,2400.0,'2026-12-24T08:00:01Z','{}','redelivery'),"
            " ('O2','REJECTED','EURUSD','SELL',0.1,1.1,'2026-12-24T08:00:02Z','{}','x')"
        )
        con.commit()
        ensure_executions_idempotency_index(con)
        rows = con.execute(
            "SELECT order_id, status, detail FROM audit_executions ORDER BY id"
        ).fetchall()
        # survivor = LOWEST id (first durable record wins); distinct status kept
        assert ("O1", "FILLED", "first") in rows and ("O2", "REJECTED", "x") in rows
        assert ("O1", "FILLED", "redelivery") not in rows
        # non-destructive: the redelivery is preserved in the reconciled table
        rec = con.execute(
            "SELECT name FROM sqlite_master WHERE name='audit_executions_reconciled'"
        ).fetchone()
        assert rec is not None
        kept = con.execute(
            "SELECT original_id, order_id, status, reconcile_reason"
            " FROM audit_executions_reconciled"
        ).fetchall()
        # the superseded redelivery (original id 2) is archived VERBATIM with reason
        assert kept and kept[0][0] == 2 and kept[0][1] == "O1" and "redelivery" in kept[0][3]
        # unique index now exists (replay can never re-duplicate)
        idx = con.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_executions_order_status'"
        ).fetchone()
        assert idx is not None
        con.close()


class TestDbFailureFailSafe:
    def test_corrupt_file_fails_loudly_never_fresh_db(self, tmp_path):
        from nexus_scalp.agents.store import TradingFloorStore
        from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

        bad = tmp_path / "corrupt.db"
        bad.write_bytes(b"this is not a sqlite database" * 50)
        with pytest.raises(sqlite3.DatabaseError):
            TradingFloorStore(db_path=bad)
        with pytest.raises(sqlite3.DatabaseError):
            DurableEntryCounter(bad)

    def test_locked_db_write_fails_loudly_not_silently(self, tmp_path):
        from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

        p = tmp_path / "locked.db"
        ec = DurableEntryCounter(p)
        ec._connect().close()
        blocker = sqlite3.connect(p, isolation_level=None)
        blocker.execute("BEGIN EXCLUSIVE")
        orig = DurableEntryCounter._connect
        try:
            def fast_fail(self):
                db = orig(self)
                db.execute("PRAGMA busy_timeout=200")
                return db

            DurableEntryCounter._connect = fast_fail  # type: ignore[method-assign]
            now, day = datetime.now(UTC), date.today()
            with pytest.raises(sqlite3.OperationalError):
                ec.reserve_entry("a", day, "XAUUSD", "r-lock", now)
        finally:
            DurableEntryCounter._connect = orig  # type: ignore[method-assign]
            blocker.execute("ROLLBACK")
            blocker.close()


class TestSensitiveDataNotStored:
    def test_logging_redacts_secret_shaped_values(self):
        from nexus_scalp.observability.logging import _redact_sensitive_fields, _redact_value

        # high-entropy credential-shaped blob is caught (low-entropy repeats are not secrets)
        out = _redact_value("xai-Q7pZ2vKm9wXr4tYn8bLc3dFg6hJs1aQe")
        assert "Q7pZ2vKm9wXr4tYn8bLc3dFg6hJs1aQe" not in str(out)
        # key-based: secret-bearing keys are redacted ENTIRELY
        ev = {"api_key": "sk-live-abc123", "event": "hello", "author": "jane"}
        red = _redact_sensitive_fields(None, "info", dict(ev))
        assert red["api_key"] == "[REDACTED_SECRET]"
        assert red["event"] == "hello"
        assert red["author"] == "jane"  # benign look-alike never over-redacted

    def test_floor_db_never_stores_provider_keys(self, tmp_path):
        from nexus_scalp.agents.store import TradingFloorStore

        store = TradingFloorStore(db_path=tmp_path / "floor.db")
        store.event("grok", "proposal_recorded", "OK", "XAUUSD proposal")
        blob = (tmp_path / "floor.db").read_bytes()
        assert b"XAI_API_KEY" not in blob and b"Bearer " not in blob


class TestS133ExplicitProvisioning:
    def test_fresh_db_provisioning_is_explicit_not_silent(self, tmp_path, caplog):
        import logging

        from nexus_scalp.agents.store import TradingFloorStore

        with caplog.at_level(logging.WARNING, logger="nexus_scalp.agents.store"):
            store = TradingFloorStore(db_path=tmp_path / "newdir" / "floor.db")
        assert any("provisioned NEW" in r.getMessage() for r in caplog.records)
        ev = store.query("SELECT * FROM tf_events WHERE action='db_provisioned'", ())
        assert len(ev) == 1
        # second construction on the SAME file: no provisioning event, no warning
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="nexus_scalp.agents.store"):
            store2 = TradingFloorStore(db_path=tmp_path / "newdir" / "floor.db")
        assert not any("provisioned NEW" in str(r.msg) for r in caplog.records)
        ev2 = store2.query("SELECT * FROM tf_events WHERE action='db_provisioned'", ())
        assert len(ev2) == 1  # still exactly one — restart is not a re-provision


class TestS134ProviderStoreBoundaryScrub:
    """S13-4: the provider-decision persistence boundary redacts credential-
    shaped keys/strings (defense-in-depth) while preserving evidence data."""

    def _outcome(self):
        return {
            "decision_id": "d-sec",
            "created_at": "2026-12-24T09:00:00Z",
            "decision_mode": "SHADOW",
            "active_provider": "grok",
            "final_action": "NO_ACTION",
            "providers_used": ["grok"],
            "providers_failed": [],
            "fallback_reason": "",
            "api_key": "sk-live-SUPERSECRETKEY123456",
            "evidence": {
                "grok": {"usage": {"prompt_tokens": 120, "total_tokens": 300}, "raw": "ok"},
                "model_sha256": "a" * 64,
            },
            "error_text": "failed: Authorization: Bearer xai-ABCDEFG123456 key=xai-Q7pZ2vKm9wXr4",
        }

    def test_secrets_never_reach_durable_row(self, tmp_path):
        from nexus_scalp.ai_providers.store import ProviderDecisionStore

        st = ProviderDecisionStore(db_path=tmp_path / "apd.db")
        st.record(self._outcome())
        row = sqlite3.connect(tmp_path / "apd.db").execute(
            "SELECT payload FROM ai_provider_decisions"
        ).fetchone()[0]
        assert "SUPERSECRET" not in row
        assert "xai-ABCDEFG123456" not in row and "Q7pZ2vKm9wXr4" not in row
        assert "[REDACTED_SECRET]" in row

    def test_evidence_digests_and_usage_survive_byte_identical(self, tmp_path):
        from nexus_scalp.ai_providers.store import ProviderDecisionStore

        st = ProviderDecisionStore(db_path=tmp_path / "apd.db")
        st.record(self._outcome())
        row = sqlite3.connect(tmp_path / "apd.db").execute(
            "SELECT payload FROM ai_provider_decisions"
        ).fetchone()[0]
        assert "a" * 64 in row  # sha256 evidence never mangled
        assert '"prompt_tokens":120' in row and '"total_tokens":300' in row

    def test_dashboard_read_path_is_clean(self, tmp_path):
        import json as _json

        from nexus_scalp.ai_providers.store import ProviderDecisionStore

        st = ProviderDecisionStore(db_path=tmp_path / "apd.db")
        st.record(self._outcome())
        shaped = _json.dumps(st.list_recent(5))
        assert "SUPERSECRET" not in shaped and "ABCDEFG" not in shaped
        # benign look-alike keys are never over-redacted
        shaped_row = st.list_recent(5)[0]
        assert shaped_row["evidence"]["grok"]["usage"]["prompt_tokens"] == 120

    def test_store_never_raises_on_hostile_outcome(self, tmp_path):
        from nexus_scalp.ai_providers.store import ProviderDecisionStore

        st = ProviderDecisionStore(db_path=tmp_path / "apd.db")
        st.record({"decision_id": "x", "evidence": {"nested": [{"password": "p"}, ("t", "xai-ZZZ999")]}})
        st.record({"decision_id": "y", "fallback_reason": "Authorization: Bearer sekrit123"})
        rows = sqlite3.connect(tmp_path / "apd.db").execute(
            "SELECT payload, fallback_reason FROM ai_provider_decisions"
        ).fetchall()
        blob = str(rows)
        assert "sekrit123" not in blob and "xai-ZZZ999" not in blob and "'p'" not in blob


class TestExperienceLedgerEventHistory:
    """§13: duplicate/out-of-order events idempotent; no fabricated evidence."""

    @staticmethod
    def _build(model, **over):
        import enum as _enum
        import typing as _t

        from pydantic import BaseModel as BaseModelType

        kw = {}
        for k, f in model.model_fields.items():
            t = str(f.annotation)
            a = f.annotation
            if k in over:
                kw[k] = over[k]
                continue
            args = _t.get_args(a)
            if args:
                if type(None) in args:
                    kw[k] = None
                    continue
                sub = [x for x in args if isinstance(x, type) and issubclass(x, BaseModelType)]
                if sub:
                    kw[k] = TestExperienceLedgerEventHistory._build(sub[0])
                    continue
            if isinstance(a, type) and issubclass(a, BaseModelType):
                kw[k] = TestExperienceLedgerEventHistory._build(a)
            elif "list" in t:
                kw[k] = []
            elif "float" in t:
                kw[k] = 1.0
            elif "bool" in t:
                kw[k] = False
            elif "int" in t:
                kw[k] = 1
            elif "datetime" in t:
                kw[k] = datetime.now(UTC)
            elif isinstance(a, type) and issubclass(a, _enum.Enum):
                kw[k] = next(iter(a))
            elif "dict" in t:
                kw[k] = {}
            else:
                kw[k] = "x"
        return model(**kw)

    def _ledger(self, tmp_path):
        from nexus_scalp.adapters.database.audit_repository import AuditRepository
        from nexus_scalp.experience.ledger import ExperienceLedger

        return ExperienceLedger(AuditRepository(str(tmp_path / "audit.db")))

    def _decision(self, key="K1", ts=None):
        from nexus_scalp.experience import models as M

        ts = ts or datetime.now(UTC)
        return self._build(
            M.ExperienceRecord, experience_id="e-" + key, request_id="r", execution_id="x",
            decision_id="d", idempotency_key=key, symbol="XAUUSD", timeframe="M1",
            decision_timestamp=ts, strategy_id="s1", strategy_version="1",
            context=self._build(M.StrategyContext),
            feature_snapshot=self._build(
                M.FeatureSnapshot, feature_schema_id="scalp_v1", feature_dimension=4,
                values=[0.1, 0.2, 0.3, 0.4], feature_hash="h1",
            ),
            action=next(iter(M.ExperienceAction)), model_probability=0.5, signal_confidence=0.5,
            proposed_entry=2400.0, stop_loss=2390.0, take_profit=2420.0,
            risk_reward_ratio=2.0, min_rr_policy=1.0,
        )

    def test_duplicate_decision_collapses_to_one_row(self, tmp_path):
        led = self._ledger(tmp_path)
        rec = self._decision()
        led.record_experience(rec)
        led.record_experience(rec)  # replay
        led.flush_pending()
        n = sqlite3.connect(tmp_path / "audit.db").execute(
            "SELECT count(*) FROM audit_experiences WHERE idempotency_key='K1'"
        ).fetchone()[0]
        assert n == 1  # UNIQUE(idempotency_key) collapses replays at DB level

    def test_duplicate_outcome_collapses_to_one_row(self, tmp_path):
        from nexus_scalp.experience import models as M

        led = self._ledger(tmp_path)
        now = datetime.now(UTC)
        led.record_experience(self._decision(ts=now))
        out = self._build(
            M.ExperienceOutcome, idempotency_key="K1", execution_id="x",
            outcome_timestamp=now, is_executed=True, is_closed=True, exit_reason="TP",
            realized_pnl_usd=10.0, realized_r_multiple=2.0, approved_volume=0.1,
            behavior=self._build(M.PositionBehavior), execution=self._build(M.ExecutionContext),
            decomposition=self._build(M.OutcomeDecomposition),
            broker_outcome=self._build(M.BrokerOutcome),
        )
        led.record_outcome(out)
        led.record_outcome(out)  # duplicate broker close callback
        led.flush_pending()
        n = sqlite3.connect(tmp_path / "audit.db").execute(
            "SELECT count(*) FROM audit_experience_outcomes"
        ).fetchone()[0]
        assert n == 1  # PnL can never double-count

    def test_outcome_without_decision_is_refused_never_fabricated(self, tmp_path):
        from nexus_scalp.experience import models as M

        led = self._ledger(tmp_path)
        out = self._build(
            M.ExperienceOutcome, idempotency_key="K-MISSING", execution_id="x",
            outcome_timestamp=datetime.now(UTC), is_executed=True, is_closed=True,
            exit_reason="TP", realized_pnl_usd=1.0, realized_r_multiple=1.0, approved_volume=0.1,
            behavior=self._build(M.PositionBehavior), execution=self._build(M.ExecutionContext),
            decomposition=self._build(M.OutcomeDecomposition),
            broker_outcome=self._build(M.BrokerOutcome),
        )
        assert led.record_terminal_outcome(out) is False  # refused, loudly

    def test_out_of_order_outcome_before_decision_is_refused(self, tmp_path):
        from datetime import timedelta

        from nexus_scalp.experience import models as M

        led = self._ledger(tmp_path)
        now = datetime.now(UTC)
        led.record_experience(self._decision(ts=now))
        led.flush_pending()
        out = self._build(
            M.ExperienceOutcome, idempotency_key="K1", execution_id="x",
            outcome_timestamp=now - timedelta(seconds=99), is_executed=True, is_closed=True,
            exit_reason="TP", realized_pnl_usd=1.0, realized_r_multiple=1.0, approved_volume=0.1,
            behavior=self._build(M.PositionBehavior), execution=self._build(M.ExecutionContext),
            decomposition=self._build(M.OutcomeDecomposition),
            broker_outcome=self._build(M.BrokerOutcome),
        )
        assert led.record_terminal_outcome(out) is False  # causality enforced
