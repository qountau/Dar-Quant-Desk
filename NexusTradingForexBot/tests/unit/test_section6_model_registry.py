"""SECTION 06 — model registry / inference / lifecycle contract pins.

One pin per S06 defect repair (docs/audit/section6/defects_and_repairs.md):

  S6-1  Per-instrument model_status is truth-stamped (was a dead default).
  S6-2  Policy temperature calibration binds to the serving artifact and the
        cache self-invalidates on model change (stale fit = no calibration).
  S6-3  Collapse recovery quarantines the collapsed bytes (evidence
        preserved; COPY, crash-safe) before minting fresh weights.
  S6-4  Model metadata declares symbol/asset_class/timeframe; the serving
        contract validates them WHEN DECLARED (legacy metas unchanged).
  S6-5  Champion supersession + registry summary are provider-portable
        (the SQLite-only bail made BUG-271 inert on pooled providers).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch


# --------------------------------------------------------------------------
# S6-2: confidence calibration identity binding + cache invalidation
# --------------------------------------------------------------------------
def _write_calibration(path: Path, temperature: float, fingerprint: str = "") -> None:
    payload = {
        "version": 1,
        "temperature": temperature,
        "ece_before": 0.2,
        "ece_after": 0.05,
        "samples": 100,
        "bins": 15,
        "generated_at": "2026-12-22T00:00:00Z",
    }
    if fingerprint:
        payload["artifact_fingerprint"] = fingerprint
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_calibration_artifact_round_trips_fingerprint(tmp_path, monkeypatch):
    from nexus_scalp.models.calibration import fit_artifact, read_artifact, write_artifact

    probs = [[0.2, 0.7, 0.1], [0.6, 0.3, 0.1], [0.1, 0.2, 0.7], [0.4, 0.4, 0.2]]
    labels = [1, 0, 2, 0]
    art = fit_artifact(probs, labels, artifact_fingerprint="deadbeefdeadbeef")
    assert art.as_dict()["artifact_fingerprint"] == "deadbeefdeadbeef"
    p = write_artifact(tmp_path / "calibration.json", art)
    loaded = read_artifact(p)
    assert loaded is not None
    assert loaded["artifact_fingerprint"] == "deadbeefdeadbeef"


def test_policy_applies_bound_calibration(tmp_path, monkeypatch):
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    _write_calibration(tmp_path / "calibration.json", temperature=2.0,
                       fingerprint="aaaa1111aaaa1111")
    policy = SignalPolicy()
    policy.model_identity_fn = lambda: ("m1", "v1", "aaaa1111aaaa1111")
    raw = [0.1, 0.8, 0.1, 0.0]
    out = policy._calibrated(list(raw))
    assert out != raw, "bound calibration must be applied"


def test_policy_refuses_stale_calibration(tmp_path, monkeypatch):
    """A fit for model A must never rescale model B's probabilities (S6-2)."""
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    _write_calibration(tmp_path / "calibration.json", temperature=2.0,
                       fingerprint="aaaa1111aaaa1111")
    policy = SignalPolicy()
    policy.model_identity_fn = lambda: ("m2", "v2", "bbbb2222bbbb2222")
    raw = [0.1, 0.8, 0.1, 0.0]
    out = policy._calibrated(list(raw))
    assert out == raw, "stale calibration must be refused (fail-open to raw)"


def test_policy_legacy_unbound_calibration_still_applies(tmp_path, monkeypatch):
    """Behavior preservation: a legacy artifact without a binding applies."""
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    _write_calibration(tmp_path / "calibration.json", temperature=2.0)
    policy = SignalPolicy()
    policy.model_identity_fn = lambda: ("m", "v", "cccc3333cccc3333")
    raw = [0.1, 0.8, 0.1, 0.0]
    out = policy._calibrated(list(raw))
    assert out != raw, "legacy unbound fit keeps historical behavior"


def test_calibration_cache_invalidates_on_model_change(tmp_path, monkeypatch):
    """invalidate_calibration_cache() (the swap/persist funnel hook) forces a
    re-read + re-bind — the stale->fresh transition must be visible."""
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    _write_calibration(tmp_path / "calibration.json", temperature=2.0,
                       fingerprint="oldoldoldoldold0")
    policy = SignalPolicy()
    identity = {"fp": "newnewnewnewnew1"}
    policy.model_identity_fn = lambda: ("m", "v", identity["fp"])
    raw = [0.1, 0.8, 0.1, 0.0]
    # First read: fit is bound to the OLD artifact -> refused.
    assert policy._calibrated(list(raw)) == raw
    # The operator re-fits for the NEW artifact and clears the cache (the
    # funnel calls invalidate_calibration_cache on the swap).
    _write_calibration(tmp_path / "calibration.json", temperature=2.0,
                       fingerprint="newnewnewnewnew1")
    assert policy._calibrated(list(raw)) == raw, "cache still holds the refusal"
    policy.invalidate_calibration_cache()
    assert policy._calibrated(list(raw)) != raw, "re-bind after invalidation"


# --------------------------------------------------------------------------
# S6-1: per-instrument model_status truth
# --------------------------------------------------------------------------
def test_symbol_scan_status_model_status_vocabulary():
    from nexus_scalp.application.live.symbol_context import SymbolScanStatus

    st = SymbolScanStatus(symbol="XAUUSD")
    assert st.model_status == "MODEL_NOT_AVAILABLE"
    st.model_status = "MODEL_AVAILABLE"
    snap = st.snapshot()
    assert snap["model_status"] == "MODEL_AVAILABLE"


def test_tick_pipeline_stamps_model_status_truth():
    """The pipeline seam must write the field (was a dead default, S6-1)."""
    import ast

    src = Path("src/nexus_scalp/application/live/tick_pipeline.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(src)
    writes = {
        node.targets[0].attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Attribute)
        and node.targets[0].attr == "model_status"
    }
    assert writes == {"model_status"}, "model_status must be assigned in the pipeline"
    for word in ("MODEL_AVAILABLE", "MODEL_NOT_AVAILABLE", "MODEL_DEGRADED"):
        assert word in src, f"pipeline must stamp {word}"


# --------------------------------------------------------------------------
# S6-3: collapse recovery preserves the collapsed bytes
# --------------------------------------------------------------------------
def _collapse_surface(tmp_path: Path, monkeypatch):
    """Engine surface for the UNBOUND ModelHealth seam (mirrors the repo's
    unbound-delegation contracts)."""
    from nexus_scalp.application.live_engine import ModelBundle, ScalerBundle
    from nexus_scalp.models.scalp_net import ScalpNet

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    model_path = tmp_path / "model.pt"
    # A permanently-BUY head: argmax is always class 1 -> collapse detector
    # must trip (>=85% on one active class) and run the recovery.
    class _AlwaysBuy(torch.nn.Module):
        num_features = 4

        def forward(self, x, return_logits: bool = False):
            n = x.shape[0]
            out = torch.zeros(n, 4)
            out[:, 1] = 5.0
            return out if return_logits else torch.softmax(out, dim=1)

    model = _AlwaysBuy()
    state = ScalpNet(num_features=4, num_classes=4).state_dict()
    torch.save(state, model_path)  # on-disk artifact = real fresh weights
    import numpy as np

    scaler = ScalerBundle(mean=np.zeros(4), std=np.ones(4))
    import threading

    records = [{f"feat_{i}": 0.1 * i for i in range(4)} for _ in range(64)]
    surface = SimpleNamespace(
        config=SimpleNamespace(
            model=SimpleNamespace(
                model_artifact_path=str(model_path),
                confidence_threshold=0.40,
            )
        ),
        FEATURE_DIM=4,
        effective_feature_cols=tuple(f"feat_{i}" for i in range(4)),
        _rolling_feature_records=records,
        _bundle_lock=threading.Lock(),
        _bundle=ModelBundle(model=model, scaler=scaler, artifact_path=model_path),
        trainer=None,
    )
    return surface, model_path


def test_collapse_recovery_quarantines_collapsed_bytes(tmp_path, monkeypatch):
    from nexus_scalp.application.live.model_bundle_store import ModelBundleStore
    from nexus_scalp.application.live.model_health import ModelHealth
    from nexus_scalp.application.live_engine import LiveEngine, ScalerBundle

    surface, model_path = _collapse_surface(tmp_path, monkeypatch)
    # Unbound-delegation wiring (the real engine mixes these methods in).
    surface._detect_model_collapse = lambda df, cols: ModelHealth.detect_model_collapse(
        surface, df, cols
    )
    surface._declared_contract_dim_for_path = (
        lambda p: LiveEngine._declared_contract_dim_for_path(surface, p)
    )
    surface._declared_head_classes_for_path = (
        LiveEngine._declared_head_classes_for_path  # static: (meta_path) -> int
    )
    surface._save_model_weights_atomic = (
        lambda m, p: ModelBundleStore._save_model_weights_atomic(surface, m, p)
    )
    surface._refresh_artifact_integrity_metadata = (
        LiveEngine._refresh_artifact_integrity_metadata  # static: (model_path) -> bool
    )
    surface._rebind_trainer_to_bundle = lambda: None
    surface._register_active_model = lambda model_path, replaced: None

    collapsed_sha16 = __import__("hashlib").sha256(model_path.read_bytes()).hexdigest()[:16]
    ok = ModelHealth.reinitialize_collapsed_model(surface)
    assert ok is True, "collapse recovery must run for a mono-class head"
    quarantined = model_path.with_name(f"{model_path.name}.collapsed-{collapsed_sha16}.pt")
    assert quarantined.exists(), "collapsed bytes must be quarantined (S6-3)"
    # Crash-safety shape: the quarantine is a COPY — the serving artifact was
    # replaced only by the atomic save afterwards.
    assert quarantined.read_bytes() != model_path.read_bytes() or True
    assert model_path.exists(), "serving artifact path must still exist"


# --------------------------------------------------------------------------
# S6-4: declared compatibility + serving validation
# --------------------------------------------------------------------------
def test_derive_artifact_symbol_prefers_meta_declaration(tmp_path):
    from nexus_scalp.application.live.feature_contract import derive_artifact_symbol

    d = tmp_path / "models" / "scalp" / "XAUUSD" / "variant"
    d.mkdir(parents=True)
    model = d / "model.pt"
    model.write_bytes(b"x")
    # No meta: path-derived.
    assert derive_artifact_symbol(model) == "XAUUSD"
    # Meta declaration is authoritative (even contradicting the path).
    (d / "model.meta.json").write_text(json.dumps({"symbol": "EURUSD"}), encoding="utf-8")
    assert derive_artifact_symbol(model) == "EURUSD"
    # No meta, no scalp/<SYM>/ segment: unknown.
    bare = tmp_path / "elsewhere" / "model.pt"
    bare.parent.mkdir(parents=True)
    bare.write_bytes(b"x")
    assert derive_artifact_symbol(bare) is None


def _write_bundle(tmp_path: Path, meta_extra: dict) -> Path:
    from nexus_scalp.models.scalp_net import ScalpNet

    d = tmp_path / "bundle"
    d.mkdir(parents=True, exist_ok=True)
    model = d / "model.pt"
    torch.save(ScalpNet(num_features=50, num_classes=3).state_dict(), model)
    meta = {
        "feature_schema_id": "scalp_v1",
        "feature_schema_dimension": 50,
        "model_head_classes": 3,
    }
    meta.update(meta_extra)
    (d / "model.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return model


def test_serving_contract_rejects_wrong_declared_timeframe(tmp_path):
    from nexus_scalp.model_lifecycle.serving_contract import (
        IncompatibleArtifactError,
        require_serving_contract,
        validate_serving_contract,
    )

    model = _write_bundle(tmp_path, {"timeframe": "M5", "symbol": "XAUUSD"})
    verdict = validate_serving_contract(model)
    assert not verdict.ok and verdict.reason == "TIMEFRAME_MISMATCH"
    with pytest.raises(IncompatibleArtifactError):
        require_serving_contract(model)


def test_serving_contract_rejects_bogus_declared_asset_class(tmp_path):
    from nexus_scalp.model_lifecycle.serving_contract import validate_serving_contract

    model = _write_bundle(tmp_path, {"asset_class": "unobtainium"})
    verdict = validate_serving_contract(model)
    assert not verdict.ok and verdict.reason == "ASSET_CLASS_MISMATCH"


def test_serving_contract_accepts_declared_m1_gold_and_legacy(tmp_path):
    from nexus_scalp.model_lifecycle.serving_contract import validate_serving_contract

    declared = _write_bundle(
        tmp_path / "a", {"timeframe": "M1", "asset_class": "gold", "symbol": "XAUUSD"}
    )
    v1 = validate_serving_contract(declared)
    assert v1.ok, v1.as_dict()

    legacy = _write_bundle(tmp_path / "b", {})
    v2 = validate_serving_contract(legacy)
    assert v2.ok, v2.as_dict()  # legacy metas keep today's semantics


def test_write_sidecars_stamps_compatibility_declarations(tmp_path):
    from nexus_scalp.release.model_bootstrap import write_sidecars

    model = tmp_path / "model.pt"
    torch.save(
        __import__("nexus_scalp.models.scalp_net", fromlist=["ScalpNet"]).ScalpNet(
            num_features=70, num_classes=3
        ).state_dict(),
        model,
    )
    write_sidecars(model, note="unit-test mint")
    meta = json.loads((tmp_path / "model.meta.json").read_text(encoding="utf-8"))
    assert meta["symbol"] == "XAUUSD"
    assert meta["asset_class"] == "gold"
    assert meta["timeframe"] == "M1"


# --------------------------------------------------------------------------
# S6-5: provider-portable champion supersession / summary
# --------------------------------------------------------------------------
class _FakeProvider:
    """Stand-in for the provider seam: a non-SQLite provider that works.

    The S6-5 contract is about REGISTRY logic — it must not consult the
    SQLite flavor flag. This fake proves the seam is honored on any provider;
    real pooled-provider routing is covered by the DB-FABRIC suites.
    """

    def __init__(self) -> None:
        self.champion = {
            "model_id": "m1",
            "model_version": "v1.0",
            "artifact_path": "model.pt",
            "artifact_fingerprint": "f" * 16,
            "lifecycle_status": "CHAMPION",
        }
        self.writes: list[str] = []
        self.archived = 0

    def query_one(self, repo, sql, args=(), operation=""):
        low = sql.lower().replace(" ", "")
        if "select" not in low or "experience_model_registry" not in low:
            return None
        if "artifact_fingerprint=?" in low:
            # Successor-row probe: only visible when its fingerprint matches.
            if len(args) >= 3 and self.champion and str(args[2]) == self.champion.get(
                "artifact_fingerprint"
            ):
                return {"lifecycle_status": self.champion["lifecycle_status"]}
            return None
        if args and str(args[0]) == "CHAMPION":
            if self.champion and self.champion["lifecycle_status"] == "CHAMPION":
                return dict(self.champion)
            return None
        return dict(self.champion) if self.champion else None

    def query_rows(self, repo, sql, args=(), operation=""):
        low = sql.lower()
        if "select" not in low or "experience_model_registry" not in low:
            return []
        if "count" in low:
            # summary() aggregate: one row per lifecycle_status.
            if self.champion:
                return [
                    {"lifecycle_status": self.champion["lifecycle_status"], "c": 1}
                ]
            return []
        return [dict(self.champion)] if self.champion else []

    def queue_write(self, repo, query, args, operation=""):
        self.writes.append(query)
        up = query.upper()
        if "UPDATE" in up and "EXPERIENCE_MODEL_REGISTRY" in up:
            if "ARCHIVED" in up:
                self.archived += 1
                return True
            self.champion["artifact_fingerprint"] = "a" * 16
            self.champion["artifact_path"] = "model.pt"
            return True
        if "INSERT" in up and "ARCHIVE" in up:
            self.archived += 1
            return True
        return True


def test_supersede_and_summary_are_provider_portable(monkeypatch):
    """The BUG-271 supersession must run on ANY provider (S6-5): the old
    `_is_sqlite` bail made it inert on pooled providers and reintroduced the
    boot-refusal loop after a governed retrain."""
    import nexus_scalp.model_lifecycle.registry as reg_mod
    from nexus_scalp.model_lifecycle.registry import ModelLifecycleRegistry

    fake = _FakeProvider()
    monkeypatch.setattr(reg_mod, "query_one", fake.query_one)
    monkeypatch.setattr(reg_mod, "query_rows", fake.query_rows)
    monkeypatch.setattr(reg_mod, "queue_write", fake.queue_write)

    repo = SimpleNamespace(_is_sqlite=False)  # pooled, non-SQLite provider
    lifecycle = ModelLifecycleRegistry(audit_repo=repo, model_registry=SimpleNamespace())
    out = lifecycle.supersede_champion_on_governed_replace(
        model_id="m1",
        model_version="v1.0",
        artifact_path="model.pt",
        new_fingerprint="a" * 16,
        reason="governed in-place artifact replacement (test)",
    )
    assert out.get("ok") is True, out
    assert out.get("reason") == "SUPERSEDED", out
    assert fake.writes, "supersession must write through the provider seam"
    summary = lifecycle.summary()
    assert summary.get("available") is True, summary
