# SECTION 06 — MODEL REGISTRY, INFERENCE AND MODEL LIFECYCLE
# Fresh standalone audit (owner-ordered 2026-12-25, Phase D)

Existing evidence at `docs/audit/section6/defects_and_repairs.md` (earlier
audit, 516 lines) is PRESERVED unchanged; this register records the fresh
standalone audit under the current stage order.

**VERDICT: PASS (in-scope) / BLOCKED-external (authentic MT5 + Grok).**
No LIVE, no orders, no push/deploy/commit, no mandate-value changes.

## C1 — Line-by-line inspection (production seams read)

| Area | Evidence |
|---|---|
| Artifact discovery/loading | `model_lifecycle/champion.py` — integrity-verified load; corruption → `SchemaCompatibilityError` (fail loud); cold-start supported AND recorded (`available False`, `verify(raise_on_mismatch=True)` raises); scaler sibling `model.scaler.npz`; BUG-118 fingerprint cache |
| Registry/provenance | `model_generation/model_registry.py` + registry identity checks in `serving_contract.py` (`REGISTRY_IDENTITY_MISMATCH` on schema/dimension/fingerprint drift); official-model tamper-proofing suite (integration) |
| Feature schema/dimensions | `features/schema.py` FEATURE_SCHEMAS (scalp_v1 50D / scalp_p65 65D / scalp_v2_70d 70D / scalp_microstructure_64); `SCALER_DIMENSION_MISMATCH` in serving contract; live tensor WIDTH GUARD — mismatched width → probs=None, never garbage probabilities; 70D bundle REFUSES the 50D fallback (`live/inference.py:306-324`) |
| Instrument/asset-class compatibility | `serving_contract.py` S6-4: declared timeframe must equal `RUNTIME_TIMEFRAME` ("M1") else `TIMEFRAME_MISMATCH`; declared asset_class ∈ `DECLARED_ASSET_CLASSES` (forex, metals, gold, silver, indices, energy, commodities, …) else `ASSET_CLASS_MISMATCH`; `load_integrity.py:132-152` symbol/timeframe/asset_class binding + S6-9 `declarations_sha256` tamper signal (edited declarations after producer binding) |
| Timeframe compatibility | declared-vs-runtime M1 check above; temporal contract `max_gap_us` vs `CANONICAL_MAX_GAP_US` |
| Inference execution | `application/live/inference.py` staged latency trace; per-symbol liquidity context isolation (SECTION 04 — one instrument's warm snapshot never another's); per-instrument warmup/liquidity READY gates in `tick_pipeline.py:810-816` |
| Prediction validation | policy (`signals/policy.py:262-300`) — probs None/non-tensor/empty → honest `NO_TRADE` reason `PROBS_UNAVAILABLE_DEGRADED`, no gate state touched, execution_id stamped for forensics — NO invented predictions, ever |
| Confidence/calibration | `test_model_calibration.py` + policy candidate confidence normalization (`cand_ai_prob / cand_trained_mass`, :643-663) |
| Missing-model handling | cold start supported+recorded; missing bundle → `RuntimeError("Model bundle not initialized")` caught per tick → `MODEL_DEGRADED` status; independent universe scanning/state paths need NO model (proven by test) |
| Champion/challenger lifecycle | `model_class_contract.py` — TRAINED_CLASS_COUNT=3, WAIT logit contractually masked; smoke artifacts NEVER promotion-eligible; auto-promotion forbidden; promotion pipeline e2e + champion-writer governance suites |
| Warmup/liquidity | per-instrument READY gates (SECTION 04) — already audited |
| Signal generation integration | probs→policy→proposal chain; degraded path traced end-to-end in tests |

## DEFECT FOUND AND REPAIRED (counter reset, then re-run ×3)

**S06-1 (HIGH) — XAUUSD-trained artifact could silently serve other
instruments.** The live path served ONE champion artifact to the whole
universe; symbol binding was enforced only WHEN DECLARED in metadata, and
the trainer's own path convention (`.../scalp/<SYMBOL>/...`) was never
checked — an XAUUSD-trained artifact produced probabilities for
EURUSD/BTCUSD ticks. Direct violation of the owner order ("Do not assume an
XAUUSD-specific model is suitable for other instruments"; "do not reuse
incompatible artifacts").
**Repair (mandate-ordered)**: NEW
`src/nexus_scalp/model_lifecycle/instrument_binding.py` — binding sources:
explicit declaration > path convention (`scalp/<SYMBOL>`) > UNBOUND_LEGACY
(recorded, never claimed verified); declared asset-class may cover sibling
instruments. Wired at the single live inference seam
(`live_engine._infer_probabilities`): on mismatch → `ARTIFACT_SYMBOL_MISMATCH`
logged ONCE per instrument (not per tick) + returns None → policy's honest
`PROBS_UNAVAILABLE_DEGRADED` NO_TRADE **for that instrument only** —
scanning, context state, position management and every other instrument
keep running (proven by test). Verified: XAUUSD→XAUUSDm `SYMBOL_MATCH`;
XAUUSD→EURUSD `(False, ARTIFACT_SYMBOL_MISMATCH)`; declared override;
unbound legacy labelled.

## NEW TESTS — `tests/unit/test_section06_model_lifecycle_universe.py` (9)

Universe FIXTURE spanning ALL mandated classes (EURUSD/GBPUSD/USDJPY forex,
XAUUSD gold, XAGUSD silver, US30/NAS100 indices, WTI energy, BTC/ETH crypto,
CORN commodities): XAUUSD artifact rejected for every non-gold instrument;
forex-declared asset-class serves FX siblings but not metals; declaration
precedence; UNBOUND_LEGACY labelled; probs=None → honest NO_TRADE (real
`evaluate_probabilities` seam, real FeatureVector); universe scan+feed of all
11 instruments with NO model at all (independent paths never blocked);
missing champion → cold-start supported + `verify()` raises loud; corrupted
artifact → unavailable, never served; wrong timeframe/asset_class declared →
serving-contract refusal.

## Legacy pins superseded (D-O4 owner order — recorded, not hidden)

`tests/unit/test_multi_symbol_runtime.py` `test_config_defaults_live_universe_and_risk_mandate`
asserted the OLD shipped defaults (`mode == "LIVE"  # owner: work live`,
`auto_arm is True  # owner: no arming ceremony`). Both superseded by the
2026-12-25 owner order ("shipped or generated runtime configuration must
never default to LIVE", unarmed default): pins updated to `PAPER` /
`False` with explicit comments. NOT a weakening — the old pins asserted the
unsafe defaults the owner ordered removed.

## CIRCLES (any change reset the counter; final run post-all-changes)

Section-06 gate: 29 files (new universe suite + all model/registry/certifi-
cation/promotion/champion/70D/calibration/governance suites + promotion
pipeline e2e + official-model distribution/tamper e2e + smoke chain).
**Three consecutive clean circles: 466/0/21 ×3, rc=0 each, real profile
untouched each, fresh basetemp, junitxml `/home/user/tmp/s06_f{1,2,3}.xml`.**
(Earlier trio 466/0/21 ×3 + one confirm circle also clean; counter was
RESET after the multi_symbol pin change per the owner's rule, then these
three consecutive clean circles re-run.) Skips = optional torch/GPU seams,
disclosed per S16.

## BLOCKED (external, preserved)

Authentic MT5 terminal/account verification and authentic Grok provider
verification — unchanged; nothing here claims otherwise.

## Limits

UNBOUND_LEGACY artifacts (no declaration, non-conventional path) keep prior
semantics — a binding cannot be invented; adoption of declared bindings is
an owner/production-data task. Real-broker per-instrument model performance
is NOT VERIFIED here (no broker, no live predictions — by order).
