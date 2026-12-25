# SECTION 04 — Configuration map

Field-by-field map of every runtime setting this section inspected: where it
is defined, where it is resolved, what value is effective at runtime, and who
consumes it. **Nothing in this map was changed** (§5 report-only rule).

## Risk mandate (standing §5)

| Field | Source (write) | Resolution | Effective | Consumer(s) |
|---|---|---|---|---|
| `risk_per_trade_pct` | mandate yaml **0.25** | `configuration/mandate.py:104 resolve_risk_mandate()` (called `config.py:127`) | **0.25** | `risk/portfolio_guard.py:57,125`, `live_portfolio_authority.py:624` (hard const) |
| `risk_per_trade_pct` (active config) | `configs/live.yaml:48` **0.75** | loaded at boot `cli/engine_boot.py:89` | LOOSER than mandate — **REPORTED mismatch**; enforcement holds 0.25 | `risk/portfolio_guard.py` |
| `max_concurrent_positions` | `configs/live.yaml:46` **2** (mandate 3) | same boot path | 2 (stricter) | position manager |
| daily stop / total dd / reserve / leverage / max positions | mandate yaml 1% / 5% / 0.75% / 2x / 3 | `resolve_risk_mandate` | as approved | `_MANDATE_EFFECTIVE` (config.py) |
| entry caps 30/instr-EAT-day, 10,000/day | mandate table | `MANDATE_DIVERGENCES` vs mandate-yaml 2/6 | **2 / 6 (stricter-wins)** | entry gate |
| timezone | mandate `Africa/Dar_es_Salaam` | `resolve_risk_mandate` | Africa/Dar_es_Salaam | scheduler/report clock |
| 07:00 EAT report | mandate | R/E section (future) | — | NOT VERIFIED here |

## Market data / aggregation

| Field | Source | Effective | Consumer(s) |
|---|---|---|---|
| aggregator timeframe | `BarAggregator(symbol, timeframe_minutes=1)` (`live_engine._ctx_for`, `__init__` :877-883) | M1 | `process_tick`, `get_completed_bars` |
| `COMPLETED_BARS_MAXLEN` | `bar_aggregator.py` class const **20000** | 20000 | `_resync_from_broker` reseed window bound |
| bar identity law | `bar_aggregator._same_instrument` (S4-1) | alias/suffix fold; digit-suffix pairs REJECT | `process_tick`, `reseed` |
| tick invariants | `domain/models.py TickData` | bid>0, ask>0, bid<=ask, finite, UTC | every tick path |
| HTF periods | `features/scalp_features.aggregate_bars(m1, period)`; `HTF_HISTORY_BARS=4000` | M15/M30/H1/H4 buckets, UTC-minute aligned | `_FastHTFState`, HTF features |
| trailing HTF bucket | `aggregate_bars` (S4-11) | `is_complete=False` (forming) | metadata only (closedness filtered by timestamp) |
| forming-bar law | `indicators/resample.is_current_bar_forming` + `BarResampler` is_complete filter | boundary-correct | history serving (BUG-308) |
| history caps | `mt5_adapter.get_rate_history` **100_000** bars; unknown-TF → M1 fallback (loud label validation) | as source | warmup, resync, charts |
| tick staleness | adapter tick-staleness law **30s** | 30s | `SymbolScanStatus.snapshot` (S4-9), freshness verdicts |

## Per-instrument context (SECTION 04 core)

| Field | Source | Effective | Consumer(s) |
|---|---|---|---|
| `SymbolContext.liquidity_governor` | `symbol_context.py` (S4-2); primary SHARES `engine.liquidity_governor` | per instrument | `inference.build_live_feature_vector`, `tick_pipeline._liq_ok`, `feature_contract.inference_blocker_reason`, shadow70 `build_liquidity_10`, `_build_retrain_record` |
| `model.liquidity_features_enabled` | settings DB row (ModelLab toggle), default False | unchanged | `LiquidityGovernor.enabled`, `apply_feature_contract_requirements` fan-out |
| `SymbolContext.rolling_feature_records` | S4-4; primary SHARES `engine._rolling_feature_records` deque (maxlen 4000) | per instrument | `bar_handler` radar/fine-tune (primary only), warmup, resync |
| `SymbolContext.feed_tracker` | `feed_epoch.FeedEpochTracker` per ctx (S4-10) | per instrument | `_process_tick_pipeline` classify; epoch fan-out from `runtime_loop` |
| `SymbolContext.warmup_state` / `inference_enabled` | per ctx; engine attr mirrors PRIMARY | per instrument | warmup gate, `tick_pipeline` |
| `engine._last_regime_state` | mirror of PRIMARY ctx `last_regime_state` (S4-3) | per instrument | `bar_handler`, `_build_retrain_record`, status display |
| pipeline lock | `live_engine._pipeline_lock` (S4-8, lazy init) | 1 holder | loop + web threadpool entries |
| ctx create lock | `live_engine._CTX_CREATE_LOCK` (S4-8) | atomic lazy-create | `_ctx_for` |
| `scan.broker_symbol` | boot probe + first-contact `probe_broker_spelling` alignment (S4-1b) | broker spelling per ctx | spec fetches, dashboard |
| BrokerSpec per pair | `symbol_context.BrokerSpec.from_symbol_info` (point/digits/contract_size/volume) | per instrument | risk math, spread points (S03 E-series) |

## Warmup / liquidity

| Field | Source | Effective | Consumer(s) |
|---|---|---|---|
| HTF warmup requirements | `WarmupService.evaluate_warmup_readiness` (H1/H4 bar sufficiency per symbol) | per instrument | `_set_warmup`, proposals |
| cold start | `WarmupService.cold_start_warmup(symbol)` → `_ctx_for(symbol)` (S4-5) | per instrument | runtime_mode, boot |
| liquidity warm cadence | new M1 bar + STALE retry ≥15s (`tick_pipeline`, S4-2 per-ctx retry stamp) | per instrument | `LiquidityGovernor.compute_from_engine` |
| `GOVERNOR_SNAPSHOT_MAX_AGE_SEC` | `shadow/shadow70/liq_provider.py` **90.0** | 90s | shadow 70D reuse window |
| `LIQUIDITY_FALLBACK_HISTORY_LIMIT` | `liq_provider.py` **4000** | 4000 bars | bounded recompute |
| seed history window | `_resync_from_bars` seeds ~**20000** M1 | 20k bars | liquidity governor full window (0/594 parity) |
