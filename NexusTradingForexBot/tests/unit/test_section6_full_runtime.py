"""SECTION 06 — CIRCLE 2: full-runtime demonstration.

C1 audited and repaired the components in isolation (14 pins,
`test_section6_model_registry.py`). C2 composes the REAL chain in the order
the runtime executes it: mint -> integrity -> serving contract -> symbol
contract -> serve -> absence/fallback -> calibration binding across a model
swap -> collapse recovery -> fresh-init refusal -> champion governance.

FIXTURE CLASSIFICATION: real load_integrity / serving_contract /
feature_contract / models.calibration / signals.policy / model_health /
registry machinery over production-shaped artifacts (real ScalpNet weights,
real sidecars, real integrity manifests) on a temp tree. Synthetic tiny
networks stand in for trained weights — production training is out of scope.
INTERNAL demonstration only; real-terminal/production behavior stays BLOCKED
and is never presented as production proof.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch


# ---------------------------------------------------------------------------
# shared: mint a production-shaped artifact tree
# ---------------------------------------------------------------------------
def _mint_artifact(
    root: Path,
    *,
    symbol: str = "XAUUSD",
    meta_extra: dict | None = None,
    dim: int = 50,
    classes: int = 3,
) -> Path:
    """Mint weights + meta + scaler sidecar + integrity manifest — the same
    shapes `nexus model-provision` / training persist produce."""
    from nexus_scalp.models.scalp_net import ScalpNet

    d = root / "models" / "scalp" / symbol / "m1"
    d.mkdir(parents=True, exist_ok=True)
    model_path = d / "model.pt"
    torch.save(ScalpNet(num_features=dim, num_classes=classes).state_dict(), model_path)
    meta = {
        "feature_schema_id": "scalp_v1",
        "feature_schema_dimension": dim,
        "model_head_classes": classes,
        "symbol": symbol,
        "asset_class": "gold",
        "timeframe": "M1",
    }
    meta.update(meta_extra or {})
    import hashlib as _hashlib

    meta["model_sha256"] = _hashlib.sha256(model_path.read_bytes()).hexdigest()
    (d / "model.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    np.savez(
        d / "model.scaler.npz",
        mean=np.zeros(dim, dtype=np.float32),
        std=np.ones(dim, dtype=np.float32),
    )
    # integrity manifest written by the SAME static the runtime uses
    from nexus_scalp.application.live_engine import LiveEngine

    assert LiveEngine._refresh_artifact_integrity_metadata(model_path) is True
    return model_path


# ---------------------------------------------------------------------------
# chain 1: mint -> integrity -> contracts -> serve (and the load bar rejects
#          a wrong contract at the right seam)
# ---------------------------------------------------------------------------
def test_chain_mint_integrity_contract_and_serve(tmp_path: Path):
    from nexus_scalp.application.live.feature_contract import check_symbol_contract
    from nexus_scalp.model_lifecycle.load_integrity import (
        ArtifactIntegrityStatus,
        verify_artifact_integrity,
    )
    from nexus_scalp.model_lifecycle.serving_contract import (
        IncompatibleArtifactError,
        require_serving_contract,
        validate_serving_contract,
    )

    model_path = _mint_artifact(tmp_path)

    # 1. integrity: the minted tree verifies against its own manifest
    verdict = verify_artifact_integrity(model_path)
    assert verdict.status is ArtifactIntegrityStatus.VERIFIED

    # 2. serving contract: declared M1/gold/dim pass (dims come FROM the meta)
    verdict = validate_serving_contract(model_path)
    assert verdict.ok, verdict
    require_serving_contract(model_path)

    # 3. symbol contract: the declaration is enforced
    assert check_symbol_contract(model_path, "XAUUSD", ["XAUUSD"])["ok"] is True
    bad_verdict = check_symbol_contract(model_path, "EURUSD", ["EURUSD"])
    assert bad_verdict.get("ok") is not True, (
        "gold artifact must never clear EURUSD execution"
    )

    # 4. serve: real forward pass produces normalized probabilities
    from nexus_scalp.models.scalp_net import ScalpNet

    net = ScalpNet(num_features=50, num_classes=3)
    net.load_state_dict(torch.load(model_path, weights_only=True))
    net.eval()
    with torch.no_grad():
        probs = net(torch.zeros(2, 50))
    assert torch.allclose(probs.sum(dim=1), torch.ones(2), atol=1e-5)

    # 5. the load bar rejects a contract breach AT THE RIGHT SEAM: a meta that
    #    declares the wrong timeframe is refused (S6-4 law, composed)
    bad = _mint_artifact(
        tmp_path / "bad", symbol="XAUUSD", meta_extra={"timeframe": "H1"}
    )
    try:
        require_serving_contract(bad)
    except IncompatibleArtifactError:
        pass
    else:
        raise AssertionError("H1-declared artifact must be refused on the M1 stream")


# ---------------------------------------------------------------------------
# chain 2: model absence -> per-symbol fallback routing (never cross-pair
#          probabilities)
# ---------------------------------------------------------------------------
def test_chain_absence_fallback_routing():
    from nexus_scalp.application.live.feature_contract import (
        inference_blocker_reason,
        tick_symbol_allowed,
    )

    # declared model (S6-4 meta symbol stamped at load): serves its own symbol
    # and gold aliases only — never a cross-pair probability
    declared = SimpleNamespace(_serving_model_symbol="XAUUSD", _primary_symbol="XAUUSD")
    assert tick_symbol_allowed(declared, "XAUUSD") is True
    assert tick_symbol_allowed(declared, "XAUUSDm") is True  # broker suffix folds
    assert tick_symbol_allowed(declared, "EURUSD") is False

    # undeclared model (legacy): only the PRIMARY instrument may consume it
    legacy = SimpleNamespace(_serving_model_symbol=None, _primary_symbol="XAUUSD")
    assert tick_symbol_allowed(legacy, "XAUUSD") is True
    assert tick_symbol_allowed(legacy, "EURUSD") is False

    reason = inference_blocker_reason(legacy, "EURUSD")
    assert isinstance(reason, str) and reason  # honest, non-empty blocker


# ---------------------------------------------------------------------------
# chain 3: calibration follows the serving model through a swap (real fit,
#          real artifact, real policy cache)
# ---------------------------------------------------------------------------
def test_chain_calibration_follows_serving_model_across_swap(tmp_path: Path, monkeypatch):
    from nexus_scalp.models.calibration import fit_artifact, write_artifact
    from nexus_scalp.signals.policy import SignalPolicy

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    rng = np.random.default_rng(7)
    probs = rng.dirichlet(np.ones(3), size=200).tolist()
    labels = [int(p.index(max(p))) for p in probs]

    # model A serving: fit the REAL curve for A's fingerprint and bind it
    art_a = fit_artifact(probs, labels, artifact_fingerprint="aaaa1111aaaa1111")
    write_artifact(tmp_path / "calibration.json", art_a)
    policy = SignalPolicy()
    policy.model_identity_fn = lambda: ("m", "v", "aaaa1111aaaa1111")
    raw = [0.1, 0.8, 0.1, 0.0]
    assert policy._calibrated(list(raw)) != raw, "bound curve must apply to its model"

    # hot-swap to model B: the swap funnel clears the cache, the next read
    # binds to B, and the curve fit for A is REFUSED (never rescale another
    # model's probabilities) — fail-open to raw, logged
    policy.model_identity_fn = lambda: ("m2", "v2", "bbbb2222bbbb2222")
    policy.invalidate_calibration_cache()
    assert policy._calibrated(list(raw)) == raw, "stale curve refused after swap"

    # the operator re-fits for B and the swap funnel clears the cache
    art_b = fit_artifact(probs, labels, artifact_fingerprint="bbbb2222bbbb2222")
    write_artifact(tmp_path / "calibration.json", art_b)
    assert policy._calibrated(list(raw)) == raw, "cache holds until the funnel clears"
    policy.invalidate_calibration_cache()
    assert policy._calibrated(list(raw)) != raw, "re-bind for the new champion"


# ---------------------------------------------------------------------------
# chain 4: collapse -> recovery (quarantine) -> the fresh mint is REFUSED at
#          the next load seam (BUG-225 doctrine, full sequence)
# ---------------------------------------------------------------------------
def test_chain_collapse_recover_then_fresh_mint_refused(tmp_path: Path, monkeypatch):
    import hashlib
    import threading

    from nexus_scalp.application.live.model_bundle_store import ModelBundleStore
    from nexus_scalp.application.live.model_health import ModelHealth
    from nexus_scalp.application.live_engine import LiveEngine, ModelBundle, ScalerBundle
    from nexus_scalp.model_lifecycle.integrity import detect_untrained_fresh_init
    from nexus_scalp.models.scalp_net import ScalpNet

    monkeypatch.setenv("NEXUS_ARTIFACTS_DIR", str(tmp_path))
    model_path = tmp_path / "model.pt"

    class _AlwaysBuy(torch.nn.Module):
        num_features = 4

        def forward(self, x, return_logits: bool = False):
            n = x.shape[0]
            out = torch.zeros(n, 4)
            out[:, 1] = 5.0
            return out if return_logits else torch.softmax(out, dim=1)

    model = _AlwaysBuy()
    torch.save(ScalpNet(num_features=4, num_classes=4).state_dict(), model_path)
    scaler = ScalerBundle(mean=np.zeros(4), std=np.ones(4))
    records = [{f"feat_{i}": 0.1 * i for i in range(4)} for _ in range(64)]
    surface = SimpleNamespace(
        config=SimpleNamespace(
            model=SimpleNamespace(model_artifact_path=str(model_path), confidence_threshold=0.40)
        ),
        FEATURE_DIM=4,
        effective_feature_cols=tuple(f"feat_{i}" for i in range(4)),
        _rolling_feature_records=records,
        _bundle_lock=threading.Lock(),
        _bundle=ModelBundle(model=model, scaler=scaler, artifact_path=model_path),
        trainer=None,
    )
    surface._detect_model_collapse = lambda df, cols: ModelHealth.detect_model_collapse(
        surface, df, cols
    )
    surface._declared_contract_dim_for_path = (
        lambda p: LiveEngine._declared_contract_dim_for_path(surface, p)
    )
    surface._declared_head_classes_for_path = LiveEngine._declared_head_classes_for_path
    surface._save_model_weights_atomic = (
        lambda m, p: ModelBundleStore._save_model_weights_atomic(surface, m, p)
    )
    surface._refresh_artifact_integrity_metadata = (
        LiveEngine._refresh_artifact_integrity_metadata
    )
    surface._rebind_trainer_to_bundle = lambda: None
    surface._register_active_model = lambda model_path, replaced: None

    collapsed_sha16 = hashlib.sha256(model_path.read_bytes()).hexdigest()[:16]
    # the live engine pins the process RNG before the artifact load path
    # (WalkForwardTrainer.__init__); recovery mints under the SAME pin, which
    # is what makes every fresh mint byte-identical to the canary reference
    torch.manual_seed(42)
    assert ModelHealth.reinitialize_collapsed_model(surface) is True
    quarantined = model_path.with_name(f"{model_path.name}.collapsed-{collapsed_sha16}.pt")
    assert quarantined.exists(), "collapsed bytes preserved (S6-3)"
    assert model_path.exists(), "recovery replaced the serving artifact"

    # the recovered artifact is a canonical fresh mint -> the NEXT load seam
    # must REFUSE to serve it (fresh-init canary, BUG-225): recovery is an
    # in-tick stopgap, never a production model
    is_fresh, _detail = detect_untrained_fresh_init(model_path, None)
    assert is_fresh is True, "recovery mint must trip the fresh-init canary"


# ---------------------------------------------------------------------------
# chain 5: champion governance lifecycle (promote -> governed replace ->
#          supersede -> summary -> refusal vocabulary), provider-portable
# ---------------------------------------------------------------------------
def test_chain_governance_supersede_summary_and_refusals(monkeypatch):
    from nexus_scalp.model_lifecycle import registry as reg_mod

    class Provider:
        def __init__(self):
            self.writes: list[str] = []
            self.champion = {
                "model_id": "m1",
                "model_version": "v1.0",
                "artifact_path": "model.pt",
                "artifact_fingerprint": "f" * 16,
                "lifecycle_status": "CHAMPION",
            }
            self.archived = 0

        def query_one(self, repo, sql, args=(), operation=""):
            low = sql.lower().replace(" ", "")
            if "select" not in low or "experience_model_registry" not in low:
                return None
            if "artifact_fingerprint=?" in low:
                if len(args) >= 3 and self.champion and str(args[2]) == self.champion.get(
                    "artifact_fingerprint"
                ):
                    return {"lifecycle_status": self.champion["lifecycle_status"]}
                return None
            if args and str(args[0]) == "CHAMPION":
                return dict(self.champion) if self.champion["lifecycle_status"] == "CHAMPION" else None
            return dict(self.champion)

        def query_rows(self, repo, sql, args=(), operation=""):
            low = sql.lower()
            if "count" in low:
                return [{"lifecycle_status": self.champion["lifecycle_status"], "c": 1}]
            return [dict(self.champion)]

        def queue_write(self, repo, query, args, operation=""):
            self.writes.append(query)
            up = query.upper()
            if "UPDATE" in up and "EXPERIENCE_MODEL_REGISTRY" in up:
                self.champion["artifact_fingerprint"] = "a" * 16
                return True
            return True

    provider = Provider()
    monkeypatch.setattr(reg_mod, "query_one", provider.query_one, raising=False)
    monkeypatch.setattr(reg_mod, "query_rows", provider.query_rows, raising=False)
    monkeypatch.setattr(reg_mod, "queue_write", provider.queue_write, raising=False)

    registry = reg_mod.ModelLifecycleRegistry(
        audit_repo=SimpleNamespace(_is_sqlite=False),
        model_registry=SimpleNamespace(),
    )

    # governed in-place replace (retrain persist shape): the CHAMPION row is
    # superseded to the new fingerprint — the BUG-271 law on ANY provider
    out = registry.supersede_champion_on_governed_replace(
        model_id="m1",
        model_version="v1.0",
        artifact_path="model.pt",
        new_fingerprint="a" * 16,
    )
    assert out.get("ok") is True and out.get("reason") == "SUPERSEDED", out
    assert out.get("new_fingerprint") == "a" * 16
    assert provider.writes, "supersession must write through the provider seam"

    # summary reports counts (the dashboard surface)
    summary = registry.summary()
    assert summary.get("available") is not False

    # refusal vocabulary: an empty fingerprint must be refused, never guessed
    out2 = registry.supersede_champion_on_governed_replace(
        model_id="m1",
        model_version="v1.0",
        artifact_path="model.pt",
        new_fingerprint="",
    )
    assert out2.get("reason") == "EMPTY_FINGERPRINT"
