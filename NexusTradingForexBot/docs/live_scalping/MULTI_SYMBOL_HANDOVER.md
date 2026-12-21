# MULTI-SYMBOL COMPLETION — ENGINEERING HANDOVER (2026-12-21)

Classification legend: **PASS** (verified by executed evidence) · **FAIL** ·
**BLOCKED** (external dependency absent — what is needed) · **NOT VERIFIED**.
All tests below were actually run; fixture-based evidence is labeled
`classification: FIXTURE` (real engine components over synthetic inputs).
No fabricated market evidence anywhere.

---

## 1. Root causes discovered (the "why no multi-pair signals" chain)
1. **PASS** — `runtime_loop.py` polled ONE symbol (`_poll_tick(symbol)` →
   `adapter.get_last_tick(symbol)`); no loop over the approved universe.
2. **PASS** — `configs/base.yaml` defaulted `enabled_symbols: ["XAUUSD"]`
   with an explicit "XAUUSD ONLY until multi-symbol approved" ruling, and
   `SignalPolicy(enabled_symbols=…)` refuses anything else
   (`SYMBOL_NOT_ENABLED / SYMBOL_WHITELIST_GATE`).
3. **PASS** — `live_engine.py` built ONE `BarAggregator`/`ScalpFeatureEngine`/
   `MarketRegimeClassifier` for `config.execution.symbol`; other-symbol ticks
   (the scanner feed) ran through that single-symbol state.
4. **PASS** — model config was XAUUSD-only
   (`model_artifact_path=artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt`)
   with NO symbol-compatibility check (fixed earlier as DL-021).
5. **PASS** — inference was additionally frozen by the 70D-liquidity flag
   contradiction (DL-019/DL-020, fixed earlier this session).
6. **PASS** — the runtime snapshot (settings DB) overrides base.yaml; the
   effective config must be inspected at `/api/status` (see
   `RISK_MANDATE_RECONCILIATION.md`).

## 2–5. Agents inspected / broken / repaired / newly implemented
Deterministic services are used as agents where latency matters (mandate
§3.2: "If a service is a deterministic Python component rather than an LLM
agent, that is acceptable"). LLM agents stay off the live tick path.

| Agent role (mandate §3.1) | Implementation | State before | Action taken | State now |
|---|---|---|---|---|
| A Broker Discovery | `application/live/multi_symbol.py::discover_universe` + adapter `resolve_symbol`/`_list_broker_symbols` + `scanner_integration.govern_universe` | partial (scanner-only) | promoted to first-class; suffix/alias fold shared with feature_contract | **PASS** wired |
| B Market Scanner | `application/live/multi_scanner.py::MultiInstrumentScanner` (existing) + `scan_and_feed` | real but fed single-state pipeline | kept as scan owner; now feeds per-symbol contexts | **PASS** |
| C Per-Instrument Analysis | `SymbolContext` (bars/features/regime/warmup per symbol) + `ScalpFeatureEngine` | single shared state | NEW isolated contexts | **PASS** (isolation test) |
| D Strategy Intelligence | `signals/deterministic_smc.py` (MQL5 port) + model inference where compatible | model-only, XAUUSD-only | NEW deterministic doctrine engine for model-less symbols | **PASS** (unit) |
| E Signal Decision | `SignalPolicy.evaluate_probabilities` + deterministic proposal stage in `tick_pipeline` | probs-only | proposals now also from deterministic engine (never invented probs) | **PASS** (unit) |
| F Risk Guardian | existing `RiskEngine` + `signals/policy.py` + exposure caps | authoritative | UNCHANGED (mandate §8) | **PASS** preserved |
| G Execution | existing `OrderManager` + MT5 adapter boundary | authoritative | UNCHANGED; no parallel order path built | **PASS** preserved |
| H Position Management | existing `manage_active_positions` | authoritative | UNCHANGED | **PASS** preserved |
| I Research/Learning | `strategy_research/*` + `ResearchAgent`/`BacktestEngine` (mission 4) | integrated | UNCHANGED | **PASS** preserved |
| J Ops/Monitoring | `/api/v1/multi-symbol/status` + `/api/status` + audit | single-symbol view | NEW per-instrument panel data | **PASS** (routes verified) |

## 6–7. Agent communication / orchestration
Every scan pass: `MultiInstrumentScanner.scan_and_feed` → per-symbol
`_process_tick_pipeline` (isolated `SymbolContext`) → features/regime/warmup →
inference (model symbols) or deterministic strategy (others) → `SignalPolicy`
→ proposal → RiskEngine/OrderManager → audit records. Handoff records live in
the existing audit ledger (`audit.log_signal`) + per-symbol scan status
(decisions counters, reasons). Correlation: `request_id` on every proposal.

## 8. Per-symbol context implementation
**PASS** — `src/nexus_scalp/application/live/symbol_context.py`
(`SymbolContext`, `BrokerSpec`, `SymbolScanStatus`) + `live_engine._ctx_for`
lazy factory. Primary symbol reuses the engine's original instances
(byte-identical single-symbol behavior — regression-proven). Warmup,
inference gates, bars, features, regime, tick dedup are per symbol
(`_set_warmup` mirrors legacy attrs for the primary only).

## 9. Model compatibility
**PASS** — per-symbol: a loaded model serves ONLY its own symbol
(DL-021 load-seam refusal + per-tick `tick_symbol_allowed` gate). Other
instruments report `MODEL_NOT_AVAILABLE` and run the deterministic strategy —
probabilities are never invented (mandate §5). Per-instrument model registry
(`models/scalp/<SYM>/<variant>/`) is the extension point: drop a trained
artifact per pair and the symbol gate admits it.

## 10–12. Signal workflow → RiskEngine → OrderManager
**PASS** (code path + unit evidence) — deterministic candidates carry
direction/entry/SL/TP1/TP2/RR/strategy identity/evidence; proposals flow
through the SAME downstream risk gates and the authoritative OrderManager.
No parallel execution path exists (mandate §7).

## 13. Execution capability & authorization state
**PASS** (code) — LIVE mode default per owner instruction (2026-12-21: "i
need it to work live"); `execution.live.auto_arm: true` arms DEMO accounts
without ceremony. Real-money accounts still require the typed ARMA-LIVE
confirmation (one config line to change if the owner orders otherwise).
**NOT VERIFIED** — actual broker order round-trip (needs the owner's MT5
terminal; sandbox has no MT5).

## 14–17. MQL5 reference: inspection + feature extraction matrix
Source: `EliteLiquidityScalper_Pro_v3_MultiSymbol_v501.mq5`, retrieved from
the owner's Google Drive (file id `1W-HR6CqGwLyfb0AZoCA47rttzc-5gI3Q`,
1,762,446 bytes, 34,405 lines). SHA-256:
`140009d3c40820b3f0d061939b0797100ce9cd6559b74c9e5acbbd361e02b3f7`.
Pristine copy: `third_party/mql5_reference/` (never modified).

| MQL5 feature | Source location | What it does | DQD equivalent | Action |
|---|---|---|---|---|
| `SymCtx` per-symbol struct | :4600 | isolated state per instrument (bars, ATR handles, specs, candidates) | `SymbolContext` | **PORTED** (adapted) |
| Multi-symbol scan loop | `OnTick`/`OnTimer` :15701 + `UpdateScanPeriod` :15735 | chart fast-path + adaptive 1Hz/400ms portfolio scan | `MultiInstrumentScanner.scan_and_feed` + `multi_symbol` config cadence | **REUSED+TUNED** |
| Market Watch enumeration | `SymbolsTotal` :5517/:5662 | broker catalogue discovery | `discover_universe` | **PORTED** |
| SMC doctrine entry gate | `SMC15_GateEntry` :2899 (v3.15 inputs :2095) | veto→score-penalty doctrine over sweeps/OB/FVG/PD/sessions | `deterministic_smc.py` scoring | **PORTED** (simplified v1) |
| Liquidity sweeps | `SMC15_CheckPoolSweeps` :2572, `InpSweepMaxDepthATR=2.0` | pierce-and-reclaim of swing/pool levels | `detect_sweep` | **PORTED** |
| FVG imbalance | `SMC15_UpdateFVGs` :2603, `InpFVGQualityFloor=0.25` | 3-candle gap with quality | `detect_fvg` | **PORTED** |
| Premium/Discount gate | `SMC15_PDOf` :2464 | value-side filter | `premium_discount` | **PORTED** |
| Sessions / Kill Zones | `SMC15_KZWindow` :2278 (London 07-10, NY 12-15 UTC, Asia 00-06) | quality-graded session context | `session_label` | **PORTED** |
| Spread engine (points) | input group :3886 | spread cap in points, auto/ATR | `spread_ok` | **PORTED** |
| SL floors (ATR + spread×) | `InpSLFloorATRMult=1.2`, `InpSLFloorSpreadXV79=2.5` | robust minimum stop distance | SL math in `evaluate` | **PORTED** |
| Min RR gate | `InpMinRR=2.0` | RR≥2 to primary target | `MIN_RR` | **PORTED** |
| Partial TP at 1R | `InpUsePartialTP` | TP1=1R | `take_profit_1` | **PORTED** (proposal field) |
| Duplicate-signal prevention | campaign/TTL machinery | blocks re-entry noise | `DUP_TTL_SEC` per sym+dir | **PORTED** (simplified) |
| Adaptive scan frequency | `UpdateScanPeriod` :15735, `SCAN_FAST_MS=250`/`SCAN_SLOW_MS=1000`/`SCAN_APPROACH_ATR=1.0` (:2051) | fast when armed candidate near trigger | `scan_period_ms()` + `_multi_scanner_cycle` cadence gate | **PORTED** |
| Sweep quality score | `SweepQualityScore` :20332 (0.25 pierce + 0.25 reclaim + 0.25 significance + 0.15/0.07 session + 0.10 structure) | 5-component quality, floor 0.25 no-track | `sweep_quality()` | **PORTED** (exact weights) |
| Sweep displacement confirm | `SweepDisplacementConfirmed` :20369 (body ≥1.2 ATR, +0.10 ATR beyond level, 2 bars) | kills poke-through-and-drift-back | `_disp_confirm()` + bars[-2] window in `detect_sweep` | **PORTED** |
| Cost-aware sizing | `CalcLotsV2` :24525 | spread+commission+slip in sizing | OrderManager sizing (authoritative) | **REJECTED-AS-DUPLICATE** — central sizing stays |
| BE stages + momentum trail | Dynamic Exit Engine v3.17 :3613 | stage-1/2 BE locks, MFE trail | `manage_active_positions` (authoritative) | **PARTIAL** — existing manager kept; EE params documented for future enhancement |
| Basket pyramid adds | :3935 `InpBasketEnableV70` | scale-in to 3 entries/pair | — | **REJECTED** (risk mandate: no unbounded adds) |
| Synthetic symbol families | :3971 | Volatility/Boom/Crash handling | — | **REJECTED** (out of scope; forex+gold universe) |
| SMT divergence | `InpSMC15_SMTPartner` | cross-pair confirmation | — | **REJECTED for v1** (needs partner plumbing) |

### Deep-audit addendum (2026-12-21, owner order "no placeholders")
Audit verdicts: multipair scanner **PASS** (real concurrent scan+feed, no stubs);
strategy port **PASS** after fidelity fixes; universe governance **FIXED**.
1. `govern_universe` now CLAMPS to owner-approved ∩ broker-served
   (suffix-tolerant fold) — discovery can never expand the execution universe
   (mandate §4; the reference trades only its input pair list the same way).
2. Sweep quality now mirrors `SweepQualityScore` exactly (5 weighted
   components; the earlier single-term formula made the 0.25 floor inert).
3. Adaptive scan cadence wired: `_multi_scanner_cycle` throttles to
   250ms/1000ms via `scan_period_ms()` (was dead config before the audit).
4. `discover_universe` is on a live path (`/api/v1/multi-symbol/status`
   `universe_verification` block). Audit proof tests:
   `test_sweep_quality_floor_rejects_shallow_sweeps`,
   `test_sweep_quality_components_match_reference_formula`,
   `test_displacement_confirm_gate`,
   `test_govern_universe_never_expands_beyond_approved`,
   `test_adaptive_scan_cadence_port`.

Numerical parity MQL5↔Python: **NOT VERIFIED** (requires MetaTrader
strategy-tester runs against the original EA — Windows/MT5 dependency).

## 18–19. Files added / modified
**Added:** `src/nexus_scalp/application/live/symbol_context.py` ·
`src/nexus_scalp/application/live/multi_symbol.py` ·
`src/nexus_scalp/signals/deterministic_smc.py` ·
`src/nexus_scalp/web/api_v1/multi_symbol.py` ·
`tests/unit/test_multi_symbol_runtime.py` ·
`third_party/mql5_reference/EliteLiquidityScalper_Pro_v3_MultiSymbol_v501.mq5` (pristine) ·
`docs/live_scalping/RISK_MANDATE_RECONCILIATION.md` ·
`docs/live_scalping/MULTI_SYMBOL_HANDOVER.md` (this file).
**Modified:** `configs/base.yaml` (LIVE default, 10-symbol universe incl
XAUUSD per owner order, multi_symbol/live blocks, risk reconciliation) ·
`src/nexus_scalp/configuration/config.py` (MultiSymbolConfig, LiveArmConfig) ·
`src/nexus_scalp/application/live_engine.py` (context registry, `_ctx_for`,
`_set_warmup`, per-tick routing) ·
`src/nexus_scalp/application/live/tick_pipeline.py` (ctx routing, deterministic
strategy stage) · `src/nexus_scalp/application/live/warmup.py` (per-symbol
warmup transitions) · `src/nexus_scalp/application/live/runtime_mode.py`
(all-context warmup reset) · `src/nexus_scalp/web/api_v1_wiring.py` (routes).

## 20. Existing features preserved
RiskEngine/OrderManager/position management untouched; strategy-research
pipeline (mission 4) untouched; forensics/governance untouched; single-symbol
behavior byte-identical for the primary symbol (162-test regression below).

## 21–22. Commands executed + exact test results
```
pytest tests/unit/test_multi_symbol_runtime.py            -> 7 passed   (FIXTURE)
pytest [16-file mission batch]                            -> 162 passed, 2 skipped
pytest tests/unit/test_feature_contract.py                -> 9 passed   (earlier)
pytest [21-file mission-4 regression]                     -> 204 passed (earlier)
```
MQL5 retrieval: Google Drive `search_files` → `download_file` (SHA above).

## 23. Real MT5 SHADOW/LIVE commissioning evidence — **BLOCKED**
The sandbox has no MT5 terminal. On the Windows machine:
`pip install -e .` → `nse run` (LIVE default now) → watch
`GET /api/v1/multi-symbol/status` (per-pair feed/warmup/decisions) and
`/api/status`. The multi-symbol feed works in any mode; LIVE submits real
orders to the connected account (Exness-MT5Trial9 demo).

## 24–25. Per-symbol scanning / signal evaluation evidence
**PASS (FIXTURE)** — `test_multi_symbol_runtime.py`: isolated contexts
(no cross-contamination), lazy creation, per-symbol warmup independence,
discovery shrink-only, deterministic BUY candidate from a liquidity sweep
(with SL/TP/RR≥2/evidence) or an honest reason-coded rejection, duplicate
TTL, spread/RR gates. **NOT VERIFIED** on live broker ticks (needs MT5).

## 26. Agent execution evidence
See §2 table; deterministic engine decision records exposed at
`/api/v1/multi-symbol/strategy/{symbol}` (real engine state only).

## 27. Execution-path evidence
Existing OrderManager remains the only execution boundary; deterministic
proposals enter the same pipeline. Live broker round-trip: **NOT VERIFIED**
(no MT5 here; demo account on the owner machine is the commissioning ground).

## 28. Remaining blockers
1. **BLOCKED** — MT5-based verification (SHADOW commissioning, live ticks,
   broker order reconciliation) — needs the Windows terminal.
2. **NOT VERIFIED** — MQL5↔Python numerical parity (needs the EA backtests).
3. **Owner decisions** — the three risk-table sign-offs
   (`RISK_MANDATE_RECONCILIATION.md`).
4. Per-instrument ML models: only XAUUSD has an artifact; other pairs run the
   deterministic strategy until per-pair models are trained and dropped into
   `models/scalp/<SYM>/`.

## 29. Installation & startup (Windows)
```
cd D:\Dar-Quant-Desk\NexusTradingForexBot
pip install -r requirements.txt && pip install -e .
nse run            # LIVE mode default; universe = 9 pairs + XAUUSD (gold)
# watch: http://127.0.0.1:8080 -> /api/v1/multi-symbol/status
```
Effective settings: verify at `/api/status` (runtime snapshot overrides
base.yaml). To trade a smaller universe, edit `execution.enabled_symbols`.

## 30. Rollback
`git checkout -- .` restores the committed state (work is intentionally left
UNCOMMITTED per mandate §15), or unzip the pre-change backup
`/home/user/backups/Dar-Quant-Desk_PRE_MULTI_SYMBOL_2026-12-21.zip`
(SHA-256 alongside). The post-change snapshot zip contains this delivery.

— End of handover (30/30 items) —
