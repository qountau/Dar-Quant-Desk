# Section 05 — Configuration and Contract Map

Every knob that shapes features, indicators and the strategy engine, where it
is defined, who consumes it, and which test pins it. Nothing here is changed
by the audit except where the "After" column names a repair.

## 1. Feature engine (`features/scalp_features.py`)

| Knob | Value / law | Set by | Consumed by | Pinned by |
|------|-------------|--------|-------------|-----------|
| `price_point` (engine + FeatureVector field) | broker point; None/0.0 = legacy constants | `live_engine._ctx_for` + pipeline spec-fill (`ctx.broker_spec.point`) | unit floors + `to_tensor_input` normalization | `test_section5_feature_formulas` (floors + feat_8) |
| ATR floor | `20*point` (gold 0.20) | S5-2 law | feat_8/9/10/11/23/33/38/39 normalization | same |
| Range floor | `1*point` (gold 0.01) | S5-2 law | wick/body ratios, lag-1 range | same |
| ATR fallback | `150*point` (gold 1.50) | S5-2 law | cold start + `validate_and_fallback` | same (fallback + cold-start pins) |
| `fvg_mitigation_sensitivity` | 0.5 default (runtime hot-reload) | `config.algo` → engine ctor | FVG gap scaling (`safe_atr*sensitivity`) | parity corpus |
| `order_block_lookback_bars` | 30 default | `config.algo` → engine ctor | OB detection window | parity corpus |
| Warmup | `< 55` completed bars → cold-start vector | compute gate | inference gate | `test_cold_start_deterministic_under_55_bars` |
| Tensor contract | 50 floats, sanitize→0, clamp [−3,3], `NUM_FEATURES == active_dimension()` | `features/schema.py` registry | model serving (`inference`), samples | `test_70d_feature_contract`, `test_70d_parity_task3` |
| HTF aggregation | closed-bar `floor(t/TF)*TF` buckets, M15/M30/H1/H4 | `indicators/resample.py` + `_FastHTFState` (builder) | feat_40-43 HTF block | `test_bug106` (byte parity), `test_bug234` |

## 2. Policy price law (`signals/policy.py`) — after S5-1/S5-2

| Knob | Before | After | Consumer | Pin |
|------|--------|-------|----------|-----|
| SL/TP quantization | `round(x, 2)` | `_qprice(x) = round(x, spec.digits)` (legacy `round(x,2)` w/o spec) | TradeProposal stop_loss/take_profit | `test_sl_tp_quantized_to_contract_digits`, `test_gold_legacy_path_byte_identical` |
| Pending offsets | `±0.15 / ±0.12` fixed | `15*point / 12*point` (identical at gold point=0.01) | pending entries | same (candidate path) |
| Spread record | `round(ask-bid, 2)` | raw float for gates; 6-dp for `risk_checks` payload | `spread_atr_ratio`, `spread_tp_ratio`, session-pct gates | `test_fx_spread_gate_nonvacuous` |
| Policy ATR floor | `max(atr, 0.50)`, fallback 1.50 | `50*point` / `150*point` | structural SL/TP reconstruction, ratios | `test_policy_atr_floor_point_scaled` |
| Live spec wiring | — | `tick_pipeline` passes `broker_spec=ctx.broker_spec` | per-instrument law at runtime | circle2 trace (wiring mirrors call sites) |

## 3. Hunter registry (`model_generation/strategy_factory.py`)

| Column | Meaning | Pinned by |
|--------|---------|-----------|
| `setup_types` | compatible setup families | `test_hunter_sample_strategy_coverage` |
| `session_gate` | None = any; "LONDON" = `_session_hit` row gate | registry tests |
| `regime_ok` | short vocabulary TRENDING/RANGING after `_REGIME_NORMALIZE` (BUG-283 fail-closed) | `test_bug283_hunter_regime_adapter` |
| `atr_tp_mult / atr_stop_mult` | TP/stop in ATR price distances | `test_registry_rr_floor_holds_statically` (ratio ≥ rr_floor) |
| `rr_floor` | static RR invariant (`tp/stop` is structural — S5-9) | same |
| `risk_fraction` | **0.0025** mandate-strict (was 0.005) | `test_entrydecision_risk_fraction_is_mandate_strict` |
| stop distance | `stop_hunt_depth_atr (ratio) × atr` (S5-4) | `test_hunter_stop_distance_is_price_units` |
| `instrument_assumptions` | machine-readable units/session/warmup/timeframe block in `to_contract()` (S5-10) | contract consumers |

## 4. Broker contract spec (`application/live/symbol_context.py`)

| Field | Meaning | Flow |
|-------|---------|------|
| `point`, `digits` | tick size / decimals | `BrokerSpec.from_symbol_info(_info)` at first contact; `source="UNSET"` = unknown → legacy constants everywhere |
| `contract_size`, volume limits | per-pair risk math | decision executor / position management |
| consumers | `policy._qprice` + offsets (S5-1), `scalp_features.set_price_point` (S5-2), `SymbolContext.mark_tick` spread_pts, det-SMC per-pair rules, `domain/valuation` resolvers | — |

## 5. Session semantics (S5-11 — declared dual)

| Layer | Semantics | Consumer |
|-------|-----------|----------|
| `features/session_time.py` | dst-aware market-local (Europe/London, America/New_York, Asia/Tokyo via IANA) | feat_16..19 |
| `signals/deterministic_smc.py` | fixed-UTC Killzone windows | det-SMC entry gates |
| hunter `session_gate` | row-flag gate (`session_london`) | `_evaluate_one` |

## 6. Risk settings (report-only, mandate §5)

| Source | Value | Mandate | State |
|--------|-------|---------|-------|
| `configuration/mandate.py:104` `resolve_risk_mandate()` | 0.25%/trade, 1% daily, 5% weekly, 0.75% algo DD, 2x lev, 3 pos | — | EFFECTIVE authority |
| `configs/live.yaml:48` `risk_per_trade_pct` | 0.75 | 0.25 | **MISMATCH (looser)** — enforcement holds 0.25 via `risk/portfolio_guard.py` + `live_portfolio_authority.py`; reported, NOT changed |
| `configs/live.yaml:46` `max_concurrent_positions` | 2 | 3 | stricter-wins (2) |
| `MANDATE_DIVERGENCES` 30/instr · 10,000/day | 2 · 6 | 30 · 10,000 | stricter-wins (2/6) |
| Timezone / report | Africa/Dar_es_Salaam, 07:00 EAT | ✓ | cadence = R/E scope (frozen) |

## 7. Universe governance

| Knob | Location | Behavior | Pin |
|------|----------|----------|-----|
| `govern_universe()` | `application/live/scanner_integration.py:72` | dynamic broker catalogue, scope-filtered (`execution.enabled_symbols` at boot), writes back (D-34), injects policy symbol gate | `test_section4_context_isolation`, `test_multi_instrument_scanner` |
| Policy gate | `SignalPolicy(enabled_symbols=...)` | fail-closed `["XAUUSD"]` + `universe_source="unresolved_failsafe_default"` until boot injects | `test_policy_build_nt`, circle2 trace |
