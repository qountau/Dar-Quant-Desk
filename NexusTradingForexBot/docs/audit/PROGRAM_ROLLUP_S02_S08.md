# PROGRAM ROLL-UP — Sections 02–08
## Consolidated defect & limit roll-up with owner-decision handover
Compiled 2026-12-23 · evidence sources: `docs/audit/section2..8/defects_and_repairs.md`
(+ `docs/audit/section8/c1_closure_log.md`, `section4/5` circle traces). Nothing in
this document upgrades any evidence grade (§6 of the roll-up order): every
internal test success keeps its OFFLINE/INTERNAL label; every BLOCKED item
stays BLOCKED.

---

# 1. OWNER-DECISION HANDOVER (read first)

Nothing below was changed, enabled, or approved by the agent. Every item needs
an explicit owner ruling. The agent will not generate, modify, or approve any
authorization digest; will not enable live trading or execution permissions;
will not weaken safeguards; will not change the approved risk mandate.

## D-O1 — S08-1: enable the account-wide mandate gate (`authorization_mandate_digest`) — **HIGH**
**Decision required (exact form):**
1. Decide whether the live composition must install `LivePortfolioRiskAuthority`
   (the account-wide gate: aggregate open risk 0.75%, gross leverage 2×,
   3 positions, EAT entry counters 2/instr + 6/day, currency concentration,
   durable entry reservations).
2. If YES, set `execution.require_local_authorization: true` **and supply your
   own 64-hex `authorization_mandate_digest`** through the owner-approval
   channel — the validator at `src/nexus_scalp/configuration/config.py:110`
   (`require_user_approval_before_change`) requires the digest whenever the
   flag is on. The digest is the owner's cryptographic acknowledgment binding
   the enforcement to their approval; the agent must NOT mint it.
3. If NO, the gate stays unreachable; every account-wide mandate invariant
   remains unenforced on the live path (see D-O2 for the consequence).

**Current state:** `require_local_authorization` defaults **False**
(`config.py:101`) and is absent from `configs/live.yaml` / `base.yaml` →
`live_engine.py:1663-1686` installs `live_portfolio_authority=None` →
`dispatch._final_entry_risk_check` fail-opens on its pinned legacy seam
(`test_dispatch_risk_gate.py::test_no_provider_preserves_non_mandate_composition`).
Mechanical hardening already in place: a LOUD `[S08-MANDATE]` composition
warning names every uncovered invariant; `runtime_config.mandate_divergences`
records limit mismatches machine-readably at every boot.
**Affected files:** `configuration/config.py:101,110`, `configs/live.yaml`,
`configs/base.yaml`, `application/live_engine.py:1663-1686`,
`execution/lifecycle/dispatch.py:130-188`.
**Evidence:** `docs/audit/section8/defects_and_repairs.md` §S08-1;
`tests/unit/test_section8_risk_engine.py` (mandate-resolution pins),
`tests/unit/test_section8_risk_integration.py` (full gate lifecycle works
once installed — 11/11 on the real authority).
**Grade: PARTIALLY VERIFIED (internal).** Real-terminal behavior BLOCKED.

## D-O2 — 0.75% risk-per-trade divergence (live.yaml:48) — **HIGH**
The approved value is **0.25%/trade** (owner table, master prompt §E =
`configuration/mandate.py::APPROVED_TABLE`). The effective boot value is
**0.75%** — 3× LOOSER.

| Layer | Value | Exact source | Enforcement evidence |
|-------|-------|--------------|----------------------|
| Owner approved | 0.25% | `mandate.py:36-46` APPROVED_TABLE; configs/dar_quant_desk_mandate.yaml | stricter-wins resolver (`mandate.py:104`) |
| Effective boot config | **0.75%** | `configs/live.yaml:48` via `cli/engine_boot.py:89` → `runtime_config._apply_bootstrap` | `mandate_divergences` records `risk_per_trade_pct: effective=0.75 approved_table=0.25 [LOOSER_THAN_MANDATE] (source=...)` at every build (S08-2 machinery) |
| Sizing engine (order sizing) | **0.75%** | `risk_engine.calculate_dynamic_volume(risk_pct=config.risk.risk_per_trade_pct)` | probe-verified: gold recipe sized at 0.25% config → 0.07 lots; a 0.75% config sizes 3× (both pinned in `test_section8_risk_engine.py`) |
| Mandate gate (pre-submit) | 0.25% | `portfolio_guard.py:57,125` + `live_portfolio_authority.py` const `RISK_PER_TRADE_PCT` | pinned (`test_portfolio_guard.py`, `test_section8_risk_integration.py`) — **but the gate is UNREACHABLE today (D-O1)** |

**Net:** under the current default composition the trader can size to
0.75%/trade; the 0.25% cap only exists behind the unreachable gate.
**Decision required (pick one):**
- (a) **Recommended:** align `configs/live.yaml:48` to 0.25 (a config repair to
  the approved table — the mandate itself is unchanged), or
- (b) ratify 0.75% as the new approved value via the owner-approval channel
  (this AMENDS the mandate and must be owner-signed), or
- (c) leave as-is with the runtime `mandate_divergences` record standing as
  the §5 report (no change).
The agent changes nothing without this ruling (§5: never silently change
limits).

## D-O3 — min-lot vs risk-limit override — **MEDIUM**
Mandate (`dar_quant_desk_mandate.yaml`): `minimum_lot_must_not_override_risk_limit: true`.
Effective default: `RiskConfig.allow_min_lot_risk_override: True`
(`configuration/config.py:161`) — the micro exception (equity < $50) can raise
a sized volume to the broker minimum, i.e. risk exceeds the computed budget.
**Decision:** set the default False (tighten to mandate; micro accounts then
reject instead of min-lotting) or ratify the exception. Agent-side the
compliance path is already pinned: with the flag False, min lot NEVER
overrides (`test_section8_risk_integration.py::test_min_lot_never_overrides_risk_limit_when_disabled`).
**Files:** `configuration/config.py:161`, `risk/risk_engine.py`
(MICRO_ACCOUNT_MIN_LOT_EXCEPTION), register §S08 table.

## D-O4 — repair template `mode: "LIVE"` contradiction (Section 1 pre-existing) — **MEDIUM**
`test_healthfix_config_bootstrap.py::test_first_run_creates_loadable_config`
expects "must never default to LIVE"; the repair template (owner instruction
2026-12-21, commit `a55ede6`) is `mode: "LIVE"`. Proven pre-existing at the
pristine baseline `d683a78`. **Decision:** which rule wins (template change or
test change). Neither was touched.
**Evidence:** `docs/audit/section1/defects_and_repairs.md` §Pre-existing.

## D-O5 — entry caps ratification (30/10,000 vs 6/2) — **LOW**
Owner table: 30/instrument/EAT-day, 10,000/EAT-day (the prompt calls 10,000 a
CEILING, not a target). `configs/dar_quant_desk_mandate.yaml`: 2/instrument,
6/day. Stricter-wins currently ENFORCES 2/6 and RECORDS the divergence in
both `mandate.py` and `runtime_config.mandate_divergences` (never silent).
**Decision:** ratify one set (nothing blocked; the strictest is enforced today).

## D-O6 — external verification sessions (BLOCKED items) — **standing**
No MT5 terminal/broker account exists in this environment. Everything
requiring a real terminal stays **BLOCKED** and is never presented as broker
proof: S02 connectivity/adapter behavior (`DirectMT5Adapter.connect()` honestly
returns False), S04/S05 live-feed runtime parity, S07 live runtime, S08 live
authority/adapter paths, the 07:00 EAT report cadence (R/E future scope).
**Owner action:** run the labeled verification procedures on a Windows + MT5
environment and return the artifacts; until then grades stand.

---

# 2. Program status & evidence grades (preserved verbatim)

| Section | Scope | Status | Grade | Register |
|---------|-------|--------|-------|----------|
| 00 | Architecture/component/dependency map + test baseline | COMPLETE (`32c950d`) | INTERNAL | `section0/` |
| 01 | Configuration system | COMPLETE (`c214c77`) | INTERNAL (+1 owner ruling D-O4) | `section1/defects_and_repairs.md` |
| 02 | MT5 connection/adapter/broker discovery | COMPLETE 3/3 | PARTIALLY VERIFIED — external connectivity **BLOCKED** | `section2/defects_and_repairs.md` |
| 03 | Universe discovery/scheduling/state machine | COMPLETE 3/3 | PARTIALLY VERIFIED — live-feed behavior **BLOCKED** | `section3/defects_and_repairs.md` |
| 04 | Per-instrument execution pipeline | COMPLETE 3/3 | PARTIALLY VERIFIED — live-feed behavior **BLOCKED** | `section4/defects_and_repairs.md` |
| 05 | Policy/features/sizing scalars | COMPLETE 3/3 | PARTIALLY VERIFIED | `section5/defects_and_repairs.md` |
| 06 | Model registry/loading/inference/calibration/governance | **C1 COMPLETE (S6-1..6 repaired, 14 pins); C2/C3 in progress** | PARTIALLY VERIFIED (C1 only) | `section6/defects_and_repairs.md` |
| 07 | Signal pipeline | COMPLETE 3/3 | PARTIALLY VERIFIED (its own label) | `section7/defects_and_repairs.md` |
| 08 | Risk engine & account protection | COMPLETE 3 circles (C1+C2+C3 = 9/9) | PARTIALLY VERIFIED — live authority on real terminals **BLOCKED** | `section8/defects_and_repairs.md` + `c1_closure_log.md` |

Standing: SHADOW/READ_ONLY (`live_arming_enabled=false`); no commits S02–S08
(HEAD `c214c77`); zero live orders.

# 3. Consolidated defect ledger (all findings, grades preserved)

Status vocabulary: REPAIRED (code changed + pinned) · DECLARED/REGISTERED
(deliberate, documented) · REPORTED (needs owner) · BLOCKED (needs external).
**No finding below is upgraded by internal tests.**

## Sections 01–02
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S1-D1..D7 | H→L | REPAIRED | universe scope/provenance/mandate-resolver/env-precedence/empty-scope restart | theme A, G |
| S1-Pre1 | MED | **REPORTED (D-O4)** | repair template `mode: LIVE` vs never-default-LIVE test | owner queue |
| S1-Pre2 | LOW | REGISTERED | `_specs_dict` treats `trade_mode=0` as OK | future audit |
| S2-D1 | HIGH | REPAIRED | raw-vs-broker-spelling asymmetry in tick history + calc snapshots | theme D |
| S2-D2 | MED | REPAIRED | `_resolved_symbol` cache pinned failures forever | theme D |
| S2-D3 | HIGH | REPAIRED | catalogue/resolve missing on non-native transports (port contract) | theme D |
| S2-D4 | MED | REPAIRED | spec snapshot whitelist omitted visibility/margin/session fields | theme C |
| S2-D5 | MED-LOW | REPAIRED | remote gateway hard-key payload parsing | |
| S2-D6 | LOW | REGISTERED | MCP transport never constructed (read-only boundary, deliberate) | |
| S2-D7 | LOW | REGISTERED | legacy `get_symbol_info` 11-field mapper boundary (typed snapshot authoritative) | theme C |

## Section 03 (E1–E14)
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| E1 | HIGH | REPAIRED | catalogue discovered once at boot; no refresh/retirement | theme D, G |
| E2 | HIGH | REPAIRED | no per-instrument state machine | theme D |
| E3 | MED-HIGH | REPAIRED | spread/freshness gates XAU/FX-only (hidden class bias) | theme D |
| E4 | MED-HIGH | REPAIRED | remote fetches block the event loop | |
| E5 | MED | REPAIRED | dashboard universe verification broken 3 ways | |
| E6 | MED | REPAIRED | dashboard double-counts canonical + broker spelling | theme D |
| E7 | MED | REPAIRED | `/api/v1/market/symbols` shows primary only | |
| E8 | MED | REPAIRED | history-seeding iterates operator scope not universe | |
| E9 | LOW-MED | REPAIRED | agents-stack scanner hardcoded 7-pair watchlist | theme D |
| E10 | LOW | REPAIRED | dead `max_symbols_per_pass` knob | |
| E11 | LOW | REPAIRED | dead approved-universe constants | |
| E12 | LOW-MED | REPAIRED | budget rotation cursor invalid across passes (starvation) | |
| E13 | LOW-MED | REPAIRED | `refresh_catalog` never re-admitted RETIRED reappearances | |
| E14 | MED-HIGH | REPAIRED | inverted/NaN quotes passed the spread gate as `execution_ready` | theme B-adjacent |

## Section 04 (S4-1..12)
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S4-1 | HIGH | REPAIRED | boot contexts kept canonical symbols; broker-spelled ticks failed the bar guard | theme D |
| S4-2 | HIGH | REPAIRED | LiquidityGovernor engine-global (cross-symbol contamination) | theme E |
| S4-3 | MED-HIGH | REPAIRED | `_last_regime_state` engine-global | theme E |
| S4-4 | MED-HIGH | REPAIRED | `_rolling_feature_records` shared buffer, no symbol | theme E |
| S4-5 | MED | REPAIRED | warmup used PRIMARY instances directly | theme E |
| S4-6 | MED | REPAIRED | `_make_tick` plain dict (TickData imports dead) | |
| S4-7 | MED | REPAIRED | `BarAggregator.reseed` lacked symbol-identity guard | theme D |
| S4-8 | MED | REPAIRED | web simulation ran pipeline off-loop | |
| S4-9 | MED | REPAIRED | `feed_status`/`tick_age_sec` dead observability | |
| S4-10 | MED | REPAIRED | scanner-fed ticks bypassed FeedEpochTracker | theme G |
| S4-11 | LOW-MED | REPAIRED | trailing partial bucket marked complete | |
| S4-12 | LOW | REPAIRED | warmup-readiness logs read engine-level state | theme E |

## Section 05 (S5-1..12)
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S5-1 | HIGH | REPAIRED | policy SL/TP/offset/spread used gold-scale price law | theme C |
| S5-2 | MED | REPAIRED | feature unit floors gold-scale | theme C |
| S5-3 | MED | REPAIRED | `EntryDecision.risk_fraction` 2× mandate | theme B |
| S5-4 | MED | REPAIRED | hunter stop distance unit mix-up | theme C |
| S5-5 | LOW | DECLARED+PINNED | feat_38/39 exact negated pair under distinct names | |
| S5-6 | LOW | DECLARED | `cross_asset_z_score` is univariate (misnomer) | |
| S5-7 | LOW | REPAIRED (docs) | `feat_ob_valid_bos` docs binary, emits trinary | |
| S5-8 | LOW | DECLARED | auxiliary feature fields unconsumed | |
| S5-9 | LOW | REPAIRED (static contract test) | RR_BELOW_FLOOR gate tautological | theme F |
| S5-10 | LOW | REPAIRED | hunter strategies lacked instrument/asset-class declarations | theme C |
| S5-11 | LOW | DECLARED | dual session semantics (flags vs gates) | theme F |
| S5-12 | LOW | DECLARED+PINNED | sweep tie-break resolves to BUY on mixed sign | |

## Section 06 (S6-1..6) — C1 complete
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S6-1 | LOW | REPAIRED | `model_status` observability never written | |
| S6-2 | MED | REPAIRED | policy temperature calibration unbound to serving model, never invalidated | theme H |
| S6-3 | LOW | REPAIRED | collapse recovery destroyed the collapsed artifact's bytes | |
| S6-4 | MED | REPAIRED | serving metadata declared no symbol/asset-class/timeframe | theme C |
| S6-5 | MED | REPAIRED | champion supersession inert on pooled (PG) providers | |
| S6-6 | MED | REPAIRED | collapse recovery died on NameError (extraction regression) | |

## Section 07 (S7-1..5)
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S7-1 | MED | REPAIRED | policy symbol whitelist exact-match while stack folds | theme D |
| S7-2 | LOW | REPAIRED | det-SMC evidence assignment always raised, swallowed | |
| S7-3 | MED | REPAIRED (additive) | signal schema missing mandated identity/context fields | |
| S7-4 | LOW | **REGISTERED** | RuleMatrix risk stage = production-unwired duplicate, limits unreconciled | theme F |
| S7-5 | MED | REPAIRED (C3-found) | det candidate boundary crash | |

## Section 08 (S08-1..6)
| ID | Sev | Status | One-line | Cross-ref |
|----|-----|--------|----------|-----------|
| S08-1 | HIGH | **REPORTED + HARDENED (D-O1)** | mandate gate unreachable in default composition | theme A |
| S08-2 | MED | REPAIRED (recording) + **value REPORTED (D-O2)** | bootstrap silently loosens mandate limits | theme B |
| S08-3 | MED | REPAIRED | sizing/reward ignored profit→account currency | theme C |
| S08-4 | LOW | REPAIRED | dead `max_margin_volume` assignment | |
| S08-5 | LOW | REGISTERED | `concurrency_policy.py` unwired (deliberate) | theme F |
| S08-6 | LOW | REPAIRED (C3-found) | malformed evidence crashed the pure guard instead of denying | |

# 4. Risk-limit master table (approved vs effective vs enforcement)

Sources: owner table (master prompt §E) = `mandate.py::APPROVED_TABLE`;
`configs/dar_quant_desk_mandate.yaml`; `configs/live.yaml`; `configs/base.yaml`.
Every row below is ALSO recorded machine-readably at runtime in
`RuntimeConfiguration.mandate_divergences` (S08-2) — the boot log line
`runtime_config.MANDATE_DIVERGENCES …` is the audit channel.

| Limit | Owner approved | Effective runtime | Exact source | Enforcement evidence | Verdict |
|-------|---------------|-------------------|--------------|----------------------|---------|
| Risk per trade | 0.25% | **0.75%** | `configs/live.yaml:48` (bootstrap `runtime_config._apply_bootstrap`) | sizing engine sizes at 0.75% (probe); gate would cap 0.25% but is unreachable (S08-1); `mandate_divergences` records LOOSER 3× | **MISMATCH — D-O2** |
| Daily loss budget | 1% | 1.0% | mandate-resolved (`mandate.py` stricter-wins) | breakers `test_section8_risk_engine.py::test_daily_loss_budget_blocks_new_entries_at_mandate_limit` | match |
| Overall drawdown | 5% | 5.0% (`live.yaml:44`) / 2.0% (`base.yaml`, stricter, owner sign-off) | stricter-wins | same suite, drawdown gate | match-or-stricter |
| Aggregate open risk | 0.75% | 0.75% (value) | mandate-resolved; `portfolio_guard` const | gate pinned — **enforcement unreachable (S08-1)** | value match; reachability REPORTED (D-O1) |
| Gross effective leverage | 2× | 2.0 | mandate-resolved | C2/C3 integration pins (2.1×→deny) | value match; reachability REPORTED |
| Max positions | 3 | 2 (`live.yaml:46`) / 3 default | stricter | C1 boundary pins | stricter — reported |
| Entries/instrument/EAT day | 30 | 2 | mandate-yaml 6/2 strict-wins (`mandate.py` recorded) | DurableEntryCounter + C2/C3 caps pins | stricter — D-O5 ratify |
| Entries total/EAT day | 10,000 (ceiling) | 6 | same | `test_counter_daily_cap_under_thread_storm` (exactly 6, never more) | stricter — D-O5 ratify |
| Min lot vs risk limit | must NOT override | `allow_min_lot_risk_override=True` | `config.py:161` | compliance path pinned when flag False | **MISMATCH — D-O3** |
| EAT day timezone | Africa/Dar_es_Salaam | Africa/Dar_es_Salaam | `risk_day_timezone` + `time_policy.eat_day` | breaker day-identity pins | match |
| 07:00 EAT daily report | 07:00 | research yaml `morning_report_eat: "07:00"` | §6/R-E future scope | — | **NOT VERIFIED** (future scope) |

# 5. Cross-section themes (integration gaps, duplication, inconsistency)

- **Theme A — Unreachable central enforcement.** The single central Risk
  Engine + mandate gate are complete and pinned (S08) but the composition
  never installs the authority (S08-1). All account-wide invariants (and the
  0.25% gate cap of D-O2) hang on D-O1. **Highest-leverage owner decision.**
- **Theme B — Config-vs-mandate drift.** `live.yaml` bootstrap can silently
  loosen approved limits (S08-2, S5-3 risk_fraction 2×). Repair landed as
  runtime recording; VALUES await D-O2/D-O3.
- **Theme C — Unit/contract correctness doctrine.** The valuation law
  (`domain/valuation.py`, real-deal proof: 20–41% error without currency
  factor) had been violated at three layers: policy price laws (S5-1/2/4),
  sizing/reward math (S08-3), spec snapshot completeness (S2-D4/S6-4).
  All three now repaired and pinned against the same doctrine — future
  changes must route through `domain/valuation.py`, never re-derive.
- **Theme D — Full-broker-universe mandate (§4) was violated layer-by-layer.**
  S2-D1/D3 (spelling + transport catalogue), S3-E1/E2/E3/E9 (discovery/state/
  class gates/watchlist), S4-S4-1/S4-7 (ctx symbols + reseed), S7-1
  (whitelist folding), S08-3 adapters. Each layer is repaired; the
  cross-layer invariant ("no static list, no XAUUSD-only gate, broker
  spelling first-class") now has pins in five suites.
- **Theme E — Engine-global contamination.** S4-2/3/4/5/12 (liquidity, regime,
  features, warmup, logs). Repaired to per-context state; any new shared
  state must be per-`SymbolContext`.
- **Theme F — Duplicated controls.** S7-4 RuleMatrix risk stage (unwired
  duplicate with UNRECONCILED limits), S5-9 tautological gate, S5-11 dual
  session semantics, S08-5 `concurrency_policy.py` unwired, two
  `ModelRegistry` classes (documented stance). All REGISTERED as deliberate;
  the danger is drift from the central Risk Engine — any future wiring of
  S7-4/S08-5 must delegate to `RiskEngine`/`mandate.py`, never carry its own
  limits.
- **Theme G — Restart/persistence survival.** S1-D7 (empty-scope rehydrate),
  S4-10 (reconnect replay), S08 durable counter + breaker anchors + open
  reservations. End-to-end restart behavior now pinned only within S08's
  scope; a cross-feature restart drill (config rehydrate + risk anchors +
  model registry + warmup together) does not yet exist — candidate C2 work.
- **Theme H — Model-side identity binding.** S6-2 (policy calibration unbound
  to serving model) mirrored the risk-side `calibration_identity` doctrine;
  S6-5 pooled-provider supersession; S6-4 compatibility declarations. The
  two calibration siblings now share one binding law; R/E future work builds
  on it.

# 6. Dependency order for unresolved issues

1. **D-O1 (S08-1 digest decision)** — gates everything live; without it no
   account-wide limit is enforced on the live path regardless of later work.
2. **D-O2 (0.75% alignment) + D-O3 (min-lot flag)** — config values; do these
   WITH D-O1 so the gate and the sizing agree on 0.25% from day one.
3. **D-O4 (healthfix template ruling)** — independent; needed before any
   release/install work.
4. **D-O5 (entry-cap ratification)** — informational; strictest is enforced.
5. **S06 C2/C3 completion** — agent-side, no approval needed; must precede…
6. **R/E risk-table recon + 07:00 EAT report** (frozen future scope) — needs
   risk (S08) + model (S06) state both final.
7. **D-O6 external verification sessions** — can run any time in a real
   environment; required to move any BLOCKED grade.
8. Frozen future: U/D catalogue lifecycle, G/F Grok research, S per-pair loop.

# 7. Agent-repairable queue vs owner-only queue

**Agent may proceed without approval (does not change limits/permissions):**
S06 C2 (full-runtime demonstration) and C3 (adversarial); any NEW defects
found by those audits (mechanical fail-closed hardening class, as S08-6);
registers/documentation; regression tests; the cross-feature restart drill
(Theme G) as tests-only. All under SHADOW/READ_ONLY; no commits.

**Owner only (agent will not act):** generate/modify/approve
`authorization_mandate_digest`; change any limit value (D-O2/D-O3/D-O5);
enable `require_local_authorization` or any live execution permission;
amend `dar_quant_desk_mandate.yaml`; rule the healthfix template (D-O4);
perform external verification (D-O6).

# 8. Recommended repairs for OPEN items (with regression tests)

| Item | Recommended repair | Regression test (exists or to write) |
|------|--------------------|--------------------------------------|
| D-O1 | owner: flag true + own digest; agent afterwards: re-run C2 integration suite under the enabled composition + add a boot pin asserting `[S08-MANDATE]` warning GONE and authority installed | `test_section8_risk_integration.py` (exists, 11 pins) + new `test_authority_installed_when_flag_enabled` |
| D-O2 | align `live.yaml:48` → 0.25 (option a) | `test_section8_risk_engine.py::test_looser_than_mandate_values_are_recorded_not_changed` flips to recording NOTHING for risk_per_trade |
| D-O3 | `allow_min_lot_risk_override` default → False | `test_min_lot_never_overrides_risk_limit_when_disabled` (exists) + update default pin |
| D-O4 | owner picks template or test | `test_healthfix_config_bootstrap.py` (exists, failing since `d683a78`) |
| D-O5 | ratify 6/2 or 30/10,000 in one place | `test_mandate_resolution_stricter_wins_and_recorded_divergences` (exists) |
| Theme G | cross-feature restart drill (tests-only) | to write under S06 C2 or a future integration section |
