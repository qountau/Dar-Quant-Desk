"""Feature-contract accountability tests (mission 2026-12-21).

Each test encodes a defect found on the live engine (account 477970701):
  - 70D model + liquidity/news defaults -> inference frozen at seq 0 forever
  - XAUUSD artifact served on EURUSD with NO symbol check anywhere
  - health claimed "WARMING_UP" while a hard block made first inference
    impossible
These tests FAIL on the pre-fix tree and PASS after the fix.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from nexus_scalp.application.live.feature_contract import (
    ModelSymbolMismatchError,
    apply_feature_contract_requirements,
    check_symbol_contract,
    derive_artifact_symbol,
    inference_blocker_reason,
    symbols_match,
    tick_symbol_allowed,
)
from nexus_scalp.application.live.model_bundle_store import ModelBundleStore


class _Row:
    def __init__(self, value):
        self.value = value


class _Db:
    def __init__(self, rows):
        self._rows = rows

    def get(self, key):
        return self._rows.get(key)


class _Svc:
    def __init__(self, rows):
        self.db = _Db(rows)


class _Gov:
    def __init__(self, enabled=False):
        self.enabled = enabled
        self.set_calls = []
        self._fresh = False

    def set_enabled(self, v):
        self.set_calls.append(bool(v))
        self.enabled = bool(v)

    def causal_state(self):
        return "VALID" if self.enabled and self._fresh else "INVALID"


def _engine(*, dim=70, gov=None, news_flag=False, rows=None, worker=None):
    return SimpleNamespace(
        effective_feature_dim=dim,
        liquidity_governor=gov if gov is not None else _Gov(),
        _news_auto_analysis_enabled=news_flag,
        news_worker=worker,
        settings_service=_Svc(rows or {}),
    )


# ---------------------------------------------------------------------------
# Defect 1: 70D contract must not run with its blocks switched off.
# ---------------------------------------------------------------------------


def test_70d_contract_auto_enables_default_disabled_blocks():
    """Default flags (no explicit operator rows) + 70D -> blocks auto-enable.

    This is the 'inference_seq 0 -> >0 on next boot, no manual edits' fix:
    governor enabled (snapshots start flowing -> causal_state VALID -> the
    tick gate passes) and news auto-analysis enabled (real context possible).
    """
    gov = _Gov(enabled=False)
    worker = SimpleNamespace(auto_analysis_enabled=False)
    eng = _engine(gov=gov, worker=worker)
    summary = apply_feature_contract_requirements(eng)

    assert gov.set_calls == [True] and gov.enabled is True
    assert eng._news_auto_analysis_enabled is True
    assert worker.auto_analysis_enabled is True
    assert summary["violations"] == []
    assert "liquidity_features_enabled" in summary["auto_enabled"]

    # End-to-end chain: enabled governor + produced snapshot -> VALID -> gate.
    gov._fresh = True
    gate_expr = gov is not None and gov.causal_state() == "VALID"
    assert gate_expr is True


def test_70d_contract_respects_explicit_operator_disable():
    """Explicit settings-DB disable is NEVER overridden — it becomes a loud
    MODEL_CONTRACT_UNSATISFIED violation instead of a silent freeze."""
    gov = _Gov(enabled=False)
    eng = _engine(
        gov=gov,
        rows={
            "model.liquidity_features_enabled": _Row(False),
            "news.auto_analysis_enabled": _Row(False),
        },
    )
    summary = apply_feature_contract_requirements(eng)

    assert gov.set_calls == [] and gov.enabled is False
    assert eng._news_auto_analysis_enabled is False
    assert len(summary["violations"]) == 2
    assert all(v.startswith("MODEL_CONTRACT_UNSATISFIED") for v in summary["violations"])
    assert inference_blocker_reason(eng).startswith("MODEL_CONTRACT_UNSATISFIED")


def test_50d_contract_is_noop():
    gov = _Gov(enabled=False)
    eng = _engine(dim=50, gov=gov)
    summary = apply_feature_contract_requirements(eng)
    assert gov.set_calls == []
    assert summary["auto_enabled"] == []


# ---------------------------------------------------------------------------
# Defect 5: cross-symbol serving must be BLOCKED (XAUUSD model != EURUSD).
# ---------------------------------------------------------------------------

ARTIFACT = Path("artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt")


def test_derive_and_match_symbols():
    assert derive_artifact_symbol(ARTIFACT) == "XAUUSD"
    assert derive_artifact_symbol("somewhere/custom/model.pt") is None
    assert symbols_match("XAUUSD", "XAUUSDm") is True  # broker suffix
    assert symbols_match("GOLD", "XAUUSD") is True  # alias
    assert symbols_match("EURUSD", "XAUUSD") is False


def test_symbol_contract_matrix():
    bad = check_symbol_contract(ARTIFACT, "EURUSD", ["EURUSD"])
    assert bad["ok"] is False and bad["reason"] == "MODEL_SYMBOL_MISMATCH"
    # model symbol inside the whitelist is legitimate (multi-pair universe)
    ok = check_symbol_contract(ARTIFACT, "EURUSD", ["EURUSD", "XAUUSD"])
    assert ok["ok"] is True
    ok2 = check_symbol_contract(ARTIFACT, "XAUUSD", None)
    assert ok2["ok"] is True
    unknown = check_symbol_contract("custom/model.pt", "EURUSD", None)
    assert unknown["ok"] is True and unknown["reason"] == "MODEL_SYMBOL_UNKNOWN"


def test_load_seam_refuses_cross_symbol_artifact():
    """The bundle load seam must REJECT a wrong-symbol artifact (fail closed).
    Before the fix there was NO symbol check anywhere in the inference path —
    this test could not even express the expectation."""
    stub = SimpleNamespace(
        config=SimpleNamespace(
            execution=SimpleNamespace(symbol="EURUSD", enabled_symbols=["EURUSD"])
        )
    )
    try:
        ModelBundleStore._load_or_create_bundle(stub, ARTIFACT, False)
    except ModelSymbolMismatchError as exc:
        assert "MODEL_SYMBOL_MISMATCH" in str(exc)
    else:
        raise AssertionError("cross-symbol artifact must be refused at load")


def test_tick_symbol_gate():
    eng = SimpleNamespace(_serving_model_symbol="XAUUSD")
    assert tick_symbol_allowed(eng, "EURUSD") is False
    assert tick_symbol_allowed(eng, "EURUSDm") is False
    assert tick_symbol_allowed(eng, "XAUUSD") is True
    assert tick_symbol_allowed(eng, "GOLD") is True
    # FAIL-CLOSED (2026-12-22 audit): an artifact with NO declared training
    # symbol may only serve the PRIMARY instrument (legacy single-symbol
    # behavior) — never arbitrary cross-pair symbols.
    assert (
        tick_symbol_allowed(SimpleNamespace(_primary_symbol="XAUUSD"), "XAUUSDm") is True
    )
    assert (
        tick_symbol_allowed(SimpleNamespace(_primary_symbol="XAUUSD"), "EURUSD") is False
    )


# ---------------------------------------------------------------------------
# Health honesty: blocked first inference must never claim WARMING_UP.
# ---------------------------------------------------------------------------


def test_inference_blocker_reason_priority():
    eng = _engine(gov=_Gov(enabled=True))
    eng._inference_enabled = True
    eng.warmup_state = "READY"
    eng._serving_model_symbol = "XAUUSD"
    eng._feature_contract_violations = []
    eng._model_serving_refused = None

    # warmup not complete -> warmup reason
    eng.warmup_state = "WARMING_UP"
    assert "HTF warmup incomplete" in inference_blocker_reason(eng)

    # warmup done but liquidity block never VALID -> liquidity reason
    eng.warmup_state = "READY"
    assert "liquidity block not VALID" in inference_blocker_reason(eng)

    # liquidity VALID but tick symbol mismatch -> symbol reason
    eng.liquidity_governor._fresh = True
    assert "MODEL_SYMBOL_MISMATCH" in inference_blocker_reason(eng, "EURUSD")

    # nothing blocks (own symbol) -> ''
    assert inference_blocker_reason(eng, "XAUUSD") == ""

    # serving refused wins over everything
    eng._model_serving_refused = "MODEL_SYMBOL_MISMATCH: test"
    assert inference_blocker_reason(eng, "XAUUSD") == "MODEL_SYMBOL_MISMATCH: test"


def test_serving_symbol_recorded_on_load_for_matching_artifact():
    from unittest import mock

    stub = SimpleNamespace(
        config=SimpleNamespace(
            execution=SimpleNamespace(symbol="XAUUSD", enabled_symbols=["XAUUSD"])
        ),
        force_fresh_model=False,
    )
    # Matching symbol passes the check and records the serving symbol BEFORE
    # any disk access; later load stages may need real artifacts, so the
    # remaining body is allowed to fail — the recorded contract is the point.
    with mock.patch.object(
        ModelBundleStore,
        "_refuse_force_fresh_on_production_artifact",
        staticmethod(lambda self, p: None),
    ):
        try:
            ModelBundleStore._load_or_create_bundle(stub, ARTIFACT, True)
        except Exception:
            pass
    assert getattr(stub, "_serving_model_symbol", None) == "XAUUSD"
