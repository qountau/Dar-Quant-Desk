"""SECTION 06 — CIRCLE 3: adversarial (attack cases against the real chain).

Attack surface: malformed artifacts, integrity-digest tampering, weights-only
bypass attempts, dimension/class-head spoofing, scaler-width attacks,
approved-root traversal, hostile calibration data, forged calibration
fingerprints, and provider failure injection. Every case must fail CLOSED or
fail OPEN-by-declared-contract — never crash into serving garbage, never
fabricate a verdict.

Real machinery (load_integrity / serving_contract / champion_guard /
models.calibration / registry) over hostile inputs. INTERNAL demonstration;
production behavior stays BLOCKED.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from nexus_scalp.model_lifecycle.load_integrity import (
    ArtifactIntegrityError,
    ArtifactIntegrityStatus,
    verify_artifact_integrity,
)


# ---------------------------------------------------------------------------
# shared: a producer-honest mint, then we attack it
# ---------------------------------------------------------------------------
def _mint(root: Path, *, dim: int = 50, classes: int = 3, meta_extra: dict | None = None) -> Path:
    import hashlib

    from nexus_scalp.models.scalp_net import ScalpNet

    d = root / "models" / "scalp" / "XAUUSD" / "m1"
    d.mkdir(parents=True, exist_ok=True)
    model_path = d / "model.pt"
    torch.save(ScalpNet(num_features=dim, num_classes=classes).state_dict(), model_path)
    meta = {
        "feature_schema_id": "scalp_v1",
        "feature_schema_dimension": dim,
        "model_head_classes": classes,
        "symbol": "XAUUSD",
        "asset_class": "gold",
        "timeframe": "M1",
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
    }
    meta.update(meta_extra or {})
    # recompute digest AFTER overrides only for weight changes; meta edits
    # never touch weights so the declared digest stays the weights' digest
    (d / "model.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    np.savez(d / "model.scaler.npz", mean=np.zeros(dim, dtype=np.float32), std=np.ones(dim, dtype=np.float32))
    return model_path


# ---------------------------------------------------------------------------
# A1 — digest tampering: weights swapped after the manifest was signed
# ---------------------------------------------------------------------------
def test_tampered_weights_fail_integrity(tmp_path: Path):
    model_path = _mint(tmp_path)
    assert verify_artifact_integrity(model_path).status is ArtifactIntegrityStatus.VERIFIED

    # attacker replaces the weights AFTER the producer declared the digest
    state = torch.load(model_path, weights_only=True)
    state["input_projection.weight"] = torch.zeros_like(state["input_projection.weight"])
    torch.save(state, model_path)

    with pytest.raises(ArtifactIntegrityError) as excinfo:
        verify_artifact_integrity(model_path)
    assert excinfo.value.verdict.status is ArtifactIntegrityStatus.HASH_MISMATCH
    # and the legacy opt-in does NOT launder a MISMATCH into VERIFIED
    with pytest.raises(ArtifactIntegrityError) as excinfo2:
        verify_artifact_integrity(model_path, allow_legacy_unverified=True)
    assert excinfo2.value.verdict.status is ArtifactIntegrityStatus.HASH_MISMATCH


# ---------------------------------------------------------------------------
# A2 — blank/absent digest is never silently VERIFIED
# ---------------------------------------------------------------------------
def test_blank_digest_is_never_verified(tmp_path: Path):
    model_path = _mint(tmp_path, meta_extra={"model_sha256": "   "})
    with pytest.raises(ArtifactIntegrityError) as excinfo:
        verify_artifact_integrity(model_path)
    assert excinfo.value.verdict.status is not ArtifactIntegrityStatus.VERIFIED
    # a blank digest is never laundered into VERIFIED under any policy
    try:
        verdict = verify_artifact_integrity(model_path, allow_legacy_unverified=True)
        assert verdict.status is not ArtifactIntegrityStatus.VERIFIED
    except ArtifactIntegrityError:
        pass  # refused outright — also fine (fail closed)


# ---------------------------------------------------------------------------
# A3 — malformed weight files never reach the serving path
# ---------------------------------------------------------------------------
def test_malformed_weight_files_are_refused(tmp_path: Path):
    from nexus_scalp.model_lifecycle.integrity import detect_untrained_fresh_init

    d = tmp_path / "models" / "scalp" / "XAUUSD" / "m1"
    d.mkdir(parents=True)
    # empty file
    empty = d / "model.pt"
    empty.write_bytes(b"")
    with pytest.raises(ArtifactIntegrityError) as excinfo:
        verify_artifact_integrity(empty)
    assert excinfo.value.verdict.status is ArtifactIntegrityStatus.LOAD_REJECTED
    is_fresh, detail = detect_untrained_fresh_init(empty, None)
    assert is_fresh is False and detail == "ARTIFACT_ABSENT"

    # truncated torch archive
    truncated = d / "model2.pt"
    full = _mint(tmp_path / "good")
    truncated.write_bytes(full.read_bytes()[:64])
    try:
        verdict = verify_artifact_integrity(truncated)
        assert verdict.status is not ArtifactIntegrityStatus.VERIFIED
    except ArtifactIntegrityError:
        pass  # refused outright — fail closed, either way never VERIFIED


# ---------------------------------------------------------------------------
# A4 — weights-only doctrine: a hostile pickle never loads
# ---------------------------------------------------------------------------
def test_hostile_pickle_is_refused_by_weights_only_load(tmp_path: Path):
    model_path = _mint(tmp_path)

    class Evil:  # a non-state-dict python object
        def __reduce__(self):
            return (eval, ("1+1",))

    import pickle

    torch.save(Evil(), model_path)
    with pytest.raises((pickle.UnpicklingError, RuntimeError)):
        torch.load(model_path, map_location="cpu", weights_only=True)
    # and the structural canary refuses it too
    from nexus_scalp.model_lifecycle.integrity import detect_untrained_fresh_init

    is_fresh, detail = detect_untrained_fresh_init(model_path, None)
    assert is_fresh is False and detail


# ---------------------------------------------------------------------------
# A5/A6 — dimension and class-head spoofing are caught by the contract
# ---------------------------------------------------------------------------
def test_dimension_and_class_head_spoofing_rejected(tmp_path: Path):
    from nexus_scalp.model_lifecycle.serving_contract import (
        IncompatibleArtifactError,
        require_serving_contract,
    )

    # meta says 50 features; weights are 4-wide
    spoofed_dim = _mint(tmp_path / "d", dim=4, classes=3, meta_extra={
        "feature_schema_dimension": 50,
    })
    with pytest.raises(IncompatibleArtifactError):
        require_serving_contract(spoofed_dim)

    # meta says 3 classes; classifier head is 4-wide
    spoofed_head = _mint(tmp_path / "h", dim=50, classes=4, meta_extra={
        "model_head_classes": 3,
    })
    with pytest.raises(IncompatibleArtifactError):
        require_serving_contract(spoofed_head)


# ---------------------------------------------------------------------------
# A7 — scaler width attack: wrong-width sidecar marks the bundle CORRUPT
# ---------------------------------------------------------------------------
def test_scaler_width_attack_marks_bundle_corrupt(tmp_path: Path):
    from nexus_scalp.application.live.model_bundle_store import ModelBundleStore

    model_path = _mint(tmp_path)
    # attacker swaps the scaler to a 3-wide sidecar
    np.savez(
        model_path.with_suffix(".scaler.npz"),
        mean=np.zeros(3, dtype=np.float32),
        std=np.ones(3, dtype=np.float32),
    )
    surface = SimpleNamespace(_expected_num_features_for_artifact=lambda p: 50)
    bundle = ModelBundleStore._load_scaler_artifacts(surface, model_path)
    assert getattr(bundle, "corrupt", False) is True, (
        "wrong-width scaler must block inference, never serve unscaled features"
    )


# ---------------------------------------------------------------------------
# A8 — approved-root traversal never resolves
# ---------------------------------------------------------------------------
def test_approved_root_traversal_refused(tmp_path: Path, monkeypatch):
    from nexus_scalp.training import champion_guard
    from nexus_scalp.training.champion_guard import ChampionPathError, resolve_under

    # the guard's roots are repo-anchored; sandbox them (the TRAVERSAL LAW —
    # relative_to membership + champion protection + external refusal — is
    # the pin, not the root list itself)
    roots = [
        (tmp_path / "artifacts" / "models").resolve(),
        (tmp_path / "artifacts" / "model_generation").resolve(),
    ]
    monkeypatch.setattr(champion_guard, "_approved_roots_real", lambda: roots)

    inside = _mint(tmp_path / "artifacts")
    resolved = resolve_under(inside)
    assert resolved == inside.resolve()

    escape = tmp_path / "artifacts" / "models" / ".." / ".." / "etc" / "passwd"
    with pytest.raises(ChampionPathError):
        resolve_under(escape)

    with pytest.raises(ChampionPathError):
        resolve_under(Path("/etc/passwd"))


# ---------------------------------------------------------------------------
# A9 — hostile calibration data never crashes, never fabricates a curve
# ---------------------------------------------------------------------------
def test_hostile_calibration_data_fail_safe():
    from nexus_scalp.models.calibration import fit_artifact, fit_temperature

    rng = np.random.default_rng(3)
    cases = {
        "empty": ([], []),
        "single_class": (rng.dirichlet([9.0, 0.4, 0.4], 32).tolist(), [0] * 32),
        "non_finite_probs": ([[float("nan"), 0.5, 0.5]] * 8, [0, 1, 2, 0, 1, 2, 0, 1]),
        "labels_out_of_range": ([[0.3, 0.3, 0.4]] * 8, [9] * 8),
    }
    for name, (probs, labels) in cases.items():
        t = fit_temperature(probs, labels)
        assert np.isfinite(t) and t > 0.0, (name, t)
        art = fit_artifact(probs, labels, artifact_fingerprint="f" * 16)
        assert np.isfinite(art.temperature) and art.temperature > 0.0, name
        assert art.samples >= 0


# ---------------------------------------------------------------------------
# A10 — forged calibration fingerprint: the binding is a STALENESS guard, not
#       authentication — the honest boundary is pinned (and case/whitespace
#       spoofing cannot manufacture a mismatch-DoS)
# ---------------------------------------------------------------------------
def test_forged_fingerprint_boundary_is_declared(tmp_path: Path, monkeypatch):
    from nexus_scalp.models.calibration import fit_artifact, write_artifact
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    probs = [[0.2, 0.7, 0.1], [0.6, 0.3, 0.1], [0.1, 0.2, 0.7], [0.4, 0.4, 0.2]]
    labels = [1, 0, 2, 0]

    # case/whitespace spoof of a MATCHING fingerprint: normalization is honest
    # (binding compares identities, not strings — no mismatch-DoS)
    art = fit_artifact(probs, labels, artifact_fingerprint="  AAAA1111AAAA1111  ".lower())
    write_artifact(tmp_path / "calibration.json", art)
    policy = SignalPolicy()
    policy.model_identity_fn = lambda: ("m", "v", "aaaa1111aaaa1111")
    raw = [0.1, 0.8, 0.1, 0.0]
    assert policy._calibrated(list(raw)) != raw, "honest match must bind"

    # a FORGED fit claiming the serving fingerprint is indistinguishable from
    # a legitimate one at this layer — declared contract: the fingerprint is a
    # staleness guard against ACCIDENTAL reuse, NOT an authenticity signature.
    # (Authenticity = artifact trust chain: manifest digest + champion anchor.)
    forged = fit_artifact(probs, labels, artifact_fingerprint="aaaa1111aaaa1111")
    write_artifact(tmp_path / "calibration.json", forged)
    policy.invalidate_calibration_cache()
    assert policy._calibrated(list(raw)) != raw, (
        "documented boundary: binding guards staleness, not authenticity"
    )


# ---------------------------------------------------------------------------
# A11 — provider failure injection: writes that fail are OBSERVABLE refusals
# ---------------------------------------------------------------------------
def test_provider_failure_is_observable(monkeypatch):
    import nexus_scalp.model_lifecycle.registry as reg_mod
    from nexus_scalp.model_lifecycle.registry import ModelLifecycleRegistry

    champion = {
        "model_id": "m1", "model_version": "v1.0", "artifact_path": "model.pt",
        "artifact_fingerprint": "f" * 16, "lifecycle_status": "CHAMPION",
    }

    def query_one(repo, sql, args=(), operation=""):
        low = sql.lower().replace(" ", "")
        if "select" not in low or "experience_model_registry" not in low:
            return None
        if "artifact_fingerprint=?" in low:
            return None
        return dict(champion)

    def query_rows(repo, sql, args=(), operation=""):
        return [dict(champion)]

    def queue_write_fail(repo, query, args, operation=""):
        return False  # provider refuses the write

    monkeypatch.setattr(reg_mod, "query_one", query_one)
    monkeypatch.setattr(reg_mod, "query_rows", query_rows)
    monkeypatch.setattr(reg_mod, "queue_write", queue_write_fail)

    registry = ModelLifecycleRegistry(
        audit_repo=SimpleNamespace(_is_sqlite=False), model_registry=SimpleNamespace()
    )
    out = registry.supersede_champion_on_governed_replace(
        model_id="m1", model_version="v1.0", artifact_path="model.pt",
        new_fingerprint="a" * 16,
    )
    # a refused write must NOT report a successful supersession
    assert not (out.get("ok") is True and out.get("reason") == "SUPERSEDED"), out

    # a provider that THROWS must fail observably too — never a silent ok
    def queue_write_raise(repo, query, args, operation=""):
        raise RuntimeError("provider down")

    monkeypatch.setattr(reg_mod, "queue_write", queue_write_raise)
    with pytest.raises(RuntimeError, match="provider down"):
        registry.supersede_champion_on_governed_replace(
            model_id="m1", model_version="v1.0", artifact_path="model.pt",
            new_fingerprint="b" * 16,
        )  # observable failure: loud exception, never a silent ok
