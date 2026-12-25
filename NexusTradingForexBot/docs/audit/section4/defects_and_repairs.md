# SECTION 04 — Defects and Repairs (working register)

Per-instrument context, market data and warmup. Circle-1 findings
(2026-12-22). All test evidence is OFFLINE (Linux sandbox, no MT5 terminal —
external broker verification BLOCKED, never presented as broker proof).

⚠ MANDATE §5 CHECK (report-only, no silent changes): effective runtime risk
settings resolve to 0.25%/1%/5%/0.75%/2x/3 (Africa/Dar_es_Salaam) via
`configuration/mandate.py::resolve_risk_mandate` + `risk/portfolio_guard.py:57`
hard limit 0.25 — VERIFIED. Active-configuration mismatches, reported with
source per §5:
- `configs/live.yaml:48 risk_per_trade_pct: 0.75` vs approved 0.25 — LOOSER.
  Loaded at boot (`cli/engine_boot.py:89`); enforcement still holds 0.25 via
  `risk/portfolio_guard.py:125` (proposed > limit → reject) and
  `risk/live_portfolio_authority.py:624` (RISK_PER_TRADE_PCT const).
  NOT CHANGED (mandate: report only).
- `configs/live.yaml:46 max_concurrent_positions: 2` vs approved 3 — stricter
  (safe direction), reported.
- Entry caps: mandate table 30/instrument & 10,000/day vs mandate-yaml 2/6 —
  effective 2/6 (stricter-wins), already recorded in `MANDATE_DIVERGENCES`.
- Daily report 07:00 EAT + tz Africa/Dar_es_Salaam: tz VERIFIED in resolver
  output; report cadence out of Section-04 scope (R/E section).

---

## S4-1 (HIGH) — boot-created contexts keep CANONICAL component symbols; broker-spelled ticks fail the fail-closed bar guard

- **Where**: `live_engine.__init__:877` (`BarAggregator(symbol=config
  .execution.symbol)` for the primary) and `_boot_symbol_contexts:2789→
  _ctx_for:2893` (eager boot runs at __init__, BEFORE the adapter connects, so
  `probe_broker_spelling` falls back to the canonical name for every context).
  The lazy path's broker-spelling fix (comment at `_ctx_for:2882`, owner boot
  `boot_83dccbdd3cff`) only helps contexts created AFTER connection.
- **Failure mechanism**: the scanner feeds broker-spelled ticks
  (`scan_and_feed._make_tick` stamps the registry name, e.g. `EURUSDm`);
  `_ctx_for` fold-routes them to the canonical context whose aggregator
  symbol is `EURUSD`; `BarAggregator.process_tick` then raises
  `BarAggregator[EURUSD] got 'EURUSDm'` (fail-closed identity guard) on EVERY
  tick — the observed boot ×9 error class — feeding the hot-path circuit and
  blocking the multi-symbol feed on any suffix broker.
- **Also**: `ctx.scan.broker_symbol` is set to the probe fallback (canonical,
  non-empty) at boot and `_ctx_for`'s fold branch only fills it when EMPTY —
  so the true broker spelling is never recorded and per-pair spec fetches keep
  probing the wrong name (`get_symbol_info("EURUSD")` fails on suffix brokers).
- **Required behaviour**: component symbols and `scan.broker_symbol` must be
  the BROKER spelling the terminal serves (the documented convention); the
  spelling becomes knowable at first contact (first fed tick / connected
  probe) — align ONCE, audited, only for fold-equal identities.
- **Repair**: first-contact identity alignment in `_process_tick_pipeline`'s
  existing spec-fill step + `_ctx_for` fold branch update rule.
- **Status**: OPEN.

## S4-2 (HIGH) — LiquidityGovernor is engine-global: cross-symbol liquidity contamination

- **Where**: `live_engine:1456` single `LiquidityGovernor` with one
  `_last_snapshot` (`features/liquidity_runtime.py:430,569`);
  `tick_pipeline:546-569` warms it from whatever symbol's bars are running;
  `tick_pipeline:655-658` gates EVERY symbol's inference on that one snapshot
  (`_liq_ok`); `inference.py:189`, `feature_contract.py:199,273`,
  `shadow_recorder.py:586` read it for the 70D liquidity block.
- **Failure mechanism**: gold's new-bar warm overwrites the snapshot; EURUSD's
  next inference embeds GOLD liquidity features (60..69) and is gated by
  gold's causal state — direct mandate violation ("Every discovered
  instrument must have isolated state for ... liquidity").
- **Required**: per-instrument liquidity state; one symbol's warm/STALE state
  must not gate or colour another's inference.
- **Repair**: `SymbolContext.liquidity_governor` (primary ctx reuses the
  engine instance; `engine.liquidity_governor` keeps mirroring the primary —
  zero behavior change for single-symbol paths); all hot-path readers route
  via `_ctx_for`.
- **Status**: OPEN.

## S4-3 (MED-HIGH) — `_last_regime_state` engine-global (the per-ctx field is dead)

- **Where**: written `tick_pipeline:322,757` (whatever symbol is running),
  read `bar_handler:68,163` + `live_engine:446` (bar-close of a possibly
  DIFFERENT symbol). `SymbolContext.last_regime_state` exists but is never
  written (dead field).
- **Failure**: symbol A's regime enters symbol B's candle-intel/MSLIE/radar
  state + retrain records.
- **Repair**: write/read `ctx.last_regime_state` per symbol; engine attr
  mirrors the primary (compat).
- **Status**: OPEN.

## S4-4 (MED-HIGH) — `_rolling_feature_records` shared buffer, records carry no symbol

- **Where**: engine deque appended from ANY symbol's warmup/resync/bar-close
  (`warmup.py:245`, `live_engine:3506`, `bar_handler` record path);
  consumers `bar_handler:154-155,278-326` (radar fallback + online fine-tune).
  Records have feat_* keys only — no symbol label.
- **Failure**: cross-symbol mixing of feature records used for the radar
  fallback and online fine-tune training. Online fine-tune is config-gated
  OFF by default (latent), the radar fallback is live.
- **Repair**: per-ctx rolling buffers (primary ctx shares the engine deque
  object — legacy readers unchanged); radar/regime fallbacks read the SAME
  symbol's records.
- **Status**: OPEN.

## S4-5 (MED) — `WarmupService.cold_start_warmup` uses PRIMARY instances directly

- **Where**: `warmup.py:213-247` (`self.aggregator` / `self.feature_engine` /
  `self.server_state`) — correct only when called with the primary symbol.
  The sibling `evaluate_warmup_readiness` was already fixed per-symbol
  (audit 2026-12-22f) but `cold_start_warmup` was not.
- **Failure**: any non-primary call reseeds the PRIMARY aggregator with the
  other instrument's bars (gold → EURUSD contamination); latent today (the
  only caller passes the primary) but a live trap.
- **Repair**: route via `_ctx_for(symbol)` like the sibling.
- **Status**: OPEN.

## S4-6 (MED) — `_make_tick` builds a plain dict (both probed TickData imports are dead)

- **Where**: `scanner_integration.py:271-290` imports
  `nexus_scalp.market_data.contracts.TickData` (module does NOT exist) and
  `nexus_scalp.signals.policy.TickData` (class does NOT exist) → every
  dict-returning adapter falls through to a plain dict; the typed pipeline
  then dies on `tick.symbol` (AttributeError) per symbol.
- **Repair**: build `nexus_scalp.domain.models.TickData` (the canonical
  validating model) with proper epoch→UTC conversion.
- **Status**: OPEN.

## S4-7 (MED) — `BarAggregator.reseed` lacks the symbol-identity guard

- **Where**: `market_data/bar_aggregator.py::reseed` accepts ANY bars
  (no identity check) while `process_tick` fails closed on foreign symbols.
- **Failure**: a foreign-symbol bar list silently becomes this instrument's
  history (the exact contamination class the process_tick guard exists for).
- **Repair**: same identity law as the tick guard — reject a bar list that
  does not belong to this instrument (fold-equal spellings accepted with a
  recorded variance note; foreign instruments refused loudly).
- **Status**: OPEN.

## S4-8 (MED) — web simulation endpoint calls `_process_tick_pipeline` from a FastAPI threadpool thread

- **Where**: `web/server.py:3512` (interactive PAPER simulation) runs the
  full pipeline concurrently with the event-loop tick path — `self._active_ctx`
  and every context's mutable state race (cross-symbol contamination vector
  under concurrent updates — acceptance criterion 1).
- **Repair**: serialize pipeline entries (engine-level lock) — loop calls are
  sync and uncontended; the threadpool entry waits.
- **Status**: OPEN.

## S4-9 (MED) — `feed_status` / `tick_age_sec` are dead observability

- **Where**: `SymbolScanStatus.feed_status` never written after init
  ("NO_TICK" forever; vocabulary LIVE/STALE/CLOSED unused) and
  `tick_age_sec` is pinned 0.0 at mark_tick and never aged. The multi-symbol
  API exposes both per instrument.
- **Failure**: stale/missing feeds are reported as NO_TICK/age-0 — the
  "stale/missing history and closed-market periods are reported accurately"
  acceptance criterion fails on the report surface.
- **Repair**: mark_tick sets LIVE + real age; snapshot() derives the age and
  a STALE verdict from `last_tick_ts` (no fabricated CLOSED without a
  calendar source).
- **Status**: OPEN.

## S4-10 (MED) — scanner-fed ticks bypass FeedEpochTracker (reconnect-replay shield)

- **Where**: `runtime_loop:837-851` classifies PRIMARY-poll ticks through the
  connection-epoch tracker; scanner-fed ticks only hit `ctx.mark_tick`
  (exact-duplicate dedup) + the aggregator's out-of-order guard — a
  reconnect-replayed quote with drifted bid/ask mutates the forming bar.
- **Repair**: per-ctx tracker classified in `_process_tick_pipeline`;
  disconnect/reconnect fan-out to every ctx tracker (connection-level epochs).
- **Status**: OPEN.

## S4-11 (LOW-MED) — `aggregate_bars` marks the trailing partial bucket complete

- **Where**: `features/scalp_features.py:57-115` — the final bucket is
  appended `is_complete=True` even when its period has not elapsed
  (35 minutes of M1s minted as a "complete" H4). The incremental twin
  `_FastHTFState` (schema_v2_incremental:646) already implements the correct
  closed-bucket law (`timestamp + period <= decision + 1 bar`); the batch
  path disagrees. No consumer filters on the flag (feature values unchanged),
  but the candle metadata is wrong (acceptance: bars correctly constructed).
- **Repair**: trailing bucket `is_complete` reflects real period coverage
  (parity-safe: train and live call the same function).
- **Status**: OPEN.

## S4-12 (LOW) — `evaluate_warmup_readiness` log lines read engine-level `warmup_state`

- **Where**: `warmup.py` warnings print `self.warmup_state` (the PRIMARY's)
  while evaluating a non-primary symbol.
- **Repair**: print the evaluated symbol's own state.
- **Status**: OPEN.

---

## Repair log — SECTION 04 (all 12 defects addressed)

Design law (whole repair): the PRIMARY context SHARES the engine's own
instances (governor, record deque) so single-symbol behavior is
byte-identical; every OTHER instrument owns isolated copies. Legacy engine
attributes (`engine.liquidity_governor`, `engine._rolling_feature_records`,
`engine._last_regime_state`) mirror the PRIMARY only. The aggregator's
mid-flight symbol relabel was REJECTED (it would break the primary poll path
because `get_last_tick` stamps the REQUESTED name) in favor of the
identity-fold guard.

| Defect | Repair | Files | Verified by |
|---|---|---|---|
| S4-1 | `_same_instrument` identity law at the bar boundary (alias/suffix fold via `feature_contract._norm_symbol`/`_SYMBOL_ALIASES`, digit-suffix pairs like US30/US300 REJECTED fail-closed); first-contact `probe_broker_spelling` alignment of `ctx.scan.broker_symbol` in the pipeline (S4-1b) | `market_data/bar_aggregator.py`, `application/live_engine.py` (`_process_tick_pipeline_locked`) | pins `test_section4_context_isolation.py` (fold/reject), AG-13 suite, `test_multi_symbol_runtime.py`, Circle-2 trace |
| S4-2 | per-instrument `LiquidityGovernor`: `SymbolContext.liquidity_governor` (primary shares engine's); routing in `inference.build_live_feature_vector`, `tick_pipeline` warm + `_liq_ok` gate, `feature_contract` gate/enable fan-out, `shadow_recorder` + `shadow70.liq_provider.build_liquidity_10`, `_build_retrain_record`, `_warm_liquidity_from_bars(ctx=...)` | `symbol_context.py`, `live_engine.py`, `tick_pipeline.py`, `inference.py`, `feature_contract.py`, `shadow_recorder.py`, `shadow/shadow70/liq_provider.py` | pins (own-state/no-cross-wire), 70D/shadow batches (143 passed), Circle-2 warm trace (gold VALID, EURUSD untouched) |
| S4-3 | `tick_pipeline` writes `ctx.last_regime_state`; engine `_last_regime_state` mirrors the PRIMARY context only; `bar_handler`/`_build_retrain_record` read the tick's own ctx | `tick_pipeline.py` (both write sites), `bar_handler.py`, `live_engine.py` | pin (mirror-primary-only), Batch B (103 passed) |
| S4-4 | per-ctx `rolling_feature_records` (primary SHARES the engine deque object — every legacy reader byte-identical); `bar_handler`/`cold_start_warmup`/`_resync_from_broker` append to the ctx buffer; the online fine-tune training path runs on PRIMARY bar closes only (width-filter deque rebuild re-points the primary alias) | `live_engine.py`, `warmup.py`, `bar_handler.py` | pins (own-buffer), `test_agent16_hotpath_perf.py` (width-filter suite green) |
| S4-5 | `cold_start_warmup` routes aggregator/feature engine/liquidity/records through `_ctx_for(symbol)`; chart-visuals push limited to the primary's aggregator | `application/live/warmup.py` | `test_htf_warmup_gate.py`, `test_runtime_70d_warmup.py` (integration), Batch B |
| S4-6 | `_make_tick` builds a real `domain.models.TickData` (UTC-normalized; invalid/incomplete quotes return None — never a fabricated dict) | `application/live/scanner_integration.py` | pins (domain build + reject), Batch D scanner suite |
| S4-7 | `reseed` refuses foreign-instrument history (`ValueError`, history untouched); same-instrument spelling variance accepted and logged | `market_data/bar_aggregator.py` | pins (refuse/accept), `test_chart_resync_phase15b.py` |
| S4-8 | `_process_tick_pipeline` serialized by `threading.Lock` (lazy-init safe for stand-ins); `_ctx_for` lazy-create atomic (`_CTX_CREATE_LOCK`, winner-takes-insert) | `live_engine.py` | pin (two-thread serialization + 8-thread single-winner) |
| S4-9 | `mark_tick` writes `feed_status="LIVE"`; `SymbolScanStatus.snapshot` derives real tick age + STALE>30s verdict (never a stale cached 0.0) | `application/live/symbol_context.py` | pin (LIVE→STALE progression), Circle-2 snapshot line |
| S4-10 | per-ctx `FeedEpochTracker`; disconnect/reconnect fan-out (`_note_feed_epoch_event` from `runtime_loop`); `_process_tick_pipeline` classifies every tick against its ctx tracker (scanner-fed ticks now covered) | `symbol_context.py`, `live_engine.py`, `runtime_loop.py` | pin (fan-out bumps every tracker), Batch D (`test_decision_dedup_replay`) |
| S4-11 | `aggregate_bars` trailing bucket `is_complete=False` (forming); closed buckets unchanged; metadata only — consumers filter closedness by timestamp (`_FastHTFState` closed-bucket law) | `features/scalp_features.py` | pin (closed=True/forming=False), `test_bug106_phase2_optimization.py` byte-parity, `test_bug234_htf_window_parity.py` |
| S4-12 | `evaluate_warmup_readiness` logs the EVALUATED symbol's own `warmup_state` | `application/live/warmup.py` | Batch B (log-state change covered by `test_htf_warmup_gate`) |

### §5 mandate check (REPORT-ONLY — no limit changed)

* `resolve_risk_mandate()` (`configuration/mandate.py:104`, called from `config.py:127`) EFFECTIVE: 0.25% risk/trade, 1% daily-stop, 5% total, 0.75% reserve, 2x leverage, 3 positions, tz `Africa/Dar_es_Salaam` ✓.
* `MANDATE_DIVERGENCES` (system-recorded, stricter-wins): entry caps table 30/instr-EAT-day + 10,000/day vs mandate-yaml 2/6 → effective **2 entry caps / 6**. Table values NOT enforced — reported.
* Active-config mismatches (REPORTED, not changed): `configs/live.yaml:48 risk_per_trade_pct: 0.75` is LOOSER than the approved 0.25 (loaded at boot `cli/engine_boot.py:89`; enforcement holds 0.25 via `risk/portfolio_guard.py:57,125` + `live_portfolio_authority.py:624` const); `configs/live.yaml:46 max_concurrent_positions: 2` (stricter than table 3, consistent with effective 2-entry-cap).
* 07:00 EAT report cadence = R/E section scope (future), not verified here.
