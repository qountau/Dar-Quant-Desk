"""SECTION 06 fresh pass — universe-wide model compatibility pins.

Isolated fixture units over REAL machinery (feature contract, load
integrity, feature engine): NO real broker, NO real champion artifact, NO
orders. Pins S6-8 (digit-preserving symbol identity) and S6-9
(declaration/path conflict refusal + optional declarations binding), plus
the owner's special-attention matrix: full broker-universe compatibility,
gold & non-Forex, missing/incompatible model handling.
"""

from __future__ import annotations

import json

import pytest

from nexus_scalp.application.live.feature_contract import (
    check_symbol_contract,
    declaration_path_conflict,
    derive_artifact_symbol,
    symbols_match,
    tick_symbol_allowed,
)


def _bundle(tmp_path, path_sym, meta_symbol=None, name="model.pt"):
    d = tmp_path / "models" / "scalp" / path_sym
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(b"weights-fixture")
    if meta_symbol is not None:
        (d / "model.meta.json").write_text(json.dumps({"symbol": meta_symbol}), encoding="utf-8")
    return p


class TestS68DigitSymbolIdentity:
    @pytest.mark.parametrize(
        "a,b,expected",
        [
            ("US30", "US500", False),
            ("US30", "US100", False),
            ("GER40", "GER30", False),
            ("US30", "US30", True),
            ("US30", "US30m", True),      # alphabetic broker suffix OK
            ("US500", "US500pro", True),
            ("XAUUSD", "XAUUSD2", False),  # digit suffix is NOT a broker suffix
            ("XAUUSD", "XAUUSDm", True),
            ("EURUSD", "EURUSDmicro", False),  # >3 char suffix refused
            ("XAUUSD", "XAGUSD", False),
            ("BTCUSD", "ETHUSD", False),
            ("BTCUSD", "BTCUSDT", True),   # <=3 alpha suffix, same root
            ("JP225", "JP225", True),
            ("UK100", "UK100.cash", False),
        ],
    )
    def test_symbol_identity_matrix(self, a, b, expected):
        assert symbols_match(a, b) is expected

    def test_derivation_preserves_digits(self, tmp_path):
        p = _bundle(tmp_path, "US30")
        assert derive_artifact_symbol(p) == "US30"
        p2 = _bundle(tmp_path, "GER40", meta_symbol="GER40")
        assert derive_artifact_symbol(p2) == "GER40"


class TestS69DeclarationConflict:
    def test_tampered_meta_symbol_on_canonical_path_is_refused(self, tmp_path):
        """The attack: champion bundle at scalp/XAUUSD/ whose meta symbol is
        rewritten to EURUSD (weights digest still valid). The load seam must
        refuse with MODEL_SYMBOL_DECLARATION_CONFLICT."""
        p = _bundle(tmp_path, "XAUUSD", meta_symbol="EURUSD")
        conflict = declaration_path_conflict(p)
        assert conflict and conflict["meta_symbol"] == "EURUSD" and conflict["path_symbol"] == "XAUUSD"
        verdict = check_symbol_contract(p, "EURUSD", ["EURUSD"])
        assert verdict["ok"] is False
        assert verdict["reason"] == "MODEL_SYMBOL_DECLARATION_CONFLICT"

    def test_agreeing_sources_pass(self, tmp_path):
        p = _bundle(tmp_path, "XAUUSD", meta_symbol="XAUUSD")
        assert declaration_path_conflict(p) is None
        verdict = check_symbol_contract(p, "XAUUSD", ["XAUUSD", "EURUSD"])
        assert verdict["ok"] is True and verdict["reason"] == "MODEL_SYMBOL_MATCH"

    def test_gold_alias_spelling_difference_is_not_a_conflict(self, tmp_path):
        p = _bundle(tmp_path, "XAUUSD", meta_symbol="GOLD")
        assert declaration_path_conflict(p) is None

    def test_meta_precedence_pin_is_preserved(self, tmp_path):
        """S6-4 pinned behavior: derive still RETURNS the meta value; the
        conflict refusal is a load-seam verdict, not a derivation change."""
        p = _bundle(tmp_path, "XAUUSD", meta_symbol="EURUSD")
        assert derive_artifact_symbol(p) == "EURUSD"

    def test_declarations_binding_tamper_detected(self, tmp_path):
        import hashlib

        from nexus_scalp.model_lifecycle.load_integrity import verify_declarations_binding

        d = tmp_path / "b"
        d.mkdir()
        model = d / "model.pt"
        model.write_bytes(b"w")
        decl = {"symbol": "XAUUSD", "timeframe": "M1", "asset_class": "metal"}
        canon = json.dumps(decl, sort_keys=True, separators=(",", ":"))
        good = hashlib.sha256(canon.encode()).hexdigest()
        rec = dict(decl)
        rec["declarations_sha256"] = good
        (d / "model.meta.json").write_text(json.dumps(rec), encoding="utf-8")
        ok, reason = verify_declarations_binding(model)
        assert ok and "verified" in reason
        # tamper: change symbol after binding
        rec["symbol"] = "EURUSD"
        (d / "model.meta.json").write_text(json.dumps(rec), encoding="utf-8")
        ok2, reason2 = verify_declarations_binding(model)
        assert ok2 is False and "mismatch" in reason2
        # legacy record without the field: allowed, honestly labelled
        (d / "model.meta.json").write_text(json.dumps({"symbol": "XAUUSD"}), encoding="utf-8")
        ok3, reason3 = verify_declarations_binding(model)
        assert ok3 is True and "UNBOUND_DECLARATION" in reason3


class TestUniverseWideServingGate:
    class _Eng:
        def __init__(self, serving, primary="XAUUSD"):
            self._serving_model_symbol = serving
            self._primary_symbol = primary

    def test_declared_index_model_serves_only_its_own_index(self):
        eng = self._Eng("US30")
        assert tick_symbol_allowed(eng, "US30") is True
        assert tick_symbol_allowed(eng, "US30m") is True
        assert tick_symbol_allowed(eng, "US500") is False, "different index never served"
        assert tick_symbol_allowed(eng, "XAUUSD") is False
        assert tick_symbol_allowed(eng, "EURUSD") is False

    def test_gold_model_never_serves_other_asset_classes(self):
        eng = self._Eng("XAUUSD")
        for foreign in ("EURUSD", "XAGUSD", "US30", "BTCUSD", "USOIL"):
            assert tick_symbol_allowed(eng, foreign) is False, foreign
        assert tick_symbol_allowed(eng, "GOLD") is True
        assert tick_symbol_allowed(eng, "XAUUSDm") is True

    def test_undeclared_model_serves_primary_only(self):
        eng = self._Eng(None, primary="XAUUSD")
        assert tick_symbol_allowed(eng, "XAUUSD") is True
        assert tick_symbol_allowed(eng, "EURUSDm") is False

    def test_incompatible_model_rejected_at_load_with_reason(self, tmp_path):
        p = _bundle(tmp_path, "US30")
        verdict = check_symbol_contract(p, "XAUUSD", ["XAUUSD", "EURUSD"])
        assert verdict["ok"] is False and verdict["reason"] == "MODEL_SYMBOL_MISMATCH"
        assert "remedy" in verdict
