"""Mission-4 Part 15: strategy-research pipeline test suite.

30 mandated test areas + the mandatory E2E chain with REAL in-process agents
+ the 3 owner-highlighted proofs:
  P1  the actual Research Agent consumes the candidate (its own store rows),
  P2  the prepared candidate reaches the REAL Backtesting Agent (real
      BacktestEngine executes; clearly-labeled FIXTURE data classified),
  P3  governance rejects CHAMPION / promotion bypasses at the DB boundary.

Evidence classification (honesty rules): unit paths = real; the backtest run
in P2 uses a FIXTURE dataset (labeled in its provenance) over the REAL engine;
production data probes report MT5_NOT_CONNECTED in this sandbox.
"""

from __future__ import annotations

import json
import os
from datetime import UTC
from pathlib import Path

import pytest

from nexus_scalp.strategy_research.config import ConfigError, load_config
from nexus_scalp.strategy_research.dispatch import (
    BacktestDispatcher,
    ResearchDispatcher,
    default_authentic_data_probe,
)
from nexus_scalp.strategy_research.duplicate_detector import DuplicateDetector
from nexus_scalp.strategy_research.fingerprint import StrategyFingerprinter
from nexus_scalp.strategy_research.implementation import (
    ImplementationArtifact,
    ImplementationBlocker,
    compile_implementation,
)
from nexus_scalp.strategy_research.ingestion import IngestionPipeline
from nexus_scalp.strategy_research.queue_manager import QueueManager
from nexus_scalp.strategy_research.registry import StrategyRegistry
from nexus_scalp.strategy_research.rule_semantics import RULE_SEMANTICS
from nexus_scalp.strategy_research.schema_validator import SchemaValidator

THIRD_PARTY = (
    Path(__file__).resolve().parents[2]
    / "third_party"
    / "strategy_research_v1.0.0"
    / "examples"
    / "sample_strategies"
)


def _load_sample(name: str) -> dict:
    return json.loads((THIRD_PARTY / name).read_text(encoding="utf-8"))


def _cfg(tmp_path: Path, universe=None):
    configs = tmp_path / "configs"
    configs.mkdir(exist_ok=True)
    body = {} if universe is None else {"research_universe": universe}
    (configs / "strategy_research_config.json").write_text(json.dumps(body), encoding="utf-8")
    cfg = load_config(configs / "strategy_research_config.json")
    cfg.base_dir = tmp_path
    cfg.data_dir = tmp_path / "data" / "strategy_research"
    return cfg


UNIVERSE = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "XAUUSD"]

# --------------------------------------------------------------------------
# 1-8 schema & semantics
# --------------------------------------------------------------------------


def test_01_v1_samples_migrate_and_validate():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    for name in (
        "STRAT-2026-12-21-MOM001.json",
        "STRAT-2026-12-21-LIQ002.json",
        "STRAT-2026-12-21-MR003.json",
    ):
        pkg, rec, ok, errs = v.validate_and_migrate(_load_sample(name))
        assert ok, f"{name}: {errs}"
        assert rec is not None and rec["from_schema_version"] == "1.0.0"
        assert pkg["schema_version"] == "2.0.0"


def test_02_invalid_sample_rejected_with_reasons():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    _, _, ok, errs = v.validate_and_migrate(_load_sample("INVALID_example.json"))
    assert not ok and len(errs) >= 3


def test_03_unknown_operator_rejected():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-MOM001.json"))
    pkg["entry_rules"][0]["operator"] = "moon_phase"
    ok, errs = v.validate(pkg)
    assert not ok and any("moon_phase" in e for e in errs)


def test_04_unknown_indicator_rejected():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-MOM001.json"))
    pkg["indicators"][0]["name"] = "ASTROLOGY"
    ok, errs = v.validate(pkg)
    assert not ok


def test_05_rule_missing_evaluation_rejected():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-MOM001.json"))
    del pkg["entry_rules"][0]["evaluation"]
    ok, _ = v.validate(pkg)
    assert not ok


def test_06_unary_operator_with_right_rejected():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-MOM001.json"))
    for r in pkg["entry_rules"]:
        if r["operator"] == "rising":
            r["right"] = 5
    ok, errs = v.validate(pkg)
    assert not ok and any("unary" in e for e in errs)


def test_07_missing_required_operator_params_rejected():
    v = SchemaValidator(allowed_universe=UNIVERSE)
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-LIQ002.json"))
    for r in pkg["entry_rules"]:
        if r["operator"] == "volume_spike":
            r["params"] = {}
    ok, errs = v.validate(pkg)
    assert not ok and any("avg_period" in e for e in errs)


def test_08_operator_semantics_registry_defined():
    assert set(RULE_SEMANTICS) >= {
        "greater_than",
        "crosses_above",
        "new_high",
        "volume_spike",
        "spread_ok",
        "rising",
    }
    assert all(isinstance(v, str) and len(v) > 10 for v in RULE_SEMANTICS.values())


# --------------------------------------------------------------------------
# 9-11 fingerprinting (D6)
# --------------------------------------------------------------------------


def test_09_fingerprint_deterministic():
    f = StrategyFingerprinter()
    a = _load_sample("STRAT-2026-12-21-MOM001.json")
    assert f.fingerprint(a) == f.fingerprint(_load_sample("STRAT-2026-12-21-MOM001.json"))


def test_10_fingerprint_order_insensitive_fields_sorted():
    f = StrategyFingerprinter()
    a = _load_sample("STRAT-2026-12-21-MOM001.json")
    b = dict(a)
    b["market_universe"] = (
        list(reversed(a["market_universe"]))
        if len(a["market_universe"]) > 1
        else a["market_universe"]
    )
    assert f.fingerprint(a) == f.fingerprint(b)


def test_11_fingerprint_order_sensitive_rules_preserved():
    f = StrategyFingerprinter()
    a = _load_sample("STRAT-2026-12-21-MOM001.json")
    b = dict(a)
    b["entry_rules"] = list(reversed(a["entry_rules"]))
    if len(a["entry_rules"]) > 1:
        assert f.fingerprint(a) != f.fingerprint(b)


# --------------------------------------------------------------------------
# 12-14 duplicate detection (D5)
# --------------------------------------------------------------------------


def test_12_exact_duplicate_rejected_on_ingest(tmp_path):
    cfg = _cfg(tmp_path, UNIVERSE)
    pipe = IngestionPipeline(cfg)
    (cfg.incoming_dir / "a.json").write_text(
        json.dumps(_load_sample("STRAT-2026-12-21-MOM001.json"))
    )
    (cfg.incoming_dir / "b.json").write_text(
        json.dumps(_load_sample("STRAT-2026-12-21-MOM001.json"))
    )
    summary = pipe.run_batch()
    statuses = sorted(r["status"] for r in summary["results"])
    assert statuses == ["DUPLICATE_REJECTED", "RESEARCH_CANDIDATE"]


def test_13_near_duplicate_params_aware():
    det = DuplicateDetector(StrategyFingerprinter(), near_duplicate_threshold=0.85)
    a = _load_sample("STRAT-2026-12-21-MOM001.json")
    b = json.loads(json.dumps(a))
    b["strategy_id"] = "OTHER-STRAT"
    # Changing a rule PARAM must change the rule signature (D5 fix).
    for r in b["entry_rules"]:
        if r["operator"] == "rising":
            r["params"]["lookback"] = 99
    assert det._rule_signature(a["entry_rules"]) != det._rule_signature(b["entry_rules"])
    res = det.check(a, [b], None)
    assert not res.is_exact_duplicate


def test_14_sl_tp_values_weigh_similarity():
    det = DuplicateDetector(StrategyFingerprinter())
    a = _load_sample("STRAT-2026-12-21-MOM001.json")
    b = json.loads(json.dumps(a))
    b["strategy_id"] = "OTHER-STRAT"
    b["stop_loss"] = dict(b["stop_loss"], value=(b["stop_loss"].get("value") or 1.0) + 7.5)
    sim_diff = det.structural_similarity(a, b)
    sim_same = det.structural_similarity(a, a)
    assert sim_same > sim_diff


# --------------------------------------------------------------------------
# 15-18 queue (D4/D2)
# --------------------------------------------------------------------------


def test_15_atomic_claim_single_winner(tmp_path):
    q = QueueManager(
        incoming_dir=tmp_path / "in",
        processed_dir=tmp_path / "proc",
        rejected_dir=tmp_path / "rej",
        claims_dir=tmp_path / "claims",
        dead_letter_dir=tmp_path / "dlq",
        archive_dir=tmp_path / "arch",
    )
    p = q.write_package({"strategy_id": "X", "strategy_version": "1"}, "X.json")
    assert q.claim(p, "w1") is not None
    assert q.claim(p, "w2") is None


def test_16_stale_lease_reclaim_and_dead_letter(tmp_path):
    q = QueueManager(
        incoming_dir=tmp_path / "in",
        processed_dir=tmp_path / "proc",
        rejected_dir=tmp_path / "rej",
        claims_dir=tmp_path / "claims",
        dead_letter_dir=tmp_path / "dlq",
        archive_dir=tmp_path / "arch",
        lease_seconds=0,
        max_attempts=2,
    )
    p = q.write_package({"strategy_id": "Y", "strategy_version": "1"}, "Y.json")
    c1 = q.claim(p, "w1")
    assert c1 is not None
    assert q.reclaim_stale()  # attempt 1 -> back to incoming
    c2 = q.claim(q.incoming_dir / "Y.json", "w1")
    assert c2 is not None
    q.reclaim_stale()  # attempt 2 -> dead-letter
    assert q.health()["dead_letter_count"] == 1


def test_17_queue_health_counters(tmp_path):
    q = QueueManager(
        incoming_dir=tmp_path / "in",
        processed_dir=tmp_path / "proc",
        rejected_dir=tmp_path / "rej",
        claims_dir=tmp_path / "claims",
        dead_letter_dir=tmp_path / "dlq",
        archive_dir=tmp_path / "arch",
    )
    q.write_package({"strategy_id": "Z", "strategy_version": "1"}, "Z.json")
    h = q.health()
    assert h["incoming_count"] == 1 and h["dead_letter_count"] == 0


def test_18_original_content_archived_by_sha(tmp_path):
    q = QueueManager(
        incoming_dir=tmp_path / "in",
        processed_dir=tmp_path / "proc",
        rejected_dir=tmp_path / "rej",
        claims_dir=tmp_path / "claims",
        dead_letter_dir=tmp_path / "dlq",
        archive_dir=tmp_path / "arch",
    )
    p = q.write_package({"strategy_id": "W", "strategy_version": "1"}, "W.json")
    sha, arch = q.archive_original(p)
    import hashlib

    assert arch.read_bytes() == p.read_bytes()
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha


# --------------------------------------------------------------------------
# 19-25 registry & outbox (D1/D7/D9/D10)
# --------------------------------------------------------------------------


def _registered(tmp_path: Path):
    cfg = _cfg(tmp_path, UNIVERSE)
    pipe = IngestionPipeline(cfg)
    (cfg.incoming_dir / "m.json").write_text(
        json.dumps(_load_sample("STRAT-2026-12-21-MOM001.json"))
    )
    pipe.run_batch()
    return pipe.registry, "STRAT-2026-12-21-MOM001", "1.0.0"


def test_19_register_idempotent(tmp_path):
    reg, sid, ver = _registered(tmp_path)
    pkg = reg.get_package(sid, ver)
    assert reg.register(pkg, "fp-diff", initial_status="RESEARCH_CANDIDATE") is False


def test_20_champion_rejected_at_db_boundary(tmp_path):
    reg, sid, ver = _registered(tmp_path)
    with pytest.raises(ValueError, match="Forbidden status 'CHAMPION'"):
        reg.update_status(sid, ver, "research", "CHAMPION")
    assert reg.get_status_snapshot(sid, ver)["research_status"] == "RESEARCH_CANDIDATE"


def test_21_forbidden_check_precedes_lookup(tmp_path):
    reg = StrategyRegistry(tmp_path / "isolated.db")
    with pytest.raises(ValueError, match="Forbidden"):
        reg.update_status("nope", "0", "research", "APPROVED_FOR_LIVE")


def test_22_illegal_transition_rejected(tmp_path):
    reg, sid, ver = _registered(tmp_path)
    with pytest.raises(ValueError, match="Illegal transition"):
        reg.update_status(sid, ver, "research", "BACKTEST_PASS")
    with pytest.raises(ValueError, match="Forbidden"):
        reg.update_status(sid, ver, "promotion", "LIVE_EXECUTION_ENABLED")


def test_23_per_track_status_columns_independent(tmp_path):
    reg, sid, ver = _registered(tmp_path)
    reg.update_status(sid, ver, "research", "IMPLEMENTATION_PENDING", reason="t")
    snap = reg.get_status_snapshot(sid, ver)
    assert snap["research_status"] == "IMPLEMENTATION_PENDING"
    assert snap["backtest_status"] == "UNTESTED"
    assert snap["governance_status"] == "NOT_STARTED"


def test_24_outbox_enqueue_and_states(tmp_path):
    reg, sid, ver = _registered(tmp_path)
    row_id = reg.enqueue_dispatch("RESEARCH", sid, ver, {"k": 1})
    assert any(r["id"] == row_id for r in reg.pending_outbox("RESEARCH"))
    reg.mark_outbox(row_id, "ACKED")
    assert not any(r["id"] == row_id for r in reg.pending_outbox())


def test_25_outbox_recovery_after_crash_between_register_and_dispatch(tmp_path):
    """Crash simulation: registration done, dispatch never ran -> the pending
    outbox row survives and is returned to the dispatcher (D9)."""
    reg, sid, ver = _registered(tmp_path)
    rows = reg.pending_outbox("RESEARCH")
    assert len(rows) == 1  # enqueued by ingestion, still PENDING (crash before drain)
    assert rows[0]["strategy_id"] == sid


# --------------------------------------------------------------------------
# 26-30 config, universe, guards (D7/D8)
# --------------------------------------------------------------------------


def test_26_config_unknown_key_rejected(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"bogus": 1}))
    with pytest.raises(ConfigError, match="unknown config keys"):
        load_config(p)


def test_27_config_cannot_loosen_guard(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"risk_guard": {"max_total_exposure": 3}}))
    with pytest.raises(ConfigError, match="loosen"):
        load_config(p)


def test_28_universe_gate_rejects_off_universe():
    v = SchemaValidator(allowed_universe=["EURUSD"])
    pkg, _, _, _ = v.validate_and_migrate(_load_sample("STRAT-2026-12-21-MOM001.json"))
    pkg["market_universe"] = ["EURUSD", "USDBTC"]
    ok, errs = v.validate(pkg)
    assert not ok and any("USDBTC" in e for e in errs)


def test_29_nzdusd_in_default_universe(tmp_path):
    cfg = _cfg(tmp_path)
    assert "NZDUSD" in cfg.research_universe


def test_30_risk_guard_stricter_values(tmp_path):
    cfg = _cfg(tmp_path)
    g = cfg.risk_guard
    assert g.max_total_exposure == 1
    assert g.max_new_entries_per_eat_day == 6
    assert g.max_entries_per_instrument_per_eat_day == 2
    assert g.max_simultaneous_positions == 3
    assert cfg.xauusd_execution_disabled is True


# --------------------------------------------------------------------------
# PROOFS + mandatory E2E (real in-process agents)
# --------------------------------------------------------------------------


def _full_chain(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("NEXUS_TRADING_FLOOR_DB", str(tmp_path / "tf.db"))
    cfg = _cfg(tmp_path, UNIVERSE)
    pipe = IngestionPipeline(cfg)
    (cfg.incoming_dir / "m.json").write_text(
        json.dumps(_load_sample("STRAT-2026-12-21-MOM001.json"))
    )
    summary = pipe.run_batch()
    assert summary["results"][0]["success"] is True

    from nexus_scalp.agents.gateway import TradingFloorGateway
    from nexus_scalp.agents.research_agent import ResearchAgent
    from nexus_scalp.agents.store import TradingFloorStore

    store = TradingFloorStore()
    agent = ResearchAgent(TradingFloorGateway(store=store), store)
    rd = ResearchDispatcher(pipe.registry, research_agent=agent)
    r_res = rd.drain()
    return pipe, store, agent, rd, r_res


def test_proof1_real_research_agent_consumes_candidate(tmp_path, monkeypatch):
    pipe, store, _agent, _rd, r_res = _full_chain(tmp_path, monkeypatch)
    events = r_res[0]["events"]
    assert any(e.startswith("RESEARCH_AGENT_INGESTED:") and not e.endswith(":0") for e in events)
    rows = store.query("SELECT kind FROM tf_research")
    assert any(r["kind"] == "strategy_candidate" for r in rows)
    assert (
        pipe.registry.get_status_snapshot("STRAT-2026-12-21-MOM001", "1.0.0")["research_status"]
        == "IMPLEMENTATION_READY"
    )


def test_proof2_reaches_real_backtesting_agent(tmp_path, monkeypatch):
    """Eligible, prepared candidate is dispatched to the REAL BacktestEngine.

    Data is a clearly-labeled FIXTURE dataset (provenance_extra.classification
    = FIXTURE); the engine, models, and result metrics are the real ones.
    """
    pipe, _store, _agent, _rd, _r_res = _full_chain(tmp_path, monkeypatch)

    from datetime import datetime, timedelta, timezone

    from nexus_scalp.research.backtest import BacktestEngine
    from nexus_scalp.research.models import ResearchDataset, ResearchSample

    t0 = datetime(2026, 12, 1, tzinfo=UTC)
    samples = []
    for i in range(40):
        r = 0.35 if i % 3 else -0.55
        samples.append(
            ResearchSample(
                sample_id=f"fx-{i}",
                experience_id="fx-run",
                idempotency_key=f"fx-{i}",
                decision_timestamp=t0 + timedelta(minutes=5 * i),
                outcome_timestamp=t0 + timedelta(minutes=5 * i + 20),
                symbol="EURUSD",
                strategy_id="STRAT-2026-12-21-MOM001",
                strategy_version="1.0.0",
                direction="LONG",
                entry_price=1.10,
                stop_loss=1.099,
                take_profit=1.102,
                realized_r=r,
                risk_distance=0.001,
            )
        )
    ds = ResearchDataset(
        dataset_id="FIXTURE-DATASET",
        samples=samples,
        provenance_extra={
            "classification": "FIXTURE",
            "reason": "mission-4 proof2 labeled fixture",
        },
    )

    engine = BacktestEngine()  # real engine, production-like (non-zero) friction
    ran = {}

    def real_runner(package, payload):
        res = engine.run(ds, package["strategy_id"], package["strategy_version"])
        ran["result"] = res
        verdict = (
            "PASSED"
            if res.total_trades >= 30 and res.expectancy_r > 0
            else ("FAILED" if res.expectancy_r <= 0 and res.total_trades >= 30 else "INCONCLUSIVE")
        )
        return {
            "verdict": verdict,
            "summary": f"expectancy_r={res.expectancy_r:.4f} trades={res.total_trades}",
            "classification": "FIXTURE",
        }

    bd = BacktestDispatcher(
        pipe.registry,
        backtest_runner=real_runner,
        data_probe=lambda: (True, "FIXTURE_LABELED_SYNTHETIC"),
    )
    results = bd.drain()
    assert results[0]["events"][0].startswith("BACKTEST_RESULT:")
    assert "result" in results[0]
    # REAL engine actually executed on the dataset:
    assert ran["result"].total_trades == 40
    assert ran["result"].dataset_id == "FIXTURE-DATASET"
    snap = pipe.registry.get_status_snapshot("STRAT-2026-12-21-MOM001", "1.0.0")
    assert snap["backtest_status"] in {"PASSED", "FAILED", "INCONCLUSIVE"}
    # classification recorded, never claimed authentic:
    assert results[0]["result"]["classification"] == "FIXTURE"


def test_proof3_governance_blocks_promotion_bypasses(tmp_path, monkeypatch):
    pipe, _store, _agent, _rd, _r_res = _full_chain(tmp_path, monkeypatch)
    reg = pipe.registry
    sid, ver = "STRAT-2026-12-21-MOM001", "1.0.0"
    for target in ("CHAMPION", "APPROVED_FOR_LIVE", "LIVE_EXECUTION_ENABLED", "LIVE"):
        with pytest.raises(ValueError, match="Forbidden"):
            reg.update_status(sid, ver, "governance", target)
        with pytest.raises(ValueError, match="Forbidden"):
            reg.update_status(sid, ver, "promotion", target)
    snap = reg.get_status_snapshot(sid, ver)
    assert snap["governance_status"] == "NOT_STARTED"
    assert snap["promotion_status"] == "NOT_ELIGIBLE"


def test_e2e_full_chain_stays_untested_without_mt5(tmp_path, monkeypatch):
    """Mandated E2E: UNTESTED package -> ingest -> registry -> real research
    job + result -> artifact -> eligible-only backtest dispatch -> status
    persistence -> STAYS blocked/untested without MT5 evidence -> zero broker
    mutations."""
    pipe, _store, _agent, _rd, _r_res = _full_chain(tmp_path, monkeypatch)

    # Default probe is the production probe: sandbox reports NOT connected.
    assert default_authentic_data_probe() == (False, "MT5_NOT_CONNECTED")
    bd = BacktestDispatcher(pipe.registry)  # default honest probe, default runner
    b_res = bd.drain()
    assert b_res[0]["events"] == ["BLOCKED_DATA_UNAVAILABLE:MT5_NOT_CONNECTED"]

    snap = pipe.registry.get_status_snapshot("STRAT-2026-12-21-MOM001", "1.0.0")
    assert snap["research_status"] == "BLOCKED_DATA_UNAVAILABLE"
    assert snap["backtest_status"] == "BLOCKED_DATA_UNAVAILABLE"
    assert snap["out_of_sample_status"] == "UNTESTED"
    assert snap["robustness_status"] == "UNTESTED"
    assert snap["governance_status"] == "NOT_STARTED"
    assert snap["promotion_status"] == "NOT_ELIGIBLE"

    # D12 sequencing evidence in history: backtest enqueue only after artifact.
    hist = pipe.registry.get_status_history("STRAT-2026-12-21-MOM001", "1.0.0")
    research_seq = [h["to_status"] for h in hist if h["track"] == "research"]
    assert research_seq.index("IMPLEMENTATION_READY") < research_seq.index("BACKTEST_PENDING")

    # Zero broker mutation surfaces imported by the pipeline:
    import nexus_scalp.strategy_research.dispatch as d
    import nexus_scalp.strategy_research.ingestion as ing

    for mod in (d, ing):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        import_lines = [
            ln.strip() for ln in src.splitlines() if ln.strip().startswith(("import ", "from "))
        ]
        joined = "\n".join(import_lines)
        assert "execution" not in joined and "order_manager" not in joined


def test_ingestion_rejection_writes_durable_audit(tmp_path):
    cfg = _cfg(tmp_path, UNIVERSE)
    pipe = IngestionPipeline(cfg)
    (cfg.incoming_dir / "bad.json").write_text("{not json")
    summary = pipe.run_batch()
    assert summary["results"][0]["status"] == "JSON_LOAD_FAILED"
    assert summary["queue_health"]["rejected_count"] == 1
