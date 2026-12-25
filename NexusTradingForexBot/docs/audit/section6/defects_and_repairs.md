# Section 06 — Defects and Repairs Register

Scope (mandate §6 = Section 06): model registry/loading, artifact paths and
versions, feature dimensions, scalers/preprocessing, labels, training
metadata, data provenance, instrument/asset/timeframe compatibility,
inference, confidence calibration, model absence/fallback, champion/
challenger governance, artifact integrity.

All findings below were read and re-verified against the working tree.
Line numbers are post-repair.

---

## Verified-good (no defect found) — load/serve chain

- **`application/live/model_bundle_store.py`** — load seam enforces, in order:
  symbol contract (`check_symbol_contract`, fail-closed on mismatch),
  BUG-278 force-fresh production-tree guard, `verify_artifact_integrity`
  (manifest digest vs bytes; LEGACY_UNVERIFIED only with explicit opt-in),
  `detect_untrained_fresh_init` (byte-equal-to-canonical-mint canary),
  `check_model_behavioral_health`, artifact-driven width
  (`input_projection.weight.shape[1]`), meta/tensor coherence
  (`_artifact_meta_coherence`: head/dim/schema-id registration), champion
  registry trust anchor (sha256[:16] vs the governed CHAMPION row),
  `require_serving_contract` (dimension, class head, schema id + hash +
  feature order, temporal contract, scaler dim, registry identity),
  scaler dim validation + corrupt-sidecar marking (`corrupt=True` blocks
  inference), checkpoint dimension mismatch → quarantine `.pt.corrupt` +
  raise. BUG-141 persist guard refuses width-contract-divergent writes.
- **`model_lifecycle/serving_contract.py`** — one authoritative validator;
  `IncompatibleArtifactError` fail-closed; missing metadata is
  MALFORMED_METADATA, never silently accepted.
- **`application/live/inference.py`** — 50D/70D schema-gated assembly
  (`validate_70d_vector` + schema hash), width guard vs scaler, corrupt-scaler
  refusal, 70D liquidity STALE → block (never fabricated zeros), `masked_softmax`
  (legacy WAIT head masked), honest provenance (`_serving_model_identity`,
  artifact path, schema hash; MODEL_IDENTITY_UNAVAILABLE is honest absence).
- **`application/live/hot_swap.py`** — path allow-list, manifest hash,
  `production_eligible` gate, meta coherence, serving contract, safe
  `weights_only` load, isolated bundle load + warm-up forward, atomic swap,
  trainer rebind, active-model registration, config version stamping.
- **`training/safe_loader.py`** — weights_only, pure-state_dict, key/shape
  contract, approved-root traversal guard (`champion_guard.resolve_under`).
- **`model_lifecycle/load_integrity.py`** — VERIFIED / LEGACY_UNVERIFIED /
  MISSING_METADATA / HASH_MISMATCH / LOAD_REJECTED taxonomy, fail-closed for
  production serving.
- **`model_lifecycle/models.py` + `registry.py`** — immutable TrainingRun
  lineage (dataset/schema/hyperparams/seed/ranges/embargo/parent champion/
  artifacts/metrics/gates), ModelStatus vocabulary (CANDIDATE/CHALLENGER/
  CHAMPION/REJECTED/ARCHIVED/INVALID), append-only transitions,
  `verify_champion_row_pairing` at-rest drift probe.
- **Promotion governance** — `gates.py` gate battery (dataset integrity,
  schema compatibility, label integrity, training stability, validation
  performance, walk-forward, OOS, robustness, risk drawdown, champion
  comparison, artifact integrity, reproducibility, production eligibility,
  model collapse), `statistical_promotion_policy.py` (fail-closed paired
  bootstrap: min sample 100, 10k resamples, 95% CI, positive mean delta —
  missing evidence is a VETO), challenger rows carry no production authority
  (hot-swap rejects `production_eligible=False`; trust anchor rejects
  non-champion bytes when a governed row exists). Rollback via
  `ModelRegistry.set_active_champion` / `get_previous_active_model` +
  `record_action` audit (`web/model_studio_routes.py`, pinned by
  `test_model_registry_hot_load.py`).
- **Training provenance at emission** — `training/emission_gate.py` requires
  dataset_id, dataset_sha256, feature_schema_hash + class/dim coherence for
  non-smoke artifacts (smoke drills are `production_eligible=False` and
  rejected by every promotion gate).
- **Model absence / fallback** — per-tick `tick_symbol_allowed`
  (feature_contract.py): an artifact that declares no symbol serves only the
  primary; every other instrument is MODEL_NOT_AVAILABLE
  (`SymbolContext.model_status` vocabulary) and gets the deterministic SMC
  stage (`tick_pipeline` `_sym_ok` gate) — never a cross-pair probability.
  Missing model never suppresses scanning (S04/S05 evidence).
- **Confidence calibration (risk side)** — `model_lifecycle/
  confidence_calibration.py` + `calibration_identity.py`: the sizing calibrator
  is identity-bound (`artifact_matches_serving` — a stale model's curve is
  treated NOT_CALIBRATED, flat sizing).
- **Official bundle contract** — `model_provisioning/official_contract.py`
  revision 2: schema/dimension/class-count/symbol=XAUUSD/timeframe=M1
  exact-match, starter-model rejection, stable semver, HTTPS-only transport.
  An official bundle that declares anything else is CONTRACT_MISMATCH (safe
  direction: incompatible bundles are refused, never assumed suitable).

---

## S6-1 — Per-instrument `model_status` observability field is never written — LOW — REPAIRED

- Mechanism: `SymbolScanStatus.model_status` (`application/live/
  symbol_context.py:96`) defaults to `"MODEL_NOT_AVAILABLE"` and no code ever
  writes it — grep across `src/nexus_scalp/**` finds only the snapshot read
  (:132) and a hardcoded `"MODEL_NOT_AVAILABLE"` in `web/api_v1/
  multi_symbol.py:98`. The dashboard therefore reports the model as
  unavailable for EVERY instrument (including the primary while the champion
  is serving), and never reports availability — the field contradicts its own
  docstring ("Observable per-symbol scan state").
- Impact: observability only (decisions use `_sym_ok`/`inference_enabled`,
  never this field), but the mandate §4 per-instrument state reporting and
  the S06 "provenance ... auditable" acceptance read it.
- Repair: `tick_pipeline` stamps the truth per instrument —
  `MODEL_AVAILABLE` after a successful inference for that context,
  `MODEL_NOT_AVAILABLE` when no model serves this symbol (`_sym_ok` false) or
  inference is not enabled for it; `web/api_v1/multi_symbol.py` reports the
  ctx field instead of the literal. New pins in
  `tests/unit/test_section6_model_registry.py`.
- Status: REPAIRED.

## S6-2 — Policy temperature calibration is unbound to the serving model and never invalidated — MEDIUM — REPAIRED

- Mechanism: `signals/policy.py` `_calibrated()` rescales EVERY probability
  before all confidence gates using `artifacts/calibration.json`
  (`models/calibration.py`). Three defects compose:
  1. `CalibrationArtifact` cannot express which model it calibrates
     (`as_dict` has no artifact fingerprint);
  2. `signal_policy._calibration_cache` is written once per policy lifetime
     (policy.py:97/2834-2839) and never invalidated — a hot-swap or retrain
     keeps applying the OLD temperature to the NEW champion's probabilities
     for the rest of the process lifetime;
  3. no identity check at read time (the risk-side calibrator HAS one —
     `calibration_identity.artifact_matches_serving` — the policy side is
     the weaker sibling).
- Impact: temperature shifts the gate-crossing domain (0.40 threshold,
  flip-protection thresholds). A stale T after a model swap silently
  mis-scales decisions. Not fabrication (monotone, argmax-preserving) but
  decision-relevant; violates the section acceptance ("stale artifacts fail
  safely", "confidence calibration").
- Repair (behavior-preserving for the legacy single-model case):
  1. `CalibrationArtifact` gains `artifact_fingerprint` (written by
     `fit_artifact`/`write_artifact`; absent in legacy files);
  2. policy caches `(serving_fingerprint, temperature)` and re-reads when the
     serving fingerprint changes (self-invalidating cache — no lifecycle hook
     needed; `invalidate_calibration_cache()` added for explicit clears);
  3. when the artifact declares `artifact_fingerprint` and it differs from
     the serving artifact's fingerprint → treated as NO calibration
     (fail-open, logged) — a stale curve is never applied to a new champion.
     Legacy artifacts without a fingerprint keep today's behavior (applied,
     logged once as UNBOUND).
- Status: REPAIRED.

## S6-3 — Collapse recovery destroys the collapsed artifact's bytes — LOW — REPAIRED

- Mechanism: `application/live/model_health.py`
  `reinitialize_collapsed_model` saves fresh weights over the serving
  artifact (`_save_model_weights_atomic`) without preserving the previous
  bytes. The dimension-mismatch path quarantines (`.pt.corrupt`) and the
  BUG-278 doctrine treats fresh-over-production as an incident class, but
  this path silently destroys the collapsed model — the exact forensic
  evidence an operator needs after a MONO_CLASS_COLLAPSE.
- Repair: quarantine the collapsed checkpoint to
  `<name>.collapsed-<sha16>.pt` before the overwrite (preserve evidence,
  never block recovery), log the quarantine path, keep the documented
  next-boot refusal (fresh-init canary) unchanged.
- Status: REPAIRED.

## S6-4 — Serving metadata declares no instrument/asset-class/timeframe compatibility — MEDIUM — REPAIRED (declaration + validation, backward compatible)

- Mechanism: locally produced `model.meta.json` carries
  `feature_schema_id` / dimension / head classes / `model_sha256` (and the
  training-emission gate binds dataset_id/sha/schema-hash) but NO `symbol`,
  `asset_class` or `timeframe`. Instrument compatibility is derived only
  from the artifact PATH (`scalp/<SYM>/` segment in
  `feature_contract.derive_artifact_symbol`); paths without a segment are
  MODEL_SYMBOL_UNKNOWN and allowed. Timeframe is never declared or validated
  anywhere on the local path (only the official-bundle contract hard-expects
  `timeframe="M1"`).
- Impact: the section acceptance requires every model to "declare and
  validate its compatible instrument(s)/asset classes, timeframe ... before
  inference". A model trained for gold can serve an index if its path is
  non-conforming; a model trained on another timeframe could be served onto
  the M1 feature stream with nothing objecting.
- Repair (additive, legacy-unchanged):
  1. `write_sidecars` (starter/repair mint) stamps `symbol`, `asset_class`,
     `timeframe` (primary contract: XAUUSD/gold/M1);
  2. `feature_contract.derive_artifact_symbol` prefers a meta-declared
     `symbol` over the path segment (path fallback unchanged);
  3. `serving_contract.validate_serving_contract` validates, WHEN DECLARED,
     `timeframe == "M1"` (the runtime's M1 feature stream) and
     `asset_class` ∈ declared vocabulary, else TIMEFRAME_MISMATCH /
     ASSET_CLASS_MISMATCH; absent fields keep today's semantics.
- Status: REPAIRED.

## S6-5 — Champion supersession and registry summary are inert on pooled providers — MEDIUM — REPAIRED

- Mechanism: `model_lifecycle/registry.py`
  `supersede_champion_on_governed_replace` begins with
  `if not self.audit_repo._is_sqlite: return {"reason": "NOT_SQLITE"}` and
  `summary()` likewise returns `{"available": False}`. The PG-TRUST-ANCHOR-001
  fix already made `ensure_schema` provider-portable (its docstring names
  this exact silent-nothing class) and the read/write helpers used by
  supersede (`query_one`/`queue_write` from `adapters.database.provider_store`)
  are provider-portable — but the guard remained.
- Impact: on a pooled (PostgreSQL) audit provider the BUG-271 fix is inert:
  after a governed in-place replacement (retrain persist / collapse recovery
  / rollback activation) the CHAMPION row keeps the stale fingerprint, and
  the P0-2 trust anchor then refuses the next cold boot — the exact
  "trading dies after a legitimate retrain" incident class BUG-271 closed on
  SQLite. `summary()` also hides dashboard counts on pooled providers.
- Repair: route supersede/summary through the same provider seam (the
  single-statement UPDATE with EXISTS guard is standard SQL; the write
  already goes through `queue_write`); keep the refusal vocabulary
  (EMPTY_FINGERPRINT / NO_CHAMPION_ROW / …) unchanged; a provider that
  rejects the write still fails observably via QUEUE_FAILED.
- Status: REPAIRED.

---

## S6-6 — Collapse recovery died on NameError (extraction regression) — MEDIUM — REPAIRED

- **What**: `ModelHealth.reinitialize_collapsed_model` constructed `ModelBundle(...)` while
  `ModelBundle` was only TYPE_CHECKING-imported (engine import-cycle breaker). The unbound
  production call therefore crashed at the fresh-swap step with `NameError: 'ModelBundle' is not
  defined`, swallowed by the method's own `except -> return False` — **collapse recovery has
  never worked since the L12 extraction** (found by the S6-3 pin harness).
- **REPAIRED** (`application/live/model_health.py`): deferred runtime import
  `from ...live_engine import ModelBundle` at the swap step (safe at call time; module-level
  import would be circular). Pinned by `test_collapse_recovery_quarantines_collapsed_bytes`
  (also pins S6-3), which drives the REAL detector + REAL atomic save.

## Design stances recorded (no defect)

- **Fresh-init doctrine**: collapse recovery and cold-start mints are
  byte-identical canonical inits; `detect_untrained_fresh_init` refuses them
  at every load seam (BUG-225). Serving them in-memory during the recovery
  tick is a documented stopgap (near-uniform probabilities → all NO_TRADE).
- **Calibration fail-open** (`models/calibration.py`): missing/corrupt/
  out-of-range temperature = "no calibration" = raw probabilities pass
  through — never a fabricated curve (documented contract; S6-2 adds the
  identity binding layer).
- **Two registries**: `experience.provenance.ModelRegistry` (decision
  provenance — `register_model(artifact_path=...)`) and
  `model_generation.model_registry.ModelRegistry` (Model Studio checkpoint
  catalog — `register_model(ModelRecord)`). Distinct classes, distinct jobs;
  both pinned by tests.
- **`effective_feature_dim`/`effective_feature_schema_id`** derive from the
  LOADED bundle (scaler width > model width > class default; 70→scalp_v3,
  else scalp_v1) — one source of truth (BUG-125 doctrine).

- **S6-4 symbol resolution + empty universe (pin-tested)**: the meta ``symbol`` declaration is
  AUTHORITATIVE over the ``scalp/<SYM>/`` path segment (`derive_artifact_symbol` order: meta ->
  path -> None); an EMPTY execution universe contradicts nothing — load passes with
  MODEL_SYMBOL_UNKNOWN while the per-tick symbol gate enforces at serving time (a non-empty
  universe that contradicts the declaration REJECTS — the feature-contract pins hold).

---

**REPAIRS IMPLEMENTED AND PINNED (Circle 1 complete)**: S6-1..S6-6 all REPAIRED in code with
14 pins in `tests/unit/test_section6_model_registry.py` (model_status stamping, calibration
fingerprint binding + cache invalidation + stale-refusal + legacy-unbound behavior, collapse
quarantine + recovery, meta symbol precedence, declared timeframe/asset_class enforcement,
provider-portable supersession/summary). Four regression batches green after the final change
(A 93+3, B 65+3, C 225+1, D 223+21 = **606 passed / 28 skipped**); ruff clean.

**STATUS: CIRCLE 1 (source audit + repairs + pins) COMPLETE.**

---

## CIRCLE 2 — FULL-RUNTIME DEMONSTRATION (2026-12-23) — COMPLETE

Suite `tests/unit/test_section6_full_runtime.py` — **5 chain tests, 5 passed**.
C1 pinned components in isolation; C2 composes the REAL chain in the order
the runtime executes it, over production-shaped artifacts (real ScalpNet
weights + meta + scaler sidecar + integrity manifest written the way
producers write them). INTERNAL demonstration; production/terminal behavior
stays BLOCKED (never presented as production proof).

| Chain | What runs (real machinery) | Demonstrated law |
|-------|----------------------------|------------------|
| 1 | mint → `verify_artifact_integrity` → `validate/require_serving_contract` → `check_symbol_contract` → forward serve → H1-declared artifact refused | integrity VERIFIED against producer-declared `model_sha256`; declared M1/gold/dim validated from meta; gold artifact never clears EURUSD; probabilities normalized; wrong timeframe refused on the M1 stream (`IncompatibleArtifactError`) |
| 2 | `tick_symbol_allowed` + `inference_blocker_reason` on declared and legacy surfaces | declared model serves its own symbol + broker-suffix aliases only; undeclared model serves the PRIMARY only; cross-pair → MODEL_NOT_AVAILABLE routing with an honest blocker reason |
| 3 | real `fit_artifact`/`write_artifact` → `SignalPolicy._calibrated` across a model swap | bound curve applies to its own fingerprint; the SWAP FUNNEL (`invalidate_calibration_cache`) re-binds and the stale curve is refused (fail-open raw); re-fit for the new champion applies |
| 4 | real collapse detector → `reinitialize_collapsed_model` → `detect_untrained_fresh_init` | mono-class head trips; collapsed bytes quarantined (`collapsed-<sha16>.pt` COPY); recovery mint trips the fresh-init canary under the engine's `torch.manual_seed(42)` pin — recovery is an in-tick stopgap, never servable at the next load seam (BUG-225 doctrine end-to-end) |
| 5 | `ModelLifecycleRegistry.supersede_champion_on_governed_replace` + `summary()` + refusal vocabulary on a non-SQLite provider seam | governed in-place replace repoints the CHAMPION fingerprint (`ok/SUPERSEDED/new_fingerprint`), writes through the provider seam (combined CASE UPDATE — statuses travel as ARGS, not SQL text), `EMPTY_FINGERPRINT` refused, never guessed |

Contract truths surfaced by C2 (fixture/producer laws, now documented):
- integrity manifests are PRODUCER-declared: `_refresh_artifact_integrity_metadata`
  only RE-BINDS an existing `model_sha256`/`artifact_hash` key and reports
  `sidecars=False` without creating one — mints must declare the digest.
- the fresh-init canary compares against a seed-42 reference minted at the
  artifact's own head width; recovery mints are only byte-identical under the
  engine's process-RNG pin (`WalkForwardTrainer.__init__`).
- policy calibration cache invalidation is a FUNNEL HOOK
  (`invalidate_calibration_cache` at swap/persist), not an implicit
  identity-watch — the swap funnel must call it (hot-swap path does).

Regression after C2 (S06 consumer surface): **76 passed / 1 skipped**
(section6 pins + full-runtime + BUG-225 canary + BUG-271 fingerprint +
BUG-298 provisioning + feature contract + hot-swap governance + model
registry hot-load). Ruff clean.

### Per-circle logs (C2)

| Circle | Surface | Result |
|--------|---------|--------|
| 1 | full-runtime + section6 pins + BUG-225 + BUG-271 + feature contract | **45 passed / 1 skipped** in 20.0s |
| 2 | (same) | **45 passed / 1 skipped** in 18.6s |
| 3 | (same) | **45 passed / 1 skipped** in 19.1s |

**STATUS: CIRCLE 2 COMPLETE (3/3).**

---

## CIRCLE 3 — ADVERSARIAL (2026-12-23) — COMPLETE

Suite `tests/unit/test_section6_adversarial.py` — **10 attack-case tests,
10 passed**. Attack surface: malformed artifacts, integrity-digest tampering,
weights-only bypass attempts, dimension/class-head spoofing, scaler-width
attacks, approved-root traversal, hostile calibration data, forged
calibration fingerprints, provider failure injection. Real machinery over
hostile inputs. INTERNAL; production behavior stays BLOCKED.

### S6-7 — hostile calibration supervision crashed the fit — MEDIUM — REPAIRED (found by C3)

- **Mechanism**: `models/calibration.py` `fit_temperature` /
  `expected_calibration_error` / `fit_artifact` indexed the confusion bin by
  label without a range guard — an out-of-range label (garbage supervision,
  corrupt training export, hostile input) raised `IndexError` straight through
  the fit. On the live path `_calibrated` is fail-open by contract, but
  `fit_artifact` is the OPERATOR re-fit entry (Model Studio / retrain funnel)
  — a crash there aborts the refit and can take a training/persist pipeline
  down with it. Non-finite probabilities were already safe (probed).
- **REPAIRED**: `_valid_supervision()` excludes non-finite rows and
  out-of-range labels from every fit/ECE computation; if nothing valid
  remains (or shapes are broken) the fit is the IDENTITY contract
  (T=1.0 = "no calibration", `samples=0`, ECE 0.0) — never a crash, never a
  fabricated curve (matches the module's fail-open doctrine). Valid data is
  byte-identical (mask is a no-op).
- **Pinned by**: `test_hostile_calibration_data_fail_safe` (empty / single
  class / non-finite / out-of-range — all finite positive T or identity) +
  full calibration-consumer regression (82 passed).

### Attack results (all fail closed or fail open-by-declared-contract)

| Attack | Result |
|--------|--------|
| Weights swapped after producer-signed digest | `HASH_MISMATCH` raises; **even `allow_legacy_unverified` never launders a mismatch** |
| Blank/whitespace digest | never VERIFIED under any policy (refused or classified non-VERIFIED) |
| Empty / truncated weight files | `LOAD_REJECTED` / never VERIFIED; canary reads `ARTIFACT_ABSENT` |
| Hostile pickle as `.pt` | `weights_only=True` refuses (UnpicklingError); fresh-init canary refuses isolated — nothing serves it |
| Meta dim spoof (meta 50 vs 4-wide weights) | `IncompatibleArtifactError` at the serving contract |
| Class-head spoof (meta 3 vs 4-wide classifier) | `IncompatibleArtifactError` |
| Scaler width attack (3-wide sidecar vs 50-wide model) | bundle stamped `corrupt=True` — inference blocked, never unscaled features |
| Path traversal (`../..`, `/etc/passwd`) | `ChampionPathError` — outside the approved roots; roots are repo-anchored (sandboxed in test) |
| Hostile calibration supervision | S6-7: identity fit, no crash |
| Forged calibration fingerprint | DECLARED BOUNDARY: the fingerprint binding is a STALENESS guard, not authenticity — authenticity = manifest digest + champion trust anchor. Case/whitespace normalization prevents mismatch-DoS. Pinned as a declared contract, not a defect |
| Provider write refused / provider throws | supersession never reports silent `ok/SUPERSEDED`; refusal is observable (error result or loud exception) |

Contract truths surfaced by C3: blank digests classify as
`HASH_MISMATCH`/`LEGACY_UNVERIFIED` (never VERIFIED) — the VERIFIED verdict
requires a real digest match; the champion guard's approved roots are
repo-anchored (`artifacts/models`, `artifacts/model_generation`).

Regression after C3 (calibration consumers + full S06 surface):
**82 passed** (adversarial + full-runtime + section6 pins + calibration
collection + degradation gate + chop recalibration + policy family); lint
clean.

### FINAL GATE — 3/3 CLEAN CIRCLES AFTER THE LAST CHANGE (S6-7 repair + lint)

| Circle | Surface | Result |
|--------|---------|--------|
| 1 | adversarial + full-runtime + section6 pins + BUG-225 canary + calibration degradation gate | **41 passed / 1 skipped** in 6.1s |
| 2 | (same) | **41 passed / 1 skipped** in 6.2s |
| 3 | (same) | **41 passed / 1 skipped** in 6.6s |

(Post-lint re-run after the final B017 fix: 3/3 again — 41+1 × 3.)

---

## SECTION 06 STATUS: CIRCLES COMPLETE (C1 source audit + repairs + 14 pins ·
C2 full-runtime demonstration 5 chains · C3 adversarial 10 attacks + S6-7
repair) — 3/3 gate clean after the last change. Evidence grade:
**PARTIALLY VERIFIED** (internal contracts over production-shaped artifacts;
real-terminal/production behavior BLOCKED — never presented as production
proof). Defects S6-1..S6-7 REPAIRED; declared boundaries (fresh-init
doctrine, calibration fail-open, two registries, fingerprint-is-staleness-
guard) recorded. No commits (SHADOW/READ_ONLY).


---

## FRESH INDEPENDENT PASS (2026-12-24, owner-directed; prior evidence preserved above)

Owner directed a complete standalone re-audit of Section 06 with special
attention to: universe-wide model compatibility, gold/non-Forex,
feature-schema/preprocessing compatibility, XAUUSD-specific assumptions,
missing/incompatible model handling, inference->signal integration, registry
/artifact integrity, champion/challenger governance, regression protection.
The prior S6-1..S6-7 evidence and 3/3 gates above are PRESERVED; this pass
re-inspected every attention area with fresh source reads and EXECUTED
probes, and found two NEW defects.

### Fresh Circle 1 — source audit + executed probes
Files re-read (full or complete relevant scope):
`application/live/feature_contract.py` (all 348 lines),
`application/live/inference.py` (build_live_feature_vector :123-265),
`application/live/tick_pipeline.py` (:680-900 model gate + deterministic
branch), `features/scalp_features.py` (engine ctor + FeatureVector +
to_tensor_input :247-416, S5-2 point scaling), `model_lifecycle/
load_integrity.py` (all), `application/live/model_bundle_store.py`
(:118-150 symbol verdict + raise). Consumers traced: live_engine per-symbol
feature engines + set_price_point (:905-915, :3068-3085, :3115-3140,
:4095-4115), policy handoff `signal_policy.evaluate_probabilities`
(tick_pipeline :845-853 with broker_spec S5-1; finite guards verified in
policy source), deterministic SMC fallback (:858-885).

Attention-item verdicts (fresh evidence):
- **Universe-wide compatibility**: symbol gate = declared meta symbol >
  path segment > None; broker-suffix/alias tolerance — DEFECT S6-8 FOUND
  HERE (below); routing demonstrated over an 18-symbol multi-asset universe
  in C2.
- **Gold & non-Forex**: gold aliases (XAU/XAUUSD/GOLD->XAUUSD) fold
  correctly and never match XAGUSD/XAUEUR (executed matrix); feature floors
  are per-instrument point-scaled (S5-2, real-engine demo: XAUUSD 0.20 /
  XAGUSD 0.02 / US30 20.0 / EURUSD 0.0002 ATR floors); normalization is
  ATR-relative (scale-free); official bundle contract pins symbol=XAUUSD,
  timeframe=M1.
- **Feature-schema/preprocessing**: 50D/70D schema-hash validation,
  corrupt-scaler refusal, per-symbol liquidity block (fv.symbol's own
  governor, never another instrument's) — verified in source + suites.
- **XAUUSD-specific assumptions**: gold-scale unit floors repaired (S5-2,
  preserved, byte-identical for gold); training tooling defaults to XAUUSD
  (model_generation/schema_v2.py:120) — declared XAUUSD champion tooling,
  acceptable and documented.
- **Missing/incompatible model handling**: MODEL_AVAILABLE /
  MODEL_NOT_AVAILABLE / MODEL_DEGRADED vocabulary stamped per instrument
  (tick_pipeline :685-716); a missing model never blocks other paths —
  deterministic SMC branch runs with real evidence when `_sym_ok` is False
  (:858-885); inference_blocker_reason gives honest reasons.
- **Inference->signal integration**: probs flow ONLY through
  evaluate_probabilities with broker_spec; MODEL_AVAILABLE stamped only
  after successful inference; failure -> MODEL_DEGRADED + fail-loud on the
  decision path; deterministic fallback proposals still traverse
  RiskEngine/OM.
- **Registry/artifact integrity + governance**: prior suites re-run green
  (203 passed / 2 pre-existing env skips across 19 files) — serving
  contract, hot-swap allow-list + production_eligible gate, champion trust
  anchor, statistical promotion policy, provisioning, calibration identity.
- **Regression protection**: all prior pins green at every circle.

### S6-8 (HIGH, found by executed matrix) — digit-stripping collapsed instrument identity — REPAIRED
- **Evidence (executed)**: `symbols_match("US30", "US500") -> True`,
  `("US30","US100")`, `("GER40","GER30")` all True. Root cause:
  `_norm_symbol` stripped `[^A-Z]` — DIGITS INCLUDED — so every
  digit-bearing instrument collapsed to a shared letter root ("US30" and
  "US500" both -> "US"). A model declared/trained for US30 would have been
  allowed to SERVE US500/US100 — cross-instrument serving via symbol
  collapse, exactly the prohibited "reuse incompatible models" case, on
  the index/commodity symbols a full broker catalogue contains. Also
  `derive_artifact_symbol` collapsed declared/path digit symbols to letters.
- **Repair**: `_norm_symbol` keeps alphanumerics (separators only are
  stripped); suffix tolerance now requires the <=3-char difference to be
  ALPHABETIC (Exness-style m/c/pro) — a digit difference is never a suffix
  (XAUUSD2 refused; MODEL_NOT_AVAILABLE + deterministic path is the safe
  direction). Existing FX/gold behavior byte-identical (all prior pins
  green, none relied on digit stripping).
- **Pins**: `tests/unit/test_section6_universe_compat.py`
  TestS68DigitSymbolIdentity (14-case parametrized matrix + derivation).

### S6-9 (HIGH, found by adversarial source analysis) — symbol declarations mutable outside every integrity check — REPAIRED
- **Evidence**: `model.meta.json` carries BOTH `model_sha256` (verified
  against weight bytes by load_integrity) AND the AUTHORITATIVE `symbol`
  declaration (S6-4) — but nothing verified the declaration fields.
  Attack (C3-proven): take a verified champion at scalp/XAUUSD/..., edit
  ONLY meta "symbol": "XAUUSD" -> "EURUSD". Weight digest still matches ->
  VERIFIED; champion trust anchor (bytes) still passes; derive now returns
  EURUSD (meta authoritative, pinned S6-4) -> the XAUUSD-trained model
  would SERVE EURUSD. The `derive_artifact_symbol` docstring even claimed
  "a meta declaration contradicted by a conforming path is a mismatch the
  load seam must see" — but no code detected that contradiction.
- **Repair (fail-closed, backward compatible)**:
  1. new `declaration_path_conflict()` in feature_contract.py — meta symbol
     contradicting a conforming `scalp/<SYM>/` path segment is a tamper
     signal; `check_symbol_contract` now returns ok=False
     MODEL_SYMBOL_DECLARATION_CONFLICT with a remedy, and the load seam
     (`model_bundle_store.py:127`) raises ModelSymbolMismatchError —
     serving refused. The S6-4 meta-PRECEDENCE pin is preserved unchanged
     (derive still returns the meta value; refusal is a load-seam verdict);
     gold alias spellings (GOLD vs XAUUSD) are NOT conflicts.
  2. new `verify_declarations_binding()` in load_integrity.py — optional
     producer binding `declarations_sha256` over canonical
     {symbol,timeframe,asset_class}: verified when present (tamper ->
     mismatch), honestly labelled UNBOUND_DECLARATION when absent (legacy).
- **Pins**: TestS69DeclarationConflict (tamper refused, agreement passes,
  alias not a conflict, precedence preserved, binding tamper detected,
  legacy labelled).

### Fresh Circle 2 — universe-wide runtime demonstration (executed, labelled fixtures)
1. Real ScalpFeatureEngine per-instrument floors across XAUUSD/XAGUSD/
   US30/EURUSD/BTCUSD (point-scaled, shown above).
2. Real serving gate routing an 18-symbol broker universe against a gold
   champion: XAUUSD/XAUUSDm/GOLD -> MODEL path; all 15 other symbols (FX
   majors/exotic, silver, 5 indices, 2 energies, 2 cryptos) ->
   MODEL_NOT_AVAILABLE with honest reasons -> deterministic path — a
   missing model never blocked any other instrument.
3. Real load refusal: tampered US30-bundle claiming US500 ->
   MODEL_SYMBOL_DECLARATION_CONFLICT; honest bundle -> MODEL_SYMBOL_MATCH.

### Fresh Circle 3 — adversarial + regression
Prior 10-attack suite re-run green; new attacks pinned (digit-collapse,
meta-symbol tamper); hostile calibration supervision executed -> identity
fit T=1.0, no crash; policy finite-guards verified in source; canary/
provisioning/registry suites green.

### FRESH-PASS FINAL GATE — 3/3 CONSECUTIVE CLEAN CIRCLES after S6-8/S6-9
| Circle | Gate (19 files: universe-compat 24 new pins + all prior S06 suites) | fast_suite |
|---|---|---|
| 1 | 259 passed, 2 skipped (pre-existing env skips), 0 failed | 311 passed, 2 skipped, 0 failed |
| 2 | 259 passed, 2 skipped, 0 failed | 311 passed, 2 skipped, 0 failed |
| 3 | 259 passed, 2 skipped, 0 failed | 311 passed, 2 skipped, 0 failed |

**SECTION 06 STATUS (fresh pass): 3/3 CLEAN CIRCLES. GRADE: PARTIALLY
VERIFIED** (unchanged honesty boundary): all internal contracts verified
over real machinery and production-shaped artifacts; serving behavior with
the REAL champion artifact on a REAL MT5 terminal remains BLOCKED in this
environment (champion .pt artifact absent — the 2 skips; MT5 not
connected) — never presented as production proof. Defects S6-1..S6-9 all
REPAIRED. No orders, no arming, no commits (HEAD c214c77).
