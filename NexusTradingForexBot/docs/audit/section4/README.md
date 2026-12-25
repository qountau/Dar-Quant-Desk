# SECTION 04 — Per-Instrument Context, Market Data and Warmup (H-report)

**DECISION: PARTIALLY VERIFIED — 3/3 circles complete.** All 12 registered
defects (S4-1..S4-12) are repaired with regression evidence (380 passed /
11 skipped across the S04 evidence batches + 15 new isolation pins, ruff
clean). Every acceptance criterion is VERIFIED at code/concurrency level;
LIVE multi-broker behavior remains PARTIALLY VERIFIED / BLOCKED where it
requires a real terminal connection (SHADOW mandate: no broker mutations, no
live trading). No §5 risk limit was changed (report-only).

Scope: tick-to-bar aggregation, candle construction, M1+HTF history,
missing/duplicate/out-of-order ticks, gaps, broker timestamps, timezone
conversion, historical limits, freshness, spread/liquidity state, HTF
warmup, per-instrument state init, and all mutable state shared between
symbols.

---

## Claims and evidence

| # | Claim | Label | Evidence |
|---|---|---|---|
| 1 | Every instrument owns isolated state (tick stream, bar aggregator, OHLC/history, feature cache, TF history, warmup, liquidity, regime, data quality, dedup, timestamps) | **VERIFIED** | `symbol_context.py` fields + `_ensure_ctx_market_state` (live_engine); pins `test_section4_context_isolation.py` (own governor/buffer/tracker, idempotent wiring); `test_multi_symbol_runtime.py` 24 pins; Batch B 103 passed |
| 2 | Gold data never contaminates EURUSD (bars, records, regime, liquidity) | **VERIFIED** | pins (foreign tick/reseed fail-closed, digit-twin reject); Circle-2 trace lines `ctx[EURUSD]/ctx[XAUUSD]` interleaving, foreign-reject, per-ctx warm (`gold VALID / eur INVALID`); AG-13 17 integrity pins |
| 3 | One symbol's warmup never marks another ready | **VERIFIED** | per-ctx `warmup_state`/`inference_enabled` (`_set_warmup`-mirrors pattern); `test_symbol_contexts_are_isolated` (warmup never inherited); `test_htf_warmup_gate.py`; Circle-2 |
| 4 | Bars correctly constructed/timestamped (duplicate, out-of-order, gap verified) | **VERIFIED** | AG-13 suite (dup idempotent, out-of-order drop, gap seal-once, no filler bars, forming never complete, future-stamp law); `test_bug308_forming_bar_boundary.py`; `test_bug234_htf_window_parity.py`; Circle-2 trace |
| 5 | TF (M1+HTF) warmup independently calculated and rebuilt correctly | **VERIFIED** (code-level); persistence across real-broker restart **PARTIALLY VERIFIED** | `test_htf_warmup_gate.py`, `test_runtime_70d_warmup.py` (integration), `test_bug106_phase2_optimization.py` (`_FastHTFState` == `aggregate_bars` byte parity, closed-bucket law), Circle-2 HTF closed/forming lines; restart rebuild via `reseed`+`cold_start_warmup` verified with synthetic history only |
| 6 | Stale/missing history and closed-market periods reported accurately | **VERIFIED** | S4-9 pins (LIVE→STALE progression, real tick age); `test_broker_history_sync_watermark_bug133.py`; `test_bug279_feed_stall_fail_loud.py`; `indicators/resample.is_current_bar_forming` boundary law + `BarResampler` completeness filter (S03 BUG-308 pins) |
| 7 | Invalid/stale data blocks only the affected inference path with precise reason + recovery condition | **VERIFIED** | per-ctx `_liq_ok` + `inference_blocker_reason(tick_symbol)` routing (S4-2); fail-closed warmup proposals (`WARMING_UP`+reason); `test_70d_feature_contract.py`, `test_70d_inference_validator_task3.py` (Batch C 143 passed) |
| 8 | Catalogue add/remove without cross-wire or leak | **PARTIALLY VERIFIED** | per-ctx isolation + `_ctx_for` atomic create (8-thread single-winner pin) cover the wiring; a true catalogue ADD/REMOVE lifecycle run against a live broker catalogue is **BLOCKED** (SHADOW, no terminal) and belongs to the frozen U/D catalogue section |
| 9 | Restart/reconnect restores/rebuilds without duplicate or fabricated candles | **VERIFIED** | S4-7 reseed identity guard (pins); AG-13 rebase+clear pins; `test_chart_resync_phase15b.py`; `test_decision_dedup_replay.py` (reconnect-replay shield 28 pins); S4-10 fan-out pin |
| 10 | Contexts truly isolated under concurrent updates | **VERIFIED** | S4-8 pipeline lock pin (two-thread serialization); `_ctx_for` create-lock pin (8 threads, one winner); `test_three_instrument_same_runtime_e2e`; web-threadpool race closed by the same lock |
| 11 | Warmup/data requirements are strategy/timeframe/asset appropriate (not Forex-copied) | **PARTIALLY VERIFIED** | per-symbol HTF history requirements + per-pair `BrokerSpec`/`symbol_info` math (S03 E-series) are per-instrument; strategy-level per-asset tuning is future S/R scope |
| 12 | §5 risk settings inspected, mismatches reported, nothing silently changed | **VERIFIED** (report-only) | see below; `resolve_risk_mandate()` EFFECTIVE vs table captured in `configuration_map.md` |
| 13 | LIVE multi-broker suffix behavior end-to-end | **PARTIALLY VERIFIED / BLOCKED** | identity fold + spelling alignment verified on real classes with synthetic ticks; a real suffix-broker terminal run is **BLOCKED** (no connection under SHADOW rules) — mocks are not proof of external connectivity |

---

## Circle logs

### CIRCLE 1 — Source inspection (all aggregator/history/context/cache/warmup/timestamp code)

* Modules read in full or by contract: `market_data/bar_aggregator.py`
  (identity law, monotonicity, gap-seal-once, reseed), `market_data/paper_stress.py`,
  `application/live/{symbol_context,warmup,tick_pipeline,feed_epoch,bar_handler,runtime_loop,multi_scanner,scanner_integration,inference,feature_contract,shadow_recorder}.py`,
  `application/live_freshness.py`, `features/{scalp_features,liquidity_runtime}.py`,
  `model_generation/schema_v2_incremental.py` (`_FastHTFState` closed-bucket law),
  `indicators/resample.py` (`is_current_bar_forming`), `shadow/shadow70/liq_provider.py`,
  `domain/models.py` (`TickData` invariants), `web/server.py` simulation path,
  `configuration/mandate.py`, `cli/engine_boot.py`, `adapters/mt5/mt5_adapter.py`
  (history/tick getters, stamping semantics).
* Shared mutable state audit: engine-level `liquidity_governor`,
  `_last_regime_state`, `_rolling_feature_records`, `_active_ctx`,
  `warmup_state` + the `_last_tick/_last_fv/_last_probs/_last_proposal`
  display mirrors. The first five are now per-instrument (primary mirrors);
  the display mirrors are serialized by the pipeline lock and documented as
  "last processed tick of any symbol" telemetry (no processing input reads
  them — verified by consumer grep).
* Timestamp/timezone: `TickData` UTC-enforced; aggregator bucket alignment on
  UTC minutes; `BarData` stamping laws (BUG-308 forming mark, BUG-285 drop
  stamp = REQUESTED symbol); S4-9 real-age derivation.
* Regression evidence: batches A–E + pins (**380 passed / 11 skipped**),
  ruff clean on every touched file. All repairs reviewed hunk-by-hunk after
  the fixes for the three test-breaking slips (stub `_ctx_for`/`_ensure`
  binding, AG-13 idioms, digit-fold precedence) — all corrected and re-run.

### CIRCLE 2 — Tick/history traces through each context

Harness `docs/audit/section4/circle2_trace.py` (verification driver, inputs
synthetic-but-labeled; classes are the real production ones). Trace log:
`docs/audit/section4/circle2_trace.log`. Key lines:

* Wiring: primary governor/buffer SHARED with engine; gold governor/buffer/
  tracker OWNED — no cross-wire.
* Interleaved EURUSD/EURUSDm/XAUUSD stream: suffix spelling folds into the
  EURUSD context and candle; per-ctx forming highs independent.
* Minute rollover seals exactly one M1 bar per context (open/prev-close law
  pinned by AG-13).
* FOREIGN tick to EURUSD ctx → ValueError, state untouched. DUPLICATE tick →
  idempotent. OUT-OF-ORDER tick → dropped (`Out-of-order tick dropped` log).
* HTF aggregation: 12:00/12:15 buckets `complete=True`; trailing 12:30
  bucket `complete=False` (S4-11).
* Restart/resync: gold reseeded from `XAUUSDm`-spelled history (accepted,
  logged as spelling variance); foreign (EURUSD) history REJECTED with
  "history left untouched"; EURUSD bars untouched by gold's reseed.
* Per-symbol liquidity warm: `gold_gov.causal=VALID`, `eur_gov.causal=INVALID`
  — only the fed instrument warmed (the S4-2 money shot).
* Freshness: the stale-stamped EURUSD tick reports `feed_status=STALE` with
  a real `tick_age_sec` (S4-9).

### CIRCLE 3 — Concurrency + fault injection

* **Concurrency**: `_process_tick_pipeline` two-thread serialization pin
  (second caller blocked while the first holds the lock); `_ctx_for`
  8-thread lazy-create race → exactly ONE winner context shared by all
  callers; web-threadpool PAPER path serialized by the same lock (S4-8).
* **Cross-symbol contamination**: pin matrix (governor/buffer/tracker
  isolation, regime mirror-primary-only) + `test_three_instrument_same_runtime_e2e`.
* **Gaps**: AG-13 gap-seal-once pins; `test_agent5_replay_gap_parity.py`
  family (S03); watermark history tests.
* **Duplicate data**: AG-13 md1 (exact-dup bar idempotency),
  `test_decision_dedup_replay.py` (dup proposal NO_TRADE, reconnect replay
  classes, epoch bump), S4-6 invalid-quote→None.
* **Restart**: reseed rebase + state clear (AG-13), `test_chart_resync_phase15b.py`,
  foreign-reseed fail-closed pin.
* **Stale timestamps**: future-stamp stale-law pins (AG-13), S4-9
  LIVE→STALE transition pin, feed-stall fail-loud (`test_bug279_feed_stall_fail_loud.py`).
* Totals: 380 passed / 11 skipped + 15 isolation pins all green; ruff clean.

---

## §5 mandate check (REPORT-ONLY — settings not changed)

| Setting | Approved mandate | Effective runtime | Source | Verdict |
|---|---|---|---|---|
| Risk per trade | 0.25% | 0.25% enforced | `risk/portfolio_guard.py:57,125`, `live_portfolio_authority.py:624` | ✓ |
| Daily stop | 1% | 1% | `resolve_risk_mandate` | ✓ |
| Total drawdown | 5% | 5% | `resolve_risk_mandate` | ✓ |
| Reserve | 0.75% | 0.75% | `resolve_risk_mandate` | ✓ |
| Leverage | 2x | 2x | `resolve_risk_mandate` | ✓ |
| Max positions | 3 | 3 (entry caps 2/6) | `configuration/mandate.py:104` | ✓ |
| Timezone | Africa/Dar_es_Salaam | Africa/Dar_es_Salaam | `resolve_risk_mandate` | ✓ |
| Entry caps | 30/instr-EAT-day; 10,000/day | **2 / 6 (stricter-wins)** | `MANDATE_DIVERGENCES` (system-recorded) | REPORTED (divergence) |
| `configs/live.yaml:48 risk_per_trade_pct` | 0.25 | **0.75 (LOOSER)** | loaded at boot `cli/engine_boot.py:89` | REPORTED (mismatch; enforcement still holds 0.25) |
| `configs/live.yaml:46 max_concurrent_positions` | 3 | 2 (stricter) | same | REPORTED (stricter) |
| 07:00 EAT report cadence | daily | — | R/E section (future) | NOT VERIFIED (out of scope) |

Full field map: `docs/audit/section4/configuration_map.md`.
