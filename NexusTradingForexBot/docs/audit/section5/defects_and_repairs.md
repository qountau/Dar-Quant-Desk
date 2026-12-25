# Section 05 — Defects and Repairs Register

Scope: features, indicators and the strategy engine (`features/*`,
`indicators/*`, `candle_intelligence/*`, `mslie/*`, `signals/*`,
`model_generation/setup_detector.py`, `model_generation/strategy_factory.py`,
`marketplace/packs/*`, plus the feature/decision consumers in
`application/live/*` and `execution/*`).

Provenance note (audit trail): an earlier analysis pass in this section was
read against a stale mirror of the tree; every finding below was RE-VERIFIED
line-by-line against the working tree before being registered, and all repair
edits were applied to and re-read from the working tree. Line numbers cited
are post-repair.

---

## S5-1 — Policy SL/TP/offset/spread used gold-scale price law — HIGH — REPAIRED

- Mechanism: `signals/policy.py` `evaluate_probabilities()` quantized every
  candidate SL/TP with `round(price, 2)` and placed pending entries at
  `round(ask ± 0.15/0.12, 2)`, and recorded `current_spread =
  round(ask - bid, 2)`. The rule is correct only for a 2-digit gold contract.
  On a 5-digit FX pair (point 0.00001) 0.15 is 15,000 points (one whole
  quote unit), SL/TP quantization at 2 decimals destroyed the actual
  distances, and `round(spread, 2)` collapsed every real spread to 0.00,
  vacating the `spread_atr_ratio`, `spread_tp_ratio` and session-pct gates.
  On crypto (2-decimal BTCUSD) the 0.15 offsets were 15 "pennies".
- Evidence (re-verified): SL/TP builders `round(..., 2)` — 8 sites (candidate
  + adjust paths); pending offsets `round(current_tick.ask ± 0.15/0.12, 2)` —
  6 sites; `current_spread = round(..., 2)` — the spread consumers
  (`spread_atr_ratio`, `spread_tp_ratio`, session percent) divide by
  `safe_atr`/`tp_dist`, so a zeroed spread short-circuited them. Repair strings
  matched byte-exactly in the tree (replace counts 2/2/2/2 SL/TP, 2/1/2/1
  offsets).
- Repair (applied): `evaluate_probabilities(..., broker_spec: Any = None)`.
  When a `BrokerSpec` with `source != "UNSET"` is provided, price law derives
  from it: `_qprice(x) = round(x, spec.digits)`, pending pullback/stop offsets
  = `15*point` / `12*point` (identical to 0.15/0.12 at gold point=0.01).
  With no spec (dataset fixtures, legacy callers) the legacy constants apply
  byte-identically. `current_spread` is now the full-precision float (gates
  see the true spread); the `risk_checks` payload records round to 6 dp so
  existing record-pins (`spread_usd == 0.20`) hold while FX spreads (1e-5)
  survive. Display sites emit `:.6g` / raw float instead of 2-dp. Live caller
  `application/live/tick_pipeline.py` passes
  `broker_spec=getattr(ctx, "broker_spec", None)` (research/replay/smoke
  callers stay legacy).
- Status: REPAIRED (verified in-tree; test-verified in Circle 1).

## S5-2 — Feature unit floors were gold-scale — MEDIUM — REPAIRED

- Mechanism: `features/scalp_features.py` used `safe_atr = max(atr, 0.20)`,
  `bar_range = max(h-l, 0.01)` and ATR fallback `1.50`. On gold (point 0.01)
  these are 20/1/150 points — meaningful. On 5-digit FX (point 0.00001) they
  are 20,000/1,000/150,000 points: ATR floors become 40+ pips and every
  ATR-normalized feature (feat_8 displacement, wick ratios, lags, sweep
  depth) collapses toward zero. The mslie module carries the same class of
  constant (`MIN_ATR = 0.20` in breakout/liquidity_map/regime paths).
- Evidence (re-verified): floor sites matched byte-exactly (replace counts
  verified); FeatureVector `to_tensor_input` recomputed `safe_atr` for the
  normalization of feat_8/9/10/11/23/33/38/39.
- Repair (applied): `ScalpFeatureEngine.set_price_point()` plus a
  `price_point` FeatureVector field (0.0 = legacy constants). Floors scale
  with the broker point: ATR floor `20*point` (gold 0.20 byte-identical),
  range floor `1*point` (gold 0.01), ATR fallback `150*point` (gold 1.50).
  Wired from `ctx.broker_spec.point` in `live_engine._ctx_for` and at the
  pipeline spec-fill. `price_point` is carried onto the FeatureVector so
  `to_tensor_input` normalizes with the same floors. Gold outputs and the
  golden70d parity corpus are unchanged (legacy constants when unset).
- mslie MIN_ATR=0.20: same class. mslie outputs are perception metadata
  (regime context / volatility context labels) that are NOT inputs to the
  50D contract or the policy decision path (verified via consumer grep); the
  gold-scale floor is DECLARED here as a known limitation for non-gold
  instruments at the perception layer. Re-scaling it would shift the
  perception-labelled corpora (mslie phase artifacts) — out of scope for this
  section's repair budget, tracked as a follow-up (F).
- Status: REPAIRED (feature layer) / DECLARED limitation (mslie perception
  layer).

## S5-3 — EntryDecision risk_fraction 2x mandate — MEDIUM — REPAIRED

- Mechanism: `model_generation/strategy_factory.py` `EntryDecision.risk_fraction`
  defaulted to `0.005` (0.5%) while the resolved mandate is 0.25% per trade.
  Sample/metadata side only: live execution risk is enforced by RiskEngine /
  portfolio_guard (traced — no decision path consumed this number).
- Repair (applied): default `0.0025` with an inline mandate citation.
- Status: REPAIRED.

## S5-4 — Hunter stop distance unit mix-up — MEDIUM — REPAIRED

- Mechanism: `strategy_factory.py` built `stop_dist =
  setup.factors.get("stop_hunt_depth_atr") or atr*stop_mult`.
  `stop_hunt_depth_atr` is a RATIO (|stop-hunt displacement|/ATR) emitted by
  `SetupDetector`, so the branch produced a dimensionless number (typically
  < 2) used as a PRICE distance — sub-point stops on gold — while the fallback
  branch produced a price distance (`atr * mult`). The two branches had
  different units; the `tp_dist` derived from it inherits the error, and the
  RR gate compared values that were never both price distances.
- Repair (applied): `_sh_ratio * atr` (ratio → price distance) with the
  `atr * strat.atr_stop_mult` fallback preserved.
- Status: REPAIRED.

## S5-5 — feat_38/feat_39 are an exact negated pair under distinct names — LOW (labeling) — DECLARED + PINNED

- Mechanism (re-verified at `to_tensor_input`): `norm_dist_to_tenkan =
  (tenkan_sen - kijun_sen)/(2*ATR)` and `norm_dist_to_kijun =
  (kijun_sen - tenkan_sen)/(2*ATR)` — `feat_39 == -feat_38` EXACTLY for every
  input. The names promise distances-to-line (which would be `(mid - line)/ATR`)
  but the values are the tenkan/kijun SPREAD, duplicated and negated. The
  pair carries one degree of freedom under two names.
- Decision impact: none wrong (models trained on the same contract), but the
  naming misleads interpretation (feature-importance readers read "distance
  to kijun" where the value is its negated twin).
- Repair: the 50D contract is FROZEN — names/values unchanged (no silent
  semantics change that would silently invalidate trained models). The
  redundancy is now DECLARED in `FEATURE_NAMES` and PINNED in
  `test_section5_feature_formulas` (`feat_39 == -feat_38`), so the property
  can never drift silently.
- Status: DECLARED + PINNED.

## S5-6 — `cross_asset_z_score` is a univariate self z-score — LOW (misnomer) — DECLARED

- Mechanism (re-verified): computed as `(mid_price - mean(close, 20)) /
  (std(close, 20) + eps)` — a single-instrument rolling z-score. No
  cross-asset input exists in the feature layer.
- Decision impact: REAL (policy `stat_arb_gate` and rule-matrix gates consume
  it as if it measured cross-asset dislocation; they are calibrated on the
  same misleading quantity, so behavior is consistent but the gate's meaning
  is mislabeled).
- Repair: name kept (frozen schema); the true formula is DECLARED at the
  feature and pinned in `test_section5_feature_formulas`. A future schema
  revision (post-section) may rename to `rolling_self_z_score`.
- Status: DECLARED + PINNED.

## S5-7 — `feat_ob_valid_bos` documented binary, emits trinary — LOW — REPAIRED (docs)

- Mechanism (re-verified): the field description said "Binary flag (1/0)"
  while the compute path emits 0.5 for "valid OB with no displacement
  (fire_cooling)".
- Repair: description now declares 0 / 0.5 / 1 semantics exactly; pinned in
  the formula test file.
- Status: REPAIRED (documentation only; no behavior change).

## S5-8 — Auxiliary feature fields computed but unconsumed — LOW — DECLARED

- Mechanism (re-verified): `consolidation_ratio`, `htf_h1_atr_ratio`,
  `htf_h4_atr_ratio` are computed in `compute_from_bars`, attached to the
  FeatureVector, and NOT part of the 50D tensor (no FEATURE_NAMES slot).
  Consumer grep across `src/nexus_scalp/**` finds no reader outside
  `scalp_features.py` itself (no policy/rule/marketplace/execution consumer).
  They are cheap diagnostic metadata (snapshot-visible), not dead weight in
  the decision path.
- Repair: labeled as auxiliary metadata at the field definition (S5-8 note);
  retained deliberately (diagnostics). No behavior change.
- Status: DECLARED.

## S5-9 — RR_BELOW_FLOOR gate is structurally tautological — LOW — REPAIRED (static contract test)

- Mechanism (re-verified): `tp_dist = stop_dist * (tp_mult / stop_mult)`
  followed by `tp_dist / stop_dist < rr_floor` — the ratio IS
  `tp_mult/stop_mult` by construction, so the gate can only fail if a registry
  entry violates `tp_mult/stop_mult >= rr_floor`. As a per-row gate it is
  dead code (PASS/FAIL is invariant across rows).
- Repair: a static registry contract test
  (`test_section5_feature_formulas.test_registry_rr_floor_holds_statically`)
  pins `tp_mult/stop_mult >= rr_floor` for every `HUNTER_STRATEGIES` entry,
  making the invariant explicit and machine-checked. The row gate stays
  (cheap, and future multi-source tp_dist values would activate it).
- Status: REPAIRED (contract test added).

## S5-10 — Hunter strategies lacked explicit instrument/asset-class declarations — LOW — REPAIRED

- Mechanism: strategies declare `context_definition` etc.
  (`strategies/base.py` contract honored), but the `EntryDecision` contract
  consumers receive had no machine-readable instrument assumptions (units,
  session semantics, warmup, timeframe).
- Repair: `EntryDecision.to_contract()` now carries an
  `instrument_assumptions` block (price units are ATR-scaled absolute prices,
  floors are point-scaled (S5-2), spread semantics (S5-1), regime vocabulary,
  session semantics (S5-11), warmup requirement, timeframe definition).
- Status: REPAIRED.

## S5-11 — Dual session semantics (feature flags vs entry gates) — LOW — DECLARED

- Mechanism (re-verified): `features/session_time.py` computes feat_16..19 as
  dst-aware MARKET-local windows (Europe/London, America/New_York,
  Asia/Tokyo via IANA zoneinfo); `signals/deterministic_smc.py` separately
  gates entries on FIXED-UTC Killzone windows. Both are internally coherent;
  the hazard is only that a reader assumes one semantics from the other.
- Repair: the duality is DECLARED in `session_time.py` (module note) and in
  the `instrument_assumptions` contract block. No behavior change.
- Status: DECLARED.

## S5-12 — Sweep detector mixed-sign tie-break resolves to BUY — LOW — DECLARED + PINNED

- Mechanism (re-verified at `model_generation/setup_detector.py`):
  `_detect_liquidity_sweep` sets
  `direction = "BUY" if sweep >= 0 or bare_sweep >= 0 else "SELL"` and
  `_detect_ny_open_sweep` sets `direction = "BUY" if sweep >= 0 else "SELL"`.
  With mixed-sign inputs (one bullish, one bearish) the verdict is BUY; a SELL
  requires the sweep inputs to be strictly negative in the relevant sense.
- Assessment: a deterministic tie-break, not nondeterminism. The asymmetry is
  label-drifting (a mixed market structure surfaces as BUY setups more often
  than SELL), but the sign conventions of the inputs (`feat_ob_liquidity_swept`
  flag, `liquidity_sweep_signal` in {-1, 0, 1}) make "BUY on >= 0" a
  legitimate declared convention. Changing it now would silently relabel
  existing trained corpora.
- Repair: tie-break DECLARED inline at both sites and PINNED in
  `test_section5_feature_formulas`. No behavior change.
- Status: DECLARED + PINNED.

---

## Verified-good (no defect found)

- **50D contract**: `FEATURE_NAMES` 50 entries, `NUM_FEATURES ==
  active_dimension()` guard, `to_tensor_input()` 50 floats, sanitize→0, clamp
  [−3,3], quantization via `_qprice` respects contract digits (S5-1).
- **Causality of live computation**: `compute_from_bars` consumes completed
  bars + the current tick only; the sweep window is `highs[-11:-1]` (strictly
  past bars); HTF buckets are closed-bar `floor(t/TF)*TF` aggregates with the
  forming bucket excluded; candidate/confirm swing separation in mslie.
- **HTF byte-parity**: `test_bug106_phase2_optimization` pins dataset==live
  HTF aggregates exactly (`_FastHTFState` closed-bucket law).
- **Parity corpus**: `tests/helpers/golden70d.py` deterministic corpus +
  `test_70d_parity_task3` (dataset==live==replay byte-equality, schema hash,
  HTF/swing/all-dims) and `test_70d_contract_parity_task3`.
- **Deterministic SMC**: instrument-aware (ATR-scaled SL 1.2x, spread floor
  2.5x, cap 10% ATR, per-pair BrokerSpec from tick.symbol), causal,
  `MODEL_NOT_AVAILABLE` fallback (no fabricated probabilities), flows into
  RiskEngine/OrderManager as auxiliary proposal context only.
- **Governed universe**: `scanner_integration.govern_universe` supersedes the
  legacy whitelist catalogue-wide (broker-discovered instruments are NOT
  blocked; fail-closed default `["XAUUSD"]` only when the universe is
  unresolved). Pinned in `test_section4_context_isolation`.
- **NO_QUALITY / NO_SPREAD / NO_REGIME / NO_SESSION / NO_DIRECTION / NO_RR**
  rejection reasons: specific, observable (radar + risk_checks), fail-closed
  orientation verified (BUG-283 regime normalization closes over
  self-contained closure tables).
- **Strategy validation thresholds**: 0.55-min quality, multi-factor
  confirmations, session gates, direction alignment — all per-detector
  isolated in `SetupDetector` (pure functions over the feature row).
- **Instrument-aware execution stops**: `domain/valuation.align_price` /
  `min_stop_distance_distance_price` (per-ticket resolvers keyed by symbol
  spec, documented price-unit law) + `execution/lifecycle/protection.py`.
- **Checkers**: `forensics/checks_features.py` CHECK-FCS/LIQ/MDL/RTP
  invariants operate on the 50D frame and the liquidity/model rails.
