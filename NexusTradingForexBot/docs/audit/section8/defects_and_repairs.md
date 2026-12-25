# SECTION 08 — RISK ENGINE AND ACCOUNT PROTECTION
## Defects, repairs and evidence register

Mandate under audit (owner table, master prompt §E / `configuration/mandate.py`
APPROVED_TABLE): risk/trade 0.25% · daily loss 1% · overall drawdown 5% ·
aggregate open risk 0.75% · effective leverage 2x · 3 simultaneous positions ·
30 entries/instrument/EAT day · 10,000 entries/EAT day (ceiling) · EAT day
(Africa/Dar_es_Salaam) · 07:00 EAT daily report. Standing §5 rule: inspect
effective runtime risk settings, REPORT mismatches with source, do NOT
silently change limits.

---

## CIRCLE 1 — SOURCE AND DESIGN AUDIT (2026-12-22)

### Files inspected (complete relevant source read)

| Path | What | Key loci |
|------|------|----------|
| `src/nexus_scalp/risk/risk_engine.py` | Central proposal→order gate | `__init__` :51-101, `get_clamped_position_size` :103, `calculate_position_size` :134, `_floor_to_step` :162, `calculate_dynamic_volume` :172-302, `evaluate_proposal` :378-865, `calculate_volume` :867, `_map_action_to_order_type` :889, `verify_margin_with_broker` :922, `verify_profit_with_broker` :979 |
| `src/nexus_scalp/risk/live_portfolio_authority.py` | Mandate admission authority (evidence→decision→reservations) | constants :32-45, `read_snapshot` :177-368, `_currency_graph` :370, `_convert` :385, `_stop_risk` :404 (broker-native), `_position_risk` :419, `_baseline_and_drawdown` :463, `evaluate_entry` :478, `_evaluate_entry_locked` :486-644, `reserve_entry` :645-681, `record_result` :683, `release_entry` :728, `reconcile` :739 |
| `src/nexus_scalp/risk/portfolio_guard.py` | PURE mandate gate | `EntryEvidence` :42-75 (full limit set), `evaluate_entry` :78-217 (fail-closed) |
| `src/nexus_scalp/risk/circuit_breakers.py` | Daily/weekly budgets + consecutive-loss cooldown + anchor persistence | `CircuitBreakerConfig` :55, `restore_anchors` :130-171 (identity-tagged), `update_equity` :191, `record_trade_result` :223, `evaluate` :260 |
| `src/nexus_scalp/risk/runtime_safety.py` | Persisted risk state, boot decision, hot-path circuit, account freshness, consecutive-loss freeze | `PersistedRiskState` :74, `resolve_boot_decision` :179 |
| `src/nexus_scalp/risk/time_policy.py` | `eat_day` (EAT calendar date, aware-ts required) | :12-19 |
| `src/nexus_scalp/risk/sizing_policy.py` | Research-only scalars (confidence/drawdown/regime) | consumers: `research/economics.py`, `research/metrics.py` ONLY |
| `src/nexus_scalp/risk/concurrency_policy.py` | Position-count policy + overlap metrics | **NO consumers** (dead module; tests only) |
| `src/nexus_scalp/domain/valuation.py` | Canonical broker money math | `price_delta_value`/`reward_value` WITH `currency_factor`; `required_margin_estimate`; `tick_value_is_consistent` |
| `src/nexus_scalp/domain/models.py` | `SymbolInfo` :71-92 (NO profit-currency field), `AccountInfo` :95-113 |
| `src/nexus_scalp/configuration/mandate.py` | Mandate resolution | `APPROVED_TABLE` :36-46, stricter-wins `resolve_risk_mandate` :104-165, documented divergences (10,000/30 table vs 6/2 YAML → effective 6/2) |
| `src/nexus_scalp/configuration/config.py` | `RiskConfig` :130-169 (defaults = `_MANDATE_EFFECTIVE`), `ExecutionConfig.require_local_authorization` :101 (default **False**) |
| `src/nexus_scalp/configuration/runtime_config.py` | Effective runtime snapshots | `RiskSnapshot` :98-119, `build_runtime_configuration` :861-1007, `_empty_values` :1010 (mandate defaults), `_apply_bootstrap` :1085 (copies YAML over defaults), `_cross_field_validate` :1143 (only rpt<=dd), `validate_field` risk rows :643 (bounds (0,100] only) |
| `src/nexus_scalp/database/fabric/durable_entry_counter.py` | SQLite entry ledger (WAL, BEGIN IMMEDIATE) | `counts` :85, `reserve_entry` :105-189 (idempotent, caps, restart-durable) |
| `src/nexus_scalp/application/live_engine.py` | Composition root | RiskEngine :1625-1633, authority install :1663-1686 (conditional on `require_local_authorization`), restore_anchors :5702 (EAT-aware `now` ✓), boot safety :5660-5725 |
| `src/nexus_scalp/application/live/decision_executor.py` | Dispatch consumers | `evaluate_proposal` :518/:772 (fail-closed None) |
| `src/nexus_scalp/execution/lifecycle/dispatch.py` | Mandate gate at submit | `_record_entry_risk_result` :87, `_final_entry_risk_check` :132-196 (fail-closed when installed; **allow when absent** = pinned legacy seam), `execute_order` :198-270 |
| `src/nexus_scalp/execution/order_manager.py` | Hook declarations :614-617 (used by dispatch.py lifecycle) |
| `configs/dar_quant_desk_mandate.yaml` | Owner mandate file (self-declared "runtime does NOT yet consume it"); risk block 0.25/1/5/0.75/2/3 + entries 6/2 + `minimum_lot_must_not_override_risk_limit: true` |
| `configs/live.yaml` | Bootstrap profile `risk:` :42-48 (DD 5.0, positions 2, **risk_per_trade_pct 0.75**) |
| `configs/base.yaml` | `risk:` :54-66 (DD 2.0, 0.25, positions 1 — stricter, owner sign-off comments) |

Consumers traced: live_engine → RiskEngine(config.risk) [sizing/geometry/broker
rules] AND live_engine → LivePortfolioRiskAuthority → portfolio_guard.evaluate_entry
[mandate admission: aggregate risk 0.75%, leverage 2x, positions 3, entry
counters, currency concentration] → injected into OrderManager hooks →
`execution/lifecycle/dispatch.py` `_final_entry_risk_check` at every
`execute_order` (approval/rejection auditable; broker submit only after
reservation) → `record_result` outcome persistence (failure = kill switch +
SAFE_MODE). Restart: `restore_anchors` (identity-tagged, fail-closed) +
DurableEntryCounter SQLite + `resolve_boot_decision` (DB uncertainty = closed).

### Findings (pre-change state)

**S08-1 (HIGH) — mandate admission gate unreachable under effective runtime
configuration.** `ExecutionConfig.require_local_authorization` defaults
**False** (`configuration/config.py:101`) and is absent from `configs/live.yaml`
and `configs/base.yaml` → `live_engine:1663` installs NO
`LivePortfolioRiskAuthority` → `order_manager.entry_risk_decider = None` →
`dispatch._final_entry_risk_check` returns True (the pinned legacy seam,
`test_no_provider_preserves_non_mandate_composition`) → the account-wide
mandate gate (aggregate open risk 0.75%, gross leverage 2x, 3 positions,
per-instrument/total EAT entry counters, currency concentration) and the
durable entry ledger/reservations NEVER RUN. The mandate file requires
`execution.require_local_authorization: true` and
`agent_governance.deterministic_risk_engine_has_veto: true`. Enabling the
default requires the owner-supplied 64-hex `authorization_mandate_digest`
(validator at config.py:110) — an owner-approval action per the mandate's
`require_user_approval_before_change`, so this is reported (per §5), NOT
silently flipped. Mitigation applied this circle: composition-level LOUD
warning + boot report so the mismatch is mechanical, not tribal knowledge.

**S08-2 (MEDIUM) — mandate-governed limits can be silently loosened by the
bootstrap/update path.** `RiskConfig`/`RiskSnapshot` defaults are
mandate-resolved (stricter-wins, `configuration/mandate.py`), but
`runtime_config._apply_bootstrap` copies `AppConfig.risk` values (loaded from
`configs/live.yaml`) over those defaults unconditionally, `validate_field`
bounds risk rows only to (0, 100], and `_cross_field_validate` checks only
`risk_per_trade_pct <= max_account_drawdown_pct`. Nothing compares against
`APPROVED_TABLE`, so `configs/live.yaml:48` **risk_per_trade_pct=0.75**
(effective boot value — engine_boot resolves user config → live.yaml → base.yaml)
is 3× LOOSER than the mandate 0.25% and no divergence is recorded.
REPAIR (report-only semantics per §5 — values NOT changed):
`build_runtime_configuration` now records LOUD, machine-readable
`mandate_divergences` (field, effective value, approved-table ceiling, source)
on every snapshot build + warning log; the effective value is left exactly as
configured (owner-governed).

**S08-3 (MEDIUM) — position sizing ignores profit-currency → account-currency
conversion.** `calculate_dynamic_volume` sizes with
`raw_lots = risk_usd / (sl_distance × contract_size)` and the impact loop
scores `reward_value(vol, contract, tp_dist)` with the default
`currency_factor=1.0` — both treat profit as account-currency. The repo's own
`domain/valuation.py` proves with real broker deals that instruments whose
profit currency ≠ account currency are wrong by 20-41% without the factor
(USDCAD/USDCHF evidence), and USDJPY/EURJPY-style JPY-profit contracts are
mispriced by the full FX rate (JPY under-risk → effectively untradeable;
CHF-quote over-risk → mandate breach direction). The mandate requires
"correct per-instrument contract size, tick size/value, profit currency,
account-currency conversion; never reuse Forex sizing assumptions blindly".
REPAIR: `SymbolInfo.currency_profit` (new optional field, adapters map it from
the broker spec) + explicit `currency_factor` parameter on the sizing/reward
law with the valuation doctrine: explicit factor wins; empty/equal profit
currency → 1.0 (byte-compatible legacy); differing profit currency with no
available factor → **fail closed** `PROFIT_CURRENCY_CONVERSION_UNAVAILABLE`
(mandate: `unknown_broker_risk_inputs: fail_closed`).

**S08-4 (LOW) — dead code.** `calculate_dynamic_volume` Step 7 computes
`max_margin_volume` with the classic formula then immediately overwrites it
with the canonical `required_margin_estimate` form (:250-261). The first
assignment is unreachable. REPAIR: delete the dead assignment (behavior
byte-identical).

**S08-5 (LOW) — unwired module.** `risk/concurrency_policy.py` has no
consumers in `src/` (only its own unit test). Research-era artifact; the live
position-count gate is `RiskConfig.max_concurrent_positions` +
`portfolio_guard`. Recorded; DO NOT wire without need.

**S08-6 (LOW, found by C3 stress) — malformed evidence crashed the pure
guard instead of denying.** `portfolio_guard.evaluate_entry` raised
`AttributeError` when `proposed_currency_exposure` (or a position's
`currency_exposure`) was None, and `TypeError` when `equity` was None
(`math.isfinite(None)` at :85; bare `e.equity > 0` at :164/:174/:218-220).
The guard collects reasons without early return, so the invalid-equity
reason never protected the later arithmetic. Mandate: "unknown broker risk
inputs must be rejected" — a crash is a rejection failure. **REPAIRED
(2026-12-23)**: exposure containers must be mappings (else
`currency_exposure_unknown`), equity checked None/type-safe at every use
(same `invalid_equity` reason). Verified by
`test_section8_stress.py::test_guard_boundary_spam_fail_closed` (300
adversarial evidence draws — no crash, deny-or-allow with reasons) and the
C1 missing-evidence pins (re-run green).

### Effective-limit report (mismatches with source; values NOT changed — §5)

| Control | Mandate | Effective runtime | Source | Verdict |
|---------|---------|-------------------|--------|---------|
| Risk per trade | 0.25% | **0.75%** | `configs/live.yaml:48` via bootstrap | **MISMATCH — LOOSER (3×)** reported (S08-2 machinery records it at runtime after repair) |
| Max daily loss | 1% | 1.0% | RiskSnapshot/mandate-resolved ✓ | match |
| Max overall drawdown | 5% | 5.0% (live.yaml:44)/2.0% (base.yaml stricter w/ owner sign-off) | stricter-wins | match-or-stricter |
| Aggregate open risk | 0.75% | 0.75% | mandate-resolved ✓ (gate live only when authority installed — S08-1) | value match; reachability reported |
| Effective leverage | 2x | 2.0 | mandate-resolved ✓ (same reachability caveat) | value match |
| Max positions | 3 | **2** (live.yaml:46)/3 (default) | stricter | STRICHER — reported |
| Entries/instrument/EAT day | 30 | **2** | `live_portfolio_authority.INSTRUMENT_ENTRY_LIMIT` + mandate-yaml 2 (stricter-wins recorded in `mandate.py`) | STRICHER — reported |
| Entries total/EAT day | 10,000 (ceiling) | **6** | `DAILY_ENTRY_LIMIT` + mandate-yaml 6 (stricter-wins recorded) | STRICHER — reported |
| EAT timezone | Africa/Dar_es_Salaam | Africa/Dar_es_Salaam | `risk_day_timezone` ✓ + `time_policy.eat_day` | match |
| Daily report 07:00 EAT | 07:00 | research mandate yaml `morning_report_eat: "07:00"` | §6 scope | recorded |
| min-lot must NOT override risk | true | `allow_min_lot_risk_override: True` (RiskConfig :161) — micro exception (<$50 equity) CAN raise to broker min | code default | **MISMATCH** reported (mandate yaml `minimum_lot_must_not_override_risk_limit: true`) |

### C1 decision (2026-12-22, updated)
CLOSED WITH REPAIRS. S08-2 (divergence recording), S08-3 (currency factor +
fail-closed), S08-4 (dead code) implemented, lint-clean and pinned in
`tests/unit/test_section8_risk_engine.py` (14 pins: mandate resolution +
recorded divergences; cross-asset sizing law FX/gold/index/crypto + JPY/CHF
factor + fail-closed; margin/min-lot boundaries; mandate-gate boundaries
0.75%/2x/3/0.25%/30/10,000; concurrent reservation caps; counters + EAT
breaker identity across restart; daily-loss + strict-baseline blocking).
S08-1 hardened mechanically (LOUD `[S08-MANDATE]` composition warning naming
uncovered invariants; enablement stays an owner action). S08-5 + all limit
mismatches REPORTED above (values unchanged). Regression over every changed
surface: 481+63 passed across 7 batches (risk core, domain, sizing,
concurrency, policy family, adapters, dispatch, decision consumers,
config/runtime) + 14 new pins; ruff clean. Clean-circle counter: 3/3
(circles run below).
