# Section 05 — Features, Indicators and Strategy Engine — H-Report

Scope (mandate §5): feature engineering, indicator formulas, SMC/FVG/liquidity
sweeps/order blocks/supply-demand/BOS-CHOCH/market structure/trend/momentum/
volatility/volume-tick activity/spread-liquidity/sessions, entries, exits,
stop/target calculations, the strategy factory/registry, and every feature's
downstream consumer. Verdict per claim below is evidenced by the files cited.

---

## Decision

**SECTION 05 DECISION: PARTIALLY VERIFIED — 3/3 circles complete.**

The feature/indicator/strategy layer computes causally, its formulas and
units are now contract-pinned across asset classes, and its outputs are
connected to live decision paths with specific observable NO_TRADE reasons.
Twelve defects were found (S5-1..S5-12); eight were REPAIRED with
gold/legacy byte-identity preserved, four are DECLARED + PINNED (frozen-50D
labeling defects where any behavior change would silently relabel trained
corpora), and one declared limitation (mslie perception-layer floors) is
tracked as follow-up. The residual gap to full VERIFIED: the cross-asset
evidence chain ran on deterministic synthetic fixtures and the parity corpus
(no real broker terminal is available under SHADOW constraints), and the
declared items are contracts-not-changes.

## Per-claim evidence labels

| # | Claim | Label | Evidence |
|---|-------|-------|----------|
| 1 | Feature calculations have reproducible formula/contract tests | **VERIFIED** | `tests/unit/test_section5_feature_formulas.py` (17 pins: SL/TP quantization per contract, spread non-vacuity, point-scaled floors, feat_38/39 negation, z-score formula, trinary OB-BOS, stop units, RR registry gate, sweep tie-breaks, cold-start/sanitize/fallback edges); `tests/unit/test_70d_feature_contract.py` + `test_feature_contract.py` + `test_feature_drift_monitor.py` |
| 2 | Features are connected to actual decision paths (not dead calcs) | **VERIFIED** | consumer trace in `docs/audit/section5/defects_and_repairs.md` (verified-good list): feat_14/15/26/27/44-49 reach `policy.py`/`rule_matrix.py`/`marketplace` detectors/`setup_detector`; `decision_executor.py:895` snapshot reads; `position_intelligence.py:237` exit-counterflow; circle2 trace prints feature→decision chains. Auxiliary-but-unconsumed fields declared (S5-8) |
| 3 | Strategy compatibility explicit + instrument assumptions declared | **VERIFIED** | `EntryDecision.to_contract()` `instrument_assumptions` block (S5-10, `model_generation/strategy_factory.py`); `strategies/base.py` context/entry/exit/risk contract; `HunterStrategy` setup_types/session_gate/regime_ok/atr mults/rr_floor registry columns |
| 4 | No legacy whitelist blocks broker-discovered instruments | **VERIFIED** | `scanner_integration.govern_universe` supersedes the whitelist catalogue-wide (D-34 write-back; fail-closed `["XAUUSD"]` only when unresolved); pinned `tests/unit/test_section4_context_isolation.py` + `test_multi_instrument_scanner.py` (S04 3/3) |
| 5 | Stops/targets/spread/units respect contract specs | **VERIFIED (post-repair)** | S5-1 (SL/TP `_qprice(spec digits)`, offsets `15/12*point`, full-precision spread → spread gates live on FX — `SPREAD_TP_RATIO_EXCEEDED (0.52>0.15)` observed on the 5-digit fixture), S5-2 (point-scaled floors: 20/1/150 points; gold 0.20/0.01/1.50 byte-identical), S5-4 (hunter stop = ratio×ATR price units); `domain/valuation.py` / `execution/lifecycle/protection.py` per-ticket resolvers (S04-verified); all pinned in `test_section5_feature_formulas` + circle2 trace |
| 6 | Historical computations causal (no look-ahead) | **VERIFIED** | `compute_from_bars` completed-bars+tick only; sweep window `highs[-11:-1]`; HTF closed-bucket `floor(t/TF)*TF` (`test_bug106` byte-parity, `test_bug234` window parity, `test_bug308` forming-bar boundary); mslie candidate/confirm swing separation; parity corpus `test_70d_parity_task3` dataset==live==replay |
| 7 | NO_TRADE reasons specific + observable | **VERIFIED** | `SYMBOL_NOT_ENABLED`, `SPREAD_ATR_RATIO_EXCEEDED (0.21>0.18)`, `SPREAD_TP_RATIO_EXCEEDED (0.52>0.15)`, `BUY_REJECTED_HTF_TREND_CONFL_FAIL`, `ASYMMETRIC_RR_BELOW_CONFIGURED_THRESHOLD`, `BUY_REJECTED_SR_RESISTANCE_MARGIN_FAIL`, `COOLDOWN_ACTIVE`, `FLIP_PROTECTION_BLOCKED`, `NO_QUALITY/NO_SPREAD/NO_REGIME/NO_SESSION/NO_DIRECTION/NO_RR` (BUG-283) — every reason observed live in probes/traces with numeric detail |
| 8 | Cross-asset classes analyze without blind pip/tick/volume/session assumptions | **PARTIALLY VERIFIED** | S5-1/S5-2/S5-4 repairs + circle2 gold/FX/crypto traces (deterministic SYNTHETIC fixtures — explicitly not real broker data); execution-layer stops already instrument-aware (S04); mslie perception floors DECLARED gold-scale (follow-up F). Real-terminal cross-asset evidence remains BLOCKED under SHADOW (no live terminal) |
| 9 | Effective runtime risk settings reported (report-only) | **VERIFIED** | `resolve_risk_mandate()` EFFECTIVE 0.25%/1%/5%/0.75%/2x/3-pos, tz Africa/Dar_es_Salaam ✓. Mismatches (reported, NOT changed): `configs/live.yaml:48 risk_per_trade_pct: 0.75` LOOSER than mandate 0.25 (enforcement holds 0.25 via `risk/portfolio_guard.py` + `live_portfolio_authority.py`); `:46 max_concurrent_positions: 2` stricter. `MANDATE_DIVERGENCES` 30/instr & 10,000/day vs 2/6 → stricter-wins 2/6. 07:00 EAT report cadence = R/E scope (frozen) |
| 10 | Feature-to-decision trace across asset classes (C2) | **PARTIALLY VERIFIED** | `docs/audit/section5/circle2_trace.py` + `.log` (gold/FX/crypto chains, legacy-twin byte-equality, cross-symbol isolation, spread-gate non-vacuity, floor divergence); train/serve parity = `test_70d_parity_task3` (dataset==live==replay, schema hash). Synthetic fixtures: real-broker evidence BLOCKED (SHADOW) |

## Defects found and repaired (12)

See `docs/audit/section5/defects_and_repairs.md` for mechanisms, evidence and
repair details.

| ID | Defect | Severity | Resolution |
|----|--------|----------|------------|
| S5-1 | Policy SL/TP `round(x,2)` + 0.15/0.12 offsets + `round(spread,2)` = gold-scale price law (FX spread gates vacuous) | HIGH | **REPAIRED** — `_qprice(spec digits)`, `15/12*point` offsets, full-precision spread; legacy path byte-identical; live caller passes `ctx.broker_spec` |
| S5-2 | Feature unit floors (ATR 0.20 / range 0.01 / fallback 1.50) gold-scale | MEDIUM | **REPAIRED** — point-scaled floors (20/1/150 × point) via `set_price_point()` + `price_point` on the vector; policy `max(atr, 0.50)` floor point-scaled (50×point); gold byte-identical; mslie MIN_ATR=0.20 declared limitation (follow-up F) |
| S5-3 | `EntryDecision.risk_fraction` 0.005 = 2× mandate | MEDIUM | **REPAIRED** — 0.0025 mandate-strict (metadata side; live RiskEngine governs execution) |
| S5-4 | Hunter `stop_hunt_depth_atr` ratio used as a PRICE distance | MEDIUM | **REPAIRED** — `ratio × atr` price conversion with ATR-multiple fallback |
| S5-5 | feat_38/feat_39 exact negated pair under distinct names | LOW | **DECLARED + PINNED** (frozen 50D; `feat_39 == -feat_38` pinned) |
| S5-6 | `cross_asset_z_score` is a univariate self z-score (misnomer, decision-relevant) | LOW | **DECLARED + PINNED** (formula pinned; rename in a future schema revision) |
| S5-7 | `feat_ob_valid_bos` documented binary, emits 0/0.5/1 | LOW | **REPAIRED** (documentation now trinary; domain pinned) |
| S5-8 | `consolidation_ratio`/`htf_h1/h4_atr_ratio` computed but unconsumed | LOW | **DECLARED** (auxiliary metadata retained deliberately) |
| S5-9 | `RR_BELOW_FLOOR` row gate structurally tautological | LOW | **REPAIRED** — static registry contract test `tp_mult/stop_mult >= rr_floor` for every entry |
| S5-10 | Hunter contract lacked machine-readable instrument assumptions | LOW | **REPAIRED** — `instrument_assumptions` block in `to_contract()` |
| S5-11 | Dual session semantics (dst-aware market-local flags vs fixed-UTC Killzone gates) | LOW | **DECLARED** (both layers documented; neither overrides the other) |
| S5-12 | Sweep detector mixed-sign tie-break resolves to BUY | LOW | **DECLARED + PINNED** (label-drift avoidance: behavior unchanged) |

## Per-circle logs

### Circle 1 — line-by-line calculations + strategy wiring (post-repair regression)

- S05 register written: `docs/audit/section5/defects_and_repairs.md` (S5-1..S5-12
  with mechanism/evidence/repair per entry; every finding re-verified against
  the working tree — an earlier analysis pass had been read against a stale
  mirror and its line/field identities were corrected before registration).
- Repairs applied and re-read in-tree: `signals/policy.py` (S5-1 + policy ATR
  floor), `features/scalp_features.py` (S5-2 + S5-5/6/7/8 docs),
  `model_generation/strategy_factory.py` (S5-3/S5-4/S5-10),
  `model_generation/setup_detector.py` (S5-12 declarations),
  `features/session_time.py` (S5-11 declaration),
  `application/live_engine.py` + `application/live/tick_pipeline.py`
  (S5-1/S5-2 live wiring).
- New pins: `tests/unit/test_section5_feature_formulas.py` — 17/17.
- Regression batches (all green): policy family 78/78 · 70D/contract/parity
  120/120 · hunter/strategy/agents 61/61 · mslie/liquidity 71/71 ·
  runtime/wiring 176/176 · data integrity + integration 105 passed/11 skipped ·
  context/runtime pre-check 123/123 · formula pins 14/14 (14 at C1 time).
  **Circle total: 748 passed, 11 skipped** (3 further edge pins added in C3).
- `ruff check src/ tests/` — clean.

### Circle 2 — representative multi-asset analysis + feature-to-decision trace

- `docs/audit/section5/circle2_trace.py` + `circle2_trace.log` (ALL INVARIANTS
  HELD): gold (2-digit), FX (5-digit), crypto (2-digit) chains printed from
  computed features through policy gates to quantized SL/TP and specific
  reasons; legacy twin (no spec) byte-identical to the gold spec path; gold/FX
  vectors independent (cross-symbol); wide FX spread blocked by
  `SPREAD_TP_RATIO_EXCEEDED (0.52 > 0.15)` (non-vacuous gates); S5-2 floor
  divergence demonstrated (feat_8: 2.0 point-scaled vs 0.002 legacy).
- Train-side parity (schema_v2 `compute_70d_frame` == live `compute_from_bars`
  == replay): pinned by `tests/unit/test_70d_parity_task3.py` +
  `test_70d_contract_parity_task3.py` (schema hash + HTF/swing/all-dim byte
  equality).
- Evidence scope: deterministic SYNTHETIC fixtures (no real terminal under
  SHADOW) → claim 8/10 labeled PARTIALLY VERIFIED accordingly.

### Circle 3 — edge cases, units, missing features, leakage, contamination

- Edge pins added and green: missing-ATR fallback point-scaled (legacy 1.50 /
  150×point), non-finite → 0 sanitize contract, cold-start determinism under
  55 bars (zeros + point-scaled fallback). Total pins 17/17.
- Battery: context isolation (contamination) + forming-bar boundary + HTF
  window parity + 70D parity (leakage) + feature drift monitor + market-data
  integrity + wrapper state-leak + multi-symbol runtime — **104/104 passed**.
- No defect found in circles 1–3 → counter stands at 3/3 (no reset).

---

## Deliverables

- `docs/audit/section5/README.md` — this H-report
- `docs/audit/section5/defects_and_repairs.md` — S5-1..S5-12 register
- `docs/audit/section5/configuration_map.md` — configuration/contract map
- `docs/audit/section5/circle2_trace.py` + `circle2_trace.log` — C2 trace
- `tests/unit/test_section5_feature_formulas.py` — 17 formula/contract pins

## Retained for future sections (unchanged scope)

- R/E: risk-table vs yaml stricter-wins reconciliation + 07:00 EAT report
  cadence (frozen until prompted).
- U/D: sample pipeline catalogue lifecycle (G/F Grok research frozen; §6).
- Follow-up F (declared, tracked): mslie perception-layer ATR floors
  (MIN_ATR=0.20) are gold-scale on non-gold instruments; re-scaling would
  shift perception-labelled corpora and belongs with the next mslie-touching
  section.
- Future schema revision candidate: rename `cross_asset_z_score` →
  `rolling_self_z_score` (S5-6) and document feat_38/39 redundancy in the
  model card (S5-5).
