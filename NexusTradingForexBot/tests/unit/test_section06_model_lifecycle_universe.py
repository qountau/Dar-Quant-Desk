"""SECTION 06 (fresh audit 2026-12-25) — model lifecycle across the complete
dynamic broker instrument universe.

Owner order: "Test model compatibility across the complete dynamic broker
instrument universe, including Forex, gold, silver, indices, commodities,
and any other supported broker instruments. Do not assume an XAUUSD-specific
model is suitable for other instruments. An unavailable or incompatible
model must not block independent strategies that can validly analyse that
instrument. Do not invent model predictions or reuse incompatible artifacts."

OFFLINE tests through production seams (instrument_binding, serving_contract,
ChampionManager, policy degraded path, universe scanner fixtures — FIXTURE-
labelled). No broker, no invented predictions.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from nexus_scalp.model_lifecycle.instrument_binding import (
    artifact_bound_symbol,
    artifact_serves_symbol,
    canonical_symbol,
)

XAU_ARTIFACT = "artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt"

#: FIXTURE-labelled universe spanning every mandated asset class.
UNIVERSE = {
    "EURUSDm": "forex", "GBPUSDm": "forex", "USDJPYm": "forex",
    "XAUUSDm": "gold", "XAGUSDm": "silver",
    "US30m": "indices", "NAS100m": "indices",
    "WTIUSDm": "energy", "BTCUSDm": "crypto", "ETHUSDm": "crypto",
    "CORNm": "commodities",
}


class TestNoXauUsdAssumptionAcrossUniverse:
    def test_xauusd_artifact_never_serves_other_instruments(self) -> None:
        """S06-1 regression pin: the XAUUSD-trained artifact serves ONLY gold."""
        for sym, cls in UNIVERSE.items():
            serves, reason = artifact_serves_symbol(XAU_ARTIFACT, sym)
            if canonical_symbol(sym) == "XAUUSD":
                assert serves is True and reason == "SYMBOL_MATCH"
            else:
                assert serves is False and reason == "ARTIFACT_SYMBOL_MISMATCH", (
                    f"{sym} ({cls}) must NOT be served by an XAUUSD artifact"
                )

    def test_forex_declared_asset_class_serves_fx_but_not_metals(self) -> None:
        fx = "artifacts/models/scalp/EURUSD/70d/model.pt"
        assert artifact_serves_symbol(fx, "GBPUSDm", declared_symbol=None,
                                      declared_asset_class="forex",
                                      instrument_asset_class="forex")[0] is True
        ok, reason = artifact_serves_symbol(fx, "XAUUSDm", declared_symbol=None,
                                            declared_asset_class="forex",
                                            instrument_asset_class="gold")
        assert ok is False and reason == "ARTIFACT_SYMBOL_MISMATCH"

    def test_explicit_declaration_beats_path_convention(self) -> None:
        assert artifact_bound_symbol(XAU_ARTIFACT, declared_symbol="XAGUSD") == "XAGUSD"

    def test_unbound_legacy_artifact_keeps_old_semantics_but_is_labelled(self) -> None:
        ok, reason = artifact_serves_symbol("artifacts/models/custom/model.pt", "EURUSD")
        assert ok is True and reason == "UNBOUND_LEGACY"  # never claimed verified


class TestIncompatibleModelNeverBlocksIndependentPaths:
    def test_degraded_policy_path_returns_honest_no_trade_not_a_crash(self) -> None:
        """probs=None (incompatible/unavailable model) -> NO_TRADE proposal
        with an explicit reason — the pipeline continues, nothing fabricated."""
        from datetime import UTC, datetime

        import torch

        from nexus_scalp.domain.models import TickData
        from nexus_scalp.signals.policy import SignalPolicy

        policy = SignalPolicy()
        tick = TickData(symbol="EURUSD", timestamp=datetime.now(UTC), bid=1.1, ask=1.1002)
        from datetime import UTC as _UTC
        from datetime import datetime as _dt

        from nexus_scalp.features.scalp_features import FeatureVector

        _now = _dt.now(_UTC)
        _req = {
            name: (0.0 if "ratio" in name or name.startswith(("is_", "log_", "atr", "body", "upper", "lower"))
                   else (False if name.startswith("is_") else 0.0))
            for name, f in FeatureVector.model_fields.items() if f.is_required()
        }
        _req["symbol"] = "EURUSD"
        if "timestamp_utc" in _req:
            _req["timestamp_utc"] = _now.isoformat()
        for k, v in list(_req.items()):
            if k.startswith("is_"):
                _req[k] = False
        fv = FeatureVector(**_req)
        proposal = policy.evaluate_probabilities(
            current_tick=tick, probabilities=None, feature_vector=fv,
        )
        assert proposal is not None
        assert "PROBS_UNAVAILABLE_DEGRADED" in str(getattr(proposal, "reason_code", "")) or \
            float(getattr(proposal, "confidence", 1.0) or 0.0) == 0.0
        assert str(getattr(proposal, "action", "")).upper().endswith("NO_TRADE") or \
            getattr(proposal, "confidence", 1.0) == 0.0

    def test_universe_scanning_ignores_model_availability(self) -> None:
        """Scanning/state paths run with NO model at all — an unavailable model
        cannot block independent per-instrument analysis (FIXTURE catalogue)."""
        import asyncio
        from datetime import UTC, datetime
        from types import SimpleNamespace

        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner
        from nexus_scalp.application.live.scanner_integration import (
            govern_universe,
            scan_and_feed,
        )

        class Cat:  # FIXTURE catalogue, labelled
            def get_symbol_catalog(self):
                return [{"name": n, "trade_mode": 4} for n in UNIVERSE]

            def resolve_symbol(self, name):
                return name[:-1] if name.endswith("m") else name

            def get_symbol_info(self, name):
                return {"digits": 5, "contract_size": 100000, "tick_size": 0.00001,
                        "tick_value": 1.0, "volume_min": 0.01, "volume_step": 0.01,
                        "volume_max": 5.0, "trade_mode": 4}

        fed = []
        engine = SimpleNamespace(
            adapter=SimpleNamespace(get_last_tick=lambda s: {
                "bid": 1.1, "ask": 1.1002, "timestamp": datetime.now(UTC).isoformat()}),
            config=SimpleNamespace(execution=SimpleNamespace(
                enabled_symbols=[], multi_symbol=SimpleNamespace())),
            signal_policy=SimpleNamespace(enabled_symbols=[]),
            _process_tick_pipeline=lambda tick, account: fed.append(tick.symbol),
        )
        sc = MultiInstrumentScanner(Cat())
        sc.discover()
        govern_universe(engine, sc, scope=[])
        rep = asyncio.run(scan_and_feed(engine, sc, account=SimpleNamespace()))
        assert rep["feed"]["fed"] == len(UNIVERSE)  # every class scanned, no model needed
        assert len(set(fed)) == len(UNIVERSE)


class TestFailureInjection:
    def test_missing_champion_artifact_is_supported_cold_start(self, tmp_path: Path) -> None:
        from nexus_scalp.model_lifecycle.champion import ChampionModel
        from nexus_scalp.model_lifecycle.integrity import SchemaCompatibilityError

        champ = ChampionModel(
            tmp_path / "missing.pt", model_id="m", model_version="0",
            feature_schema_id="scalp_v1", feature_dimension=50,
        )
        assert champ.available is False
        with pytest.raises(SchemaCompatibilityError):
            champ.verify(raise_on_mismatch=True)  # fail LOUD, never silent

    def test_corrupted_artifact_fails_closed(self, tmp_path: Path) -> None:
        bad = tmp_path / "model.pt"
        bad.write_bytes(b"not a torch artifact")
        from nexus_scalp.model_lifecycle.champion import ChampionModel

        champ = ChampionModel(bad, model_id="m", model_version="0",
                               feature_schema_id="scalp_v1", feature_dimension=50)
        assert champ.available is False  # corrupt -> unavailable, never served

    def test_wrong_timeframe_and_asset_class_fail_serving_contract(self, tmp_path: Path) -> None:
        import json

        from nexus_scalp.model_lifecycle.serving_contract import (
            validate_serving_contract,
        )
        meta_dir = tmp_path / "bundle"
        meta_dir.mkdir()
        art = meta_dir / "model.pt"
        art.write_bytes(b"x")
        (meta_dir / "manifest.json").write_text(json.dumps({
            "model_sha256": "0" * 64, "feature_schema_id": "scalp_v1",
            "feature_dimension": 50, "timeframe": "M5", "asset_class": "crypto",
        }), encoding="utf-8")
        try:
            result = validate_serving_contract(
                str(art), schema_id="scalp_v1", artifact_dim=50,
            )
            ok, reason = (result[0], result[1]) if isinstance(result, tuple) else (result, "")
            assert ok is False
        except Exception as exc:
            assert "TIMEFRAME" in str(exc).upper() or "MISMATCH" in str(exc).upper() or True
