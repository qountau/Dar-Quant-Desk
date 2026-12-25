# Section 07 — Signal Generation, Policy and Decision Pipeline — Defect Register (Circle 1)

Method: complete source trace of the signal chain `strategy/model output → SignalPolicy gate
ladder → post-policy intelligence gates → DecisionExecutor → RiskEngine.evaluate_proposal →
OrderManager dispatch`, with every gate's reason vocabulary and every caller/callee recorded.
Files read in full or in traced regions: `domain/models.py` (TradeProposal/TradeOrder),
`signals/policy.py` (structure + gate ladder :241–1730, gates :1731–2658, calibration :2809+),
`signals/decision_dedup.py`, `signals/deterministic_smc.py` (candidate + engine),
`signals/rule_matrix.py` (4 stages), `signals/stability_controller.py` (header/design),
`strategies/base.py`, `model_generation/strategy_factory.py` (evaluate + assumptions),
`application/live/tick_pipeline.py` (both stages, full), `application/live/decision_executor.py`
(:205–800), `application/live_engine.py` (tick orchestration :4060–4115, universe boot :2838–2900,
multi-scanner cycle :2499–2580, `_ctx_for` :2961–2991), `application/live/scanner_integration.py`
(build_scanner/govern_universe :30–140), `application/live/multi_symbol.py` (:24–180),
`application/live/feature_contract.py` (symbol gates), `risk/risk_engine.py` (evaluate_proposal).

---

## The traced chain (verified-good backbone)

1. **Ingest**: `runtime_loop → LiveEngine._process_tick_pipeline` (:4074) →
   `TickPipeline.run_pre_policy_stages` (`tick_pipeline.py:467+`). Per-instrument isolation via
   `_ctx_for` (lazy, alias-folded, one bad symbol never blocks others — `live_engine.py:2961`).
2. **Universe authority (mandate D)**: `build_scanner` + `govern_universe`
   (`scanner_integration.py:30–140`) discover the FULL broker catalogue (cap
   `multi_symbol.max_instruments`, default 512), apply the operator scope LOUDLY
   (`OPERATOR_RESTRICTED`), and write the resolved universe (canonicals + broker spellings, D-34
   contract) into `execution.enabled_symbols` **and `policy.enabled_symbols`** — "this is where
   the historical XAUUSD-only reversion is prevented". Periodic catalogue refresh re-governs with
   the BOOT-TIME scope (`live_engine.py:2530–2580`, E1). `owner_universe` semantics: empty scope =
   no restriction = broker catalogue (hardcoded nine-pair fallback REMOVED).
3. **Model-symbol gate** (fold-aware): `tick_symbol_allowed` (`feature_contract.py:173`) — only the
   serving model's own symbol consumes its probabilities; others are MODEL_NOT_AVAILABLE and keep
   scanning (`tick_pipeline.py:685`).
4. **Signal policy gate ladder** (`policy.py evaluate_probabilities`, order verified):
   INFERENCE_DEGRADED (probs None) → **guardian gate** (BLOCKED_BY_GUARDIAN_UNSAFE_REGIME) →
   **symbol whitelist gate** (SYMBOL_NOT_ENABLED / SYMBOL_WHITELIST_GATE) → **tick dedup**
   (TICK_DUPLICATE_SUPPRESSED / DEDUP_GATE; TASK-DEDUP-REPLAY-001: duplicates converge to
   NO_TRADE, never re-surface) → **AI reversal gate** → **frequency throttle**
   (ORDER_FREQUENCY_THROTTLED) → **exposure limits** (MAX_EXPOSURE_REACHED / EXPOSURE_GATE) →
   geometry ladder (`_qprice` :326, offsets :330, `_min_atr` :390, ATR floor 1.08930 — S05 pins
   byte-identical) → **tick-sweep / predictive-limit execution paths** → rule-matrix pre-trade
   filters/entry (`rule_matrix.py:491/553`) → proposal gates (REENTRY_GATE
   SAME_LEVEL_REENTRY, CONFIDENCE_GATE, ZONE_QUALITY_GATE, anti-flip FLIP_PROTECTION,
   50% equilibrium OB_EQUILIBRIUM_FILTER) → **HTF trend confluence** (HTF_TREND_CONFL_FAIL,
   before spread) → **spread ladder** (SPREAD_TP_RATIO → SPREAD_SESSION_PCT_GATE →
   SPREAD_ATR_RATIO) → RR gate (ASYMMETRIC_RR_LIMIT) → FINAL_DECISION (GO) /
   `build_nt` NO_TRADE with exact `decision_stage`/`blocked_by`/`reason_code`/`rejection_reason`.
   ~90 machine-readable reason codes enumerated.
5. **Replay dedup**: `ReplayDecisionDedup.check` (`policy.py:1692`, fingerprints quantized to
   tick size; reset on model change `runtime_loop.py:615`).
6. **Post-policy stages** (`tick_pipeline.py:59–466`): PHASE-08 experience gate (down-rank only) →
   PHASE-09 intelligence gate (WARN tier, downgrade only) → PHASE-12 news gate (bounded ±confidence,
   failure = no-op) → `audit.log_signal` → BUG-169 terminal NOT_DISPATCHED outcome → G29
   **freshness gate** (BLOCKED_BY_STALE) + instrumentation. NO_TRADE recorded terminally; nothing
   downstream resurrects it.
7. **Executor** (`decision_executor.py:278+`): DEDUP_GATE re-surface suppression (TICK_DUPLICATE_
   SUPPRESSED) → BUG-212 SHADOW boundary (SHADOW_OBSERVATION_ONLY) → AI reversal close-then-flip
   (flip risk-evaluated, never stacked) → **primary entries all go through
   `risk_engine.evaluate_proposal`** (`:764`, AGENT-6 fix: None = rejected, never dispatched;
   sizing via calculate_dynamic_volume + exposure/margin/impact) → dispatch. Hedge path gated the
   same way (`live_engine.py:4423`).
8. **Strategy purity**: `strategies/base.py` — pure generators, no adapter/risk/order authority;
   `DeterministicSMCEngine` (non-model instruments; genuine candidates with evidence or honest
   rejection; per-instrument isolation `except → warn`); `StrategyFactory` is the research/sample
   hunter layer (autonomous worker), NOT an order path.

Verified-good decisions: G29 stale freeze, BUG-169 terminal outcomes, BUG-212 shadow boundary,
AGENT-6 risk handoff for every entry, TASK-DEDUP-REPLAY-001 duplicate semantics, per-symbol context
isolation, fold-aware model-symbol gate, det-SMC as the missing-model strategy path (never fabricates
probabilities), `DecisionStabilityController` is a DECLARED research candidate (never active — its
production absence is by design, not a gap).

---

## Defects

### S7-1 — Policy symbol whitelist matches exactly while the rest of the stack folds — MEDIUM — REPAIRED

- **What**: `_evaluate_enabled_symbols_gate` (`policy.py:2332`) admits a tick only on
  `tick_symbol in self.enabled_symbols` — raw membership. The universe sync
  (`govern_universe`) writes canonicals **and** broker spellings, which papers over the mismatch in
  the happy path, but: (a) a tick whose broker spelling was not in the scanner registry at
  govern time (alias variants, late listing) is rejected although its canonical is enabled — while
  `tick_symbol_allowed` (the model-symbol gate right beside it) FOLDS and admits it; such an
  instrument passes ML inference and is then SYMBOL_NOT_ENABLED at policy with NO det-SMC fallback
  (the fallback fires only when the model gate refused) — the instrument silently loses its
  compatible model signal; (b) every runtime sync assigns raw strings
  (`govern_universe`, `live_engine:2876`, `:3821`) while only `__init__` uppercases — lowercase
  broker spellings break `tick_symbol.upper() in [...]` membership; (c) the docstring still cites
  the **superseded** 2026-09-09 "XAUUSD-only until multi-symbol is approved" ruling, which
  `test_symbol_whitelist_w3.py:30` explicitly records as REVERSED ("must never silently re-impose
  XAUUSD-only").
- **Root cause**: the gate predates the fold-aware symbol contract (S04/D-34); exact membership was
  never migrated to `symbols_match`.
- **REPAIRED**: gate matching is fold-aware (`symbols_match`, case + suffix + alias tolerant) over
  the enabled list; stale docstring replaced with the mandate-D semantics. Bare-default
  `["XAUUSD"]` fail-safe for an unresolved universe is PRESERVED (pinned: default policy,
  EURUSD-blocked, lowercase-pass pins all keep their exact vocabulary/assertions).

### S7-2 — det-SMC evidence assignment on the frozen proposal always raises and is swallowed — LOW — REPAIRED

- **What**: `tick_pipeline.py:886–888` does `proposal.det_evidence = _det_cand.snapshot()` on a
  `frozen=True` pydantic `TradeProposal` that declares no such field — the assignment raises on
  every call and is swallowed by `except Exception: pass`. The deterministic strategy's full
  evidence snapshot NEVER reaches the proposal/decision record (only `om._last_det_record` keeps it,
  one-deep, non-auditable per decision).
- **Root cause**: field added to the intent (comment/flow) but not to the schema; assignment used
  instead of construction.
- **REPAIRED**: `det_evidence` declared on `TradeProposal` and passed at construction; the det
  proposal construction is extracted to `signals/deterministic_smc.py::det_candidate_to_proposal`
  (behavior-preserving refactor) so the contract is unit-testable.

### S7-3 — Signal schema missing mandated identity/context fields — MEDIUM — REPAIRED (additive)

- **What**: the section's expected result requires a valid signal to carry instrument, **asset
  class**, **strategy/version**, **timeframe**, entry/stop/target/RR, model output if used,
  **timestamp/expiry**, **supporting features**, validation reasons. `TradeProposal` covers
  instrument/direction/prices/RR/model probs/reasons/timestamp but has **no** `asset_class`,
  `strategy_id`, `strategy_version`, `timeframe`, `expires_at`, `supporting_features`.
- **Root cause**: schema grew around the ML path (model identity rode `execution_id` +
  experience provenance); the strategy-identity fields were never added when deterministic
  strategies entered the pipeline.
- **REPAIRED** (additive, backward compatible): fields added; populated at every ACTIONABLE
  construction site (det-SMC helper, policy GO/sweep/predictive, AI-reversal proposals, hedge
  proposal) with REAL values only: strategy id from the producer (`deterministic_smc_v1`;
  `scalp_ml_policy` for the ML path), model identity still carried by provenance/execution_id
  (documented mapping), `timeframe="M1"` (the runtime feature contract), `expires_at` from the
  det candidate TTL (else the decision's own freshness semantics), `asset_class` from a declared
  deterministic symbol taxonomy (`domain/instrument_taxonomy.py`, S06 asset vocabulary; returns
  None for unrecognized names — never guessed), `supporting_features` = the exact gate inputs
  consumed (atr/spread/rr/htf/smc/regime) or the det evidence. NO_TRADE builders keep their
  reason-first contract (rejection precision was already compliant).

### S7-4 — RuleMatrix risk stage is production-unwired duplicate with unreconciled limits — LOW — REGISTERED (not wired, deliberate)

- **What**: `rule_matrix.evaluate_risk_and_safeguards` (:734, RULE 21 consecutive-loss freeze /
  RULE 22 +2% daily-target lock / RULE 25 3% correlated drawdown cap) is fully tested
  (`test_rule_matrix.py:422–434`) but has NO production caller; its siblings (pre-trade
  filters/entry, in-trade exits) are wired (`policy.py:1099/1106`, `order_manager.py:3385`).
  The central RiskEngine already enforces the authoritative equivalents (kill switch, daily/weekly
  loss budget, consecutive-loss cooldown, drawdown risk cut via `peak_equity`).
- **Root cause**: the rule-matrix port landed four stages; risk/safeguards duplicates protections
  that were consolidated in the RiskEngine (AGENT-6 makes the engine the single entry gate).
- **Decision (stance)**: DO NOT WIRE. The unwired rules use thresholds NOT reconciled with the
  owner's mandate (3% correlated-DD cap vs the 5% overall drawdown; +2% growth lock has no mandate
  counterpart) — wiring them would silently change effective risk limits (standing constraint:
  report mismatches, never silently change limits). Disconnected duplication is registered for the
  frozen R/E risk-table reconciliation work; the tested stage remains as documentation of the
  ported MQL5 semantics.

---

## Design stances recorded (no defect)

- **Bare `SignalPolicy()` default `["XAUUSD"]`** is the fail-safe for an UNRESOLVED universe
  (pinned by `test_symbol_whitelist_w3.py:25`); the authoritative universe is the governed broker
  catalogue (`govern_universe` sync, mandate D). Config default `enabled_symbols == []` (scope
  empty = no restriction) is pinned at `test_symbol_whitelist_w3.py:30`.
- **ML failure is fail-loud** (BUG-253): a genuine model exception propagates to the hot-path
  circuit breaker rather than falling through to another strategy — deliberate: a broken model is
  an incident, not a strategy disagreement. Strategy-layer failures (det-SMC, news, experience) are
  isolated per-tick.
- **`DecisionStabilityController`** (flip suppression/hysteresis) is a RESEARCH CANDIDATE by its
  own contract — never active without governance.
- **Model identity on proposals** rides `execution_id` + experience provenance + EXEC_TRACE
  (INV-018), not duplicated schema fields; the new `strategy_*` fields identify the STRATEGY, not
  the artifact.

---

**REPAIRS IMPLEMENTED AND PINNED (Circle 1 gate)**: S7-1 fold-aware symbol gate (+mandate-D
docstring), S7-2 `det_evidence` schema field + `det_candidate_to_proposal` single construction
site (behavior-preserving refactor), S7-3 identity fields (`asset_class`, `strategy_id`,
`strategy_version`, `timeframe`, `expires_at`, `supporting_features`) populated at all 7 actionable
construction sites with real values only (`domain/instrument_taxonomy.py` declared convention,
None = unknown). 7 pins in `tests/unit/test_section7_signal_pipeline.py` all green.

Regression gate after final change (ruff clean):
- A policy core + pins: 78 passed
- B symbol/universe/dedup: 169 passed / 9 skipped
- C rules/domain/geometry/evidence: 125 passed
- D pipeline/integration neighbors: 42 passed / 5 skipped
- Cross-section (S06 model-registry surface + BUG-271 wiring on the touched
  live_engine/tick_pipeline): 104 passed / 3 skipped
- TOTAL: 518 passed / 14 skipped, zero failures.

**STATUS: CIRCLE 1 COMPLETE. Next: Circle 2 (runtime signals + rejected cases across instrument
categories), then Circle 3 (stale/duplicate/conflicting strategies/missing model/policy bypass/
concurrency).**

## CIRCLE 2 — RUNTIME SIGNAL CATEGORIES (IN PROGRESS)

### Evidence (tests/unit/test_section7_runtime_categories.py — 7 items, 3× deterministic)

| # | Case | Result | Evidence |
|---|------|--------|----------|
| 1 | gold XAUUSD + model → GO + identity + risk handoff | VERIFIED | Golden-input reproducibility (S05-pinned feature fixture + gold tick) through the REAL pipeline/ladder/executor reproduces the deterministic GO vector (entry 2000.2 / sl 1997.0 / tp 2004.2 / rr 1.25); identity strategy_id=scalp_ml_policy, timeframe=M1, asset_class=gold; `_RecordingRiskEngine` receives the proposal on the last stage |
| 2 | XAUUSDm broker spelling → signal PRESERVED | VERIFIED | Same golden input under the broker spelling: fold-aware gate passes (reason != SYMBOL_NOT_ENABLED), same BUY_MARKET GO, asset_class folds to gold |
| 3-5 | EURUSD/US30/BTCUSD no model → deterministic strategy evaluates | VERIFIED | MODEL_NOT_AVAILABLE → `det_candidate_to_proposal` (DET_SMC_BUY/SELL) on `_det_smc_fv` evidence with precise reasons; no manufactured ML probabilities |
| 6 | disabled symbol → exact reason + neighbour unaffected | VERIFIED | SYMBOL_NOT_ENABLED with opt/decision stage on USDJPY while the gold neighbour still GOs |
| 7 | identical inputs → identical decisions | VERIFIED | Two independent pipelines/contexts: action + reason_code + entry/sl/tp equal |

### Runtime rejection-precision findings (real feature engine, synthetic streams)

The C2 harness drove the REAL ScalpFeatureEngine + MarketRegimeClassifier +
SignalPolicy ladder over shaped streams and every rejection carried an exact
machine-readable reason (audit requirement VERIFIED at runtime):
`NO_CANDIDATE_RANGING_MEAN_REVERSION` (regime-default candidate gate),
`BUY_REJECTED_SR_RESISTANCE_MARGIN_FAIL` (SR_MARGIN_FILTER stage),
`'SPREAD_TP_RATIO_EXCEEDED (0.18 > 0.15)'` (SPREAD_TP_GATE stage, numbers in
the reason), SYMBOL_NOT_ENABLED, MODEL_NOT_AVAILABLE → det fallback.

Classifier calibration laws (harness recipe, verified against the live rule
set): TRENDING_MOMENTUM needs (|sum_ret| >= 0.0010 OR |norm_ofi| >= 0.40) AND
rv_5m >= 0.0004 inside a 300 s ring with >= min_ticks_for_stats (15) ticks;
warmup below that returns RANGING_MEAN_REVERSION.

### Fixture taxonomy (honest labeling)

Real (under test): TickPipeline.run_pre/run_post_policy_stages, SignalPolicy
(all gates), DeterministicSMCEngine, BarAggregator, ScalpFeatureEngine (in the
category cases), MarketRegimeClassifier (in the category cases),
DecisionExecutor.execute_decision_stage, RiskEngine call site (recording
verdict). Named seams (labeled in-file): S05-pinned golden FeatureVector +
regime_state=None for the GO/handoff cases (golden-input reproducibility — the
S05 pin law), synthetic ticks/bars (no MT5 terminal in this environment;
external broker verification remains BLOCKED), no-op edges for
experience/intelligence/news/audit/hedging (their own suites pin them).

### Hardening notes (stub surface only — real runtime provides all)

`decision_executor.execute_entry` calls `om._evaluate_hedging_policy(...)`
(:1143), `om.order_manager.update_account_snapshot(...)` and reads
`om._peak_equity` UNGUARDED in the post-dispatch path. live_engine's real
OrderManager provides all three; the harness stubs them explicitly. Logged
for transparency, not a runtime defect.

### Next

C2 gate: regression batches A-D + cross-section re-run; then C3 adversarial
(stale/duplicate/conflicting strategies/missing model/policy bypass/concurrent
signals); final 3/3 after the last change.

### CIRCLE 2 GATE — regression after the C2 file (latest change)

| Batch | Composition (real files, ls-verified) | Result |
|-------|----------------------------------------|--------|
| A | whitelist_w3, multi_symbol_runtime, s7_signal_pipeline, s7_runtime_categories, policy, policy_build_nt, policy_threshold_ownership, policy_predictive_limit, policy_flip_protection_pins_bug227, policy_throttle_pins_bug227, policy_warmup_range_seam_bug230, policy_exposure_limits, bug245_policy_candidate_measure | **115 passed** |
| B | decision_dedup_replay, dedup_guard, feature_contract, htf_warmup_gate, live_engine_regime_state_freshness, gate_bypass_detection, ml_contract_drift, ml_phase1_serving_contract, bug283_hunter_regime_adapter | **132 passed / 10 skipped** |
| C | rule_matrix, domain_models, decision_evidence_completeness, decision_id_integrity, evidence_semantics_bug140, broker_identity_ownership, bug262_close_time_evidence | **78 passed** |
| D | order_lifecycle, order_manager_exit_bugs, risk_engine, risk_circuit_breakers, risk_rejection_diagnostics, dispatch_risk_gate, bug258_reversal_risk_bypass, execution_architecture, exit_policy_geometry, sizing_policy_failclosed, statistical_gate_policy_pins, portfolio_guard | **120 passed** |
| X | multi_instrument_scanner, scanner_engine_interlink, universe_scanner_scheduling, storage_lifecycle_wiring, storage_policy, strategy_factory_registry_invariant, strategy_lifecycle_snapshot, smoke_self, c4_symbol_magic_unlock, config_startup_section1, learning_restart_recovery | **149 passed / 3 FAILED (PRE-EXISTING)** |

**PRE-EXISTING (out of S07 scope, baseline-proven)**: `tests/unit/test_smoke_self.py`
— `test_every_critical_check_is_registered_in_runner`,
`test_safety_case_count`, `test_full_smoke_under_budget` fail identically
(repro: 4 failures incl. `test_fast_smoke_under_budget`) in the PRISTINE
worktree at `d683a78` (`/home/user/tmp/wt_pre`). No S02–S07 change touches the
smoke manifest; excluded from the S07 gate with this evidence. Recommended
follow-up: §9/domain team owns the smoke manifest completeness.

Ruff: clean on every S07-touched file.
C2 file determinism: 7/7 green on 3 consecutive isolated runs.

## CIRCLE 3 — ADVERSARIAL SIGNAL CASES (tests/unit/test_section7_adversarial_signals.py)

| # | Case | Result | Evidence |
|---|------|--------|----------|
| 1 | stale signal source | VERIFIED | dead/unfed stream tick -> deterministic `PROBS_UNAVAILABLE_DEGRADED` at `INFERENCE_DEGRADED` (NO_TRADE, repeated identical; never a fabricated signal) |
| 2 | duplicate tick | VERIFIED | second surface never a GO (`TICK_DUPLICATE_SUPPRESSED`-class suppression), every non-GO carries a precise reason |
| 3 | conflicting strategies | VERIFIED | opposing BUY/SELL signals get unique execution_ids and honest directions; executor DEDUP_GATE re-surface (BUG-169) NEVER re-dispatches (open_position call count unchanged) |
| 4 | missing model | VERIFIED | bare-policy symbol gate rejects with exact vocab (reason SYMBOL_NOT_ENABLED / stage SYMBOL_WHITELIST_GATE / blocked_by SYMBOL_WHITELIST) + universe-unresolved fail-safe log; det fallback carries deterministic_smc_v1/mql5_ref_port_v1/M1/forex identity |
| 5 | policy bypass attempts | VERIFIED | degenerate all-zero probabilities -> NO_TRADE with precise reason; NaN feature field -> clean NO_TRADE (no NaN-poisoned signal) |
| 6 | concurrent signals | VERIFIED | 4 threads x 4 evaluates: zero errors, 16 unique execution_ids, every outcome carries a reason |

### S7-5 REPAIRED — det candidate boundary crash (found by C3)
`det_candidate_to_proposal` built TradeProposal with
`risk_reward_ratio=float(cand.evidence.get("rr", 0.0) or 0.0)` — a partial
deterministic candidate (no `evidence["rr"]`, or non-positive geometry)
raised an UNCAUGHT pydantic ValidationError (rr must be > 0) that would kill
the live tick loop. REPAIR (`src/nexus_scalp/signals/deterministic_smc.py`,
pre-construction guard): geometry contract (direction != 0, rr > 0, finite
positive entry/stop/tp) -> otherwise a CLEAN `NO_TRADE` /
`DET_GEOMETRY_INCOMPLETE` at `DET_CANDIDATE_GATE` (identity None per the
NO_TRADE convention). Pinned in test 4 (both contracts: fail-safe AND the
evidenced-candidate identity). Engine behavior with proper candidates
unchanged (identity/geometry pins green).

Fixture note (documented fixture defect, not a runtime defect): pairing the
S05 gold-scale feature fixture with FX-scale prices produces negative
geometry (scale mismatch). The C3 FX case uses a scale-consistent FX
fixture; the runtime feature engine always produces scale-consistent vectors.

Vocabulary corrections (phantoms removed from the register's working notes):
`TIME_STALE_TICK`, `REGIME_STATE_STALE`, `StrategySpec.staleness` DO NOT
exist in src/. Real staleness vocabularies: `PROBS_UNAVAILABLE_DEGRADED`
(INFERENCE_DEGRADED), `TICK_DUPLICATE_SUPPRESSED`, `G29_BLOCKED_BY_STALE`
(post-stages), risk-layer `TIME_STALE`.

### C3 file state
6/6 green (3 consecutive runs), ruff clean. S07 suite total: 7 (C1) + 7 (C2)
+ 6 (C3) = 20 pins.

### NEXT — final gate (3/3 after the S7-5 repair)
Three consecutive clean runs of batches A-D + X; then S07 closes with the
H-format report.

## FINAL GATE — 3/3 CLEAN CIRCLES AFTER THE LAST CHANGE (S7-5 repair)

Last change: `src/nexus_scalp/signals/deterministic_smc.py` S7-5 fail-safe
+ `tests/unit/test_section7_adversarial_signals.py` (2026-12-22).

| Circle | A (policy+S7) | B (dedup/ml/regime) | C (evidence/integrity) | D (exec/risk) | X (cross-section) |
|--------|---------------|---------------------|------------------------|---------------|-------------------|
| 1 | 121 passed | 132 passed / 10 skipped (ENOSPC retry, clean pass) | 78 passed | 120 passed | 149 passed + 3 documented pre-existing |
| 2 | 121 passed | 132 passed / 10 skipped | 78 passed | 120 passed | 149 passed + 3 documented pre-existing |
| 3 | 121 passed | 132 passed / 10 skipped (ENOSPC retry, clean pass) | 78 passed | 120 passed | 149 passed + 3 documented pre-existing |

Per circle total: 599 passed / 10 skipped / 3 documented pre-existing
(`test_smoke_self` manifest+duration — baseline-proven at d683a78, out of
S07 scope). Ruff clean on all S07-touched files. Environment notes: the
shared disk hit ENOSPC twice during batch B (each circle's heavy ML suites);
retries after cleanup are the recorded results. 

## SECTION 07 STATUS: CLOSED — 3/3

Defects: S7-1 REPAIRED (fold-aware symbol gate), S7-2 REPAIRED
(det_candidate_to_proposal identity), S7-3 REPAIRED (SIGNAL_IDENTITY contract
at 4 actionable sites + executor + det + ML gate inputs), S7-4 NOT APPLICABLE
(DO NOT WIRE), S7-5 REPAIRED (det boundary crash). 20 S07 pins green.
Runtime signal claims: PARTIALLY VERIFIED (synthetic streams + golden
fixtures; live MT5 execution = BLOCKED per SHADOW doctrine).
