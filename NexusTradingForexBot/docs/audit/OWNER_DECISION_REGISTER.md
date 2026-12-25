# CONSOLIDATED OWNER-DECISION REGISTER — Sections 02–17
Compiled 2026-12-24 by the program-wide cross-section audit (Phase 1).
Nothing in this register decides on the owner's behalf. Runtime statements
marked (executed) were re-verified live today at HEAD `c214c77` + working tree.

Standing constraints honoured: the agent never generates/modifies/approves an
authorization mandate digest, never enables LIVE, never submits orders, never
weakens safeguards, and never alters the approved risk mandate itself.

---

## D-O1 — S08-1: account-wide mandate admission gate unreachable (`authorization_mandate_digest`) — HIGH
1. **Issue.** The central account-wide risk authority (`LivePortfolioRiskAuthority`: aggregate open risk 0.75%, gross leverage 2×, 3 positions, EAT entry counters, currency concentration, durable entry reservations) is only installed when `execution.require_local_authorization: true` AND a valid 64-hex owner digest is supplied. Library default is `False`.
2. **Sources/records.** `src/nexus_scalp/configuration/config.py:101-116` (default False + digest validator), `configs/live.yaml`, `configs/base.yaml` (flag absent), `src/nexus_scalp/application/live_engine.py:1663-1686` (authority=None when flag off), `src/nexus_scalp/execution/lifecycle/dispatch.py:130-188` (fail-open legacy seam).
3. **Runtime behaviour (verified).** Default composition installs `live_portfolio_authority=None`; dispatch's final entry check fail-opens on the pinned legacy seam; a LOUD `[S08-MANDATE]` warning names every uncovered invariant; `runtime_config.mandate_divergences` records mismatches each boot. Per-trade sizing at mandate values DOES run in `RiskEngine` (evaluate_proposal), and daily-loss/drawdown circuit breakers DO run — the UNENFORCED set is the account-wide admission invariants listed above.
4. **Owner-approved requirement.** §5 mandate table (aggregate risk 0.75%, 2× leverage, 3 positions, entry caps) is authoritative; owner must decide the enforcement composition.
5. **Consequence.** With the flag off, aggregate account-wide invariants are not enforced on the live path. Currently mitigated by: boot default PAPER, `live_arming_enabled=False`, deny-all broker mutations (pinned, S14/S17) — no order can reach a broker in the audited configuration.
6. **Recommended resolution (from S08 roll-up, unchanged).** Decide whether live composition installs the authority; if YES, the owner supplies their own 64-hex digest via the owner-approval channel (the agent must NOT mint it) and sets the flag true.
7. **Agent-safe repairs already done.** Composition warning + divergence recording + full gate lifecycle pinned working once installed (S08: 11/11 on the real authority).
8. **Requires owner.** Supplying the digest; flipping the flag in shipped configs; deciding live composition.
9. **Status: OPEN — awaiting owner. PREPARATION COMPLETE 2026-12-25:** canonical payload v1, serialization rules, SHA-256 method and the locally reproducible candidate digest are documented in `OWNER_DECISION_PHASE_C_PREPARATION.md`; tool: `scripts/manual/compute_mandate_digest.py`. Nothing installed; only the owner may adopt it.

## D-O2 — risk-per-trade 0.75% bootstrap vs 0.25% approved mandate — HIGH → RESOLVED THIS SESSION (see §Phase-2 note)
1. **Issue.** `configs/live.yaml:48` ships `risk_per_trade_pct: 0.75`; the bootstrap path (`cli/engine_boot.py` → `runtime_config._apply_bootstrap`) applied it, making effective boot sizing 3× LOOSER than the approved 0.25%.
2. **Sources.** `configs/live.yaml:48` (0.75), `configs/base.yaml:63` (0.25), `configuration/mandate.py::APPROVED_TABLE` (0.25), `configuration/runtime_config.py:1142-1154` (`_apply_bootstrap`).
3. **Runtime behaviour (executed 2026-12-24, pre-Phase-2).** `resolve_risk_mandate()` → 0.25; `AppConfig()` → 0.25; BUT a boot through `live.yaml` still lands 0.75 via `_apply_bootstrap`; divergence recorded LOUD (S08-2 machinery) but the looser value remained effective.
4. **Owner-approved requirement.** §5: 0.25%/trade. Phase-2 order (2026-12-24): "The owner-approved risk mandate must be authoritative… the system must not silently weaken risk controls… invalid, stale, or unsafe values must fail closed… from… stale configuration."
5. **Consequence.** Live-path sizing at 0.75%/trade — a 3× mandate violation on any boot from the shipped live profile.
6. **Resolution executed under the explicit Phase-2 order** (mandate itself unchanged — it is now enforced): shipped `live.yaml:48` aligned 0.75→0.25 AND a runtime mandate-validation layer rejects/clamps any looser value from ANY source (YAML, settings DB, web tuner, env, agents) with durable rejection records. See §Phase-2 register for files/tests. If the owner actually wants 0.75%, that AMENDS the mandate and must be owner-signed (original option (b)) — the agent has not done that.
7. **Agent-safe part.** Done (above) under explicit Phase-2 instruction.
8. **Requires owner.** Nothing further unless the owner wants to ratify 0.75% instead (mandate amendment).
9. **Status: CLOSED BY PHASE-2 MANDATE ENFORCEMENT (2026-12-24), owner may review.**

## D-O3 — min-lot override of risk limit — MEDIUM → RESOLVED THIS SESSION (see §Phase-2 note)
1. **Issue.** Owner mandate YAML states `minimum_lot_must_not_override_risk_limit: true`; effective default is `RiskConfig.allow_min_lot_risk_override: True` (`config.py:161`), letting the micro-account exception raise volume to broker minimum, exceeding the computed risk budget.
2. **Sources.** `configs/dar_quant_desk_mandate.yaml` (owner file, read-only for agent), `configuration/config.py:161`, `risk/risk_engine.py` (MICRO_ACCOUNT_MIN_LOT_EXCEPTION).
3. **Runtime behaviour (executed).** `AppConfig().risk.allow_min_lot_risk_override == True`.
4. **Owner-approved requirement.** Mandate YAML (owner-authored): min lot must NOT override the risk limit. Phase-2 order: mandate authoritative; system must not weaken risk controls; fail closed.
5. **Consequence.** Micro accounts (<$50) could take positions whose risk exceeds the approved per-trade budget.
6. **Resolution executed under the explicit Phase-2 order.** Default flipped True→False and the new validation layer rejects persisted `risk.allow_min_lot_risk_override=1` writes (fail closed to False, recorded). Behaviour change: micro accounts now REJECT instead of min-lot (the already-pinned compliance path, `test_section8_risk_integration.py::test_min_lot_never_overrides_risk_limit_when_disabled`). If the owner prefers the micro exception, that amends the mandate and must be owner-signed — the agent has not done that.
9. **Status: CLOSED BY PHASE-2 MANDATE ENFORCEMENT (2026-12-24), owner may review.**

## D-O4 — repair-template `mode: "LIVE"` vs never-default-LIVE contract — MEDIUM → **CLOSED 2026-12-25 (owner order)**
Owner ruled: shipped/generated config must NEVER default to LIVE. Repaired:
`configs/base.yaml` mode→PAPER + auto_arm→false; shared boot-mode resolver
(`application/boot_mode.py`) wired into LiveEngine AND the launcher — a
persisted `execution.mode=LIVE` row is REFUSED at boot (fail closed to PAPER,
recorded PERSISTED_LIVE_REFUSED_AT_BOOT); corrupted settings DB is now
quarantined + fresh DB instead of crashing (`settings/service.py`). Proven by
`tests/integration/test_d_o4_safe_boot_defaults.py` (11 tests) + 3 clean
circles (360/0/10 x3). The D-O4 contradiction test now passes legitimately.

## D-O4 (historical, for the record)
1. **Issue.** `test_healthfix_config_bootstrap.py::test_first_run_creates_loadable_config` expects "must never default to LIVE"; the Section-1 repair template (owner instruction 2026-12-21, commit `a55ede6`) contains `mode: "LIVE"`. Proven pre-existing at pristine baseline `d683a78`.
2. **Sources.** Section-1 repair template; the named test; `docs/audit/section1/defects_and_repairs.md` §Pre-existing.
3. **Runtime behaviour.** First-run-created config file contains mode LIVE; engine boot still refuses LIVE without confirmation/--yes+json (BUG-148/232 guards, verified S17), and `live_arming_enabled=False`, so no live trading results — but the FILE contradicts the tested contract.
4. **Owner requirement needed.** Which rule wins: change the template (mode PAPER) or change the test/contract.
5. **Consequence.** Config-file-level contradiction; operationally guarded downstream.
6. **Recommended.** Owner rule the template to `mode: "PAPER"` (matches the S17-pinned boot default and the "never default to LIVE" contract), then the agent aligns whichever side loses.
8. **Requires owner.** Yes — either direction changes an owner instruction (2026-12-21) or a pinned contract.
9. **Status: OPEN — awaiting owner.**

## D-O5 — competing entry caps and research/floor guard values (30/10,000 vs 6/2; RiskGuard 6/2/1; schema 10,000/30/3; max_total_exposure 1-vs-3; module constants) — MEDIUM
1. **Issue.** Competing versions of the same limits across five layers: (a) live enforcement via `mandate.py` stricter-wins → 2/instrument, 6/day (owner YAML `configs/dar_quant_desk_mandate.yaml:79-80` beats the §E table 30/10,000 by strictness); (b) floor `agents/risk_agent.py:35-46` MANDATE fallback 2/6 used in REJECT decisions; (c) research `strategy_research/config.py:53-61` RiskGuard 6/2/1 (validation-only, refuses loosening); (d) `schema_v2.py` sri_consts 10,000/30/3 + `max_total_exposure: 1` (declared data, unenforced) also displayed in `web/debug_snapshot.py:1335,1345`, `web/debug_research_routes.py:888`; (e) `risk/live_portfolio_authority.py` constants `DAILY_ENTRY_LIMIT`/`INSTRUMENT_ENTRY_LIMIT` (6/2, passed at :661-668) — a fifth site with hardcoded values.
2. **Sources/records.** Listed above + `configuration/mandate.py` (APPROVED_TABLE vs YAML_KEY_MAP), `configuration/config.py:123,137-138`.
3. **Runtime behaviour (executed 2026-12-24).** `resolve_risk_mandate()`: entries/instrument=2, entries/day=6, provenance `stricter_wins(approved_mandate_table_2026-12-22, mandate_yaml)`, divergences recorded. All other limits agree (0.25/1/5/0.75/2x/3/Africa-Dar_es_Salaam). No value is silent.
4. **Owner-approved requirement.** §E text: 30/instrument/EAT day "subject to 10,000 total account-day ceiling"; owner's own YAML: 2/6. Phase-2 order: "Do not alter the approved risk mandate itself."
5. **Consequence.** Enforcement is STRICTER than the §E text (never looser) — no safety breach; but research schema demands candidates DECLARE 10,000/30 while live enforces 6/2 (inconsistent), and `max_total_exposure: 1` conflicts with the enforced 3-position limit (documented "1 brief vs 3 RGC-001" conflict).
6. **Recommended resolution.** Owner confirms which document is authoritative for entry caps (table 30/10,000 or YAML 6/2) and resolves max_total_exposure 1-vs-3. Then: if table — owner edits their own YAML or authorizes removing stricter-wins for these two fields, plus aligning floor agent/RiskGuard/authority constants (code changes requiring explicit authorization); if YAML — §E text corrected by owner. Either way ONE source must win explicitly.
7. **Agent-safe part (done/none).** Divergence recording already in place; the Phase-2 mandate guard PRESERVES the current stricter enforcement (never loosens, never changes mandate).
8. **Requires owner.** Yes — choosing the authoritative document; any alignment that would RAISE the enforced caps; the 1-vs-3 ruling.
9. **Status: OPEN — awaiting owner.** Current enforcement remains 2/6 (stricter), recorded, never silent.

## D-O6 — persisted configuration rehydrated without mandate-floor validation — HIGH → RESOLVED THIS SESSION (Phase 2)
1. **Issue.** Any persisted source (settings DB written by WEB_ALGO_TUNER/WEB_CONFIG routes, stale rows, YAML bootstrap, env) could place mandate-violating risk values into the effective configuration; `LiveEngine` rehydrates the settings DB at boot/restart (`live_engine.py:954`) with no mandate floor. Proven live in S17-2 (aggregate risk 100%, leverage 100×, risk/trade 1%, UTC day persisted by tests and silently rehydratable).
2. **Sources.** `settings/service.py` (SettingsDatabase/SettingsService), `configuration/runtime_config.py` (PersistentConfigStore:539, RuntimeConfigStore:1244, rehydrate:1300, _apply_bootstrap:1142), web runtime-config/algo-tuner routes, `live_engine.py:954,1014-1030`.
3. **Runtime behaviour (pre-Phase-2).** Persisted rows → rehydrate → effective runtime config, validation limited to type/range (BUG-130 batch reject), no mandate comparison.
4. **Owner-approved requirement.** Phase-2 order (2026-12-24) — every bullet: mandate authoritative; persisted settings validated before becoming effective; invalid/stale/unsafe fail closed; no silent weakening; rejections recorded with source/timestamp/reason/actor; runtime exposes actual effective values; all mutation paths use the same mechanism; web tuner/AI agents cannot override owner risk limits; survives restart/recovery/reload; no test-only behaviour masquerading as production.
5./6. **Consequence (pre).** Silent mandate weakening after restart; proven reproducible.
7./8. **Resolution.** Implemented in Phase 2 of this session (explicitly ordered): `configuration/mandate_guard.py` + wiring into bootstrap, rehydrate, web mutation routes, settings-write path; durable rejection audit; effective-values exposure; restart-survival and failure-injection tests. Detailed in §Phase-2 register and before/after defect register.
9. **Status: CLOSED BY PHASE-2 IMPLEMENTATION (2026-12-24), subject to Phase-5 3/3 gate.**

## D-O7 (new consolidation, from S14 observations) — `require_local_authorization` library default False + dual account-fingerprint schemes — MEDIUM
1. **Issue.** (a) Library default `require_local_authorization: False` (`config.py:101`) while both shipped Dar Quant Desk YAMLs set `true` — a composition that boots from library defaults silently lacks the local authorization boundary (proven hole in S14, masked by shipped YAMLs). (b) Two coexisting account-fingerprint schemes: 12-hex `agents/execution_mode.py:29-34` (`sha256(login:server)[:12]`) vs 64-hex `execution/local_authorization.py:35-62` (full identity tuple) — an approval in one scheme does not bind in the other.
2. **Sources.** Listed; consumers: agents control plane vs LocalAuthorizationAdapter/live arming.
3. **Runtime behaviour.** Shipped profiles are protected (flag true); library-default boots are not; fingerprints used per subsystem.
4. **Owner requirement.** Not directly specified in §E; owner security posture (§7 deny-all, local authorization boundary) implies both should unify.
5. **Consequence.** Defence-in-depth gap for non-shipped compositions; identity-binding inconsistency between the agents layer and the execution layer.
6. **Recommended.** Flip library default to `True` (fail-closed; digest validator already forces the owner digest when true — NOTE this makes library-default boots REQUIRE the owner's digest, so it cannot be completed without the owner) and consolidate fingerprints onto the 64-hex scheme with a migration of the approval store.
7. **Agent-safe part.** Fingerprint consolidation can be prepared behind tests; the default flip REQUIRES the owner digest to be operable.
8. **Requires owner.** Yes — the default flip depends on D-O1's digest; consolidation changes approval semantics.
9. **Status: OPEN — awaiting owner (pair with D-O1).**

## D-O8 (new ID, from S13-3 family) — audit-database dual source of truth — LOW
1. **Issue.** Two audit stores receive overlapping events (`AuditRepository` audit DB vs observability log store); provisioning of the audit DB was made explicit in S13-3 (repaired), but which store is the canonical audit source remains undecided.
2. **Sources.** `adapters/database/audit_repository.py`, observability log store modules; S13 register §S13-3.
3. **Runtime behaviour.** Both receive events; no data loss observed; reconciliation queries must consult both.
4-6. **Owner requirement/consequence/recommendation.** Pick one canonical audit source (recommendation: AuditRepository DB) and treat the other as derived/telemetry; consolidation is a code change with reporting impact.
8. **Requires owner.** Yes (reporting/audit semantics).
9. **Status: OPEN — awaiting owner (LOW).**

## D-O9 (new ID) — `.grok_stub` test-DB artifacts leaking into repo root — LOW
1. **Issue.** Test runs leave untracked `.grok_stub*` SQLite artifacts in the repository root.
2. **Sources.** repo root; S13 register (queued observation).
3-6. **Behaviour/consequence/recommendation.** Harmless, untracked; pollutes `git status`; fix by pointing the stub at a tmp dir in the producing fixture (agent-safe).
8. **Requires owner.** No — safe cleanup, scheduled in Phase 4 housekeeping if touched.
9. **Status: OPEN — agent-repairable (LOW).**

## Recorded stricter-than-mandate divergences (no decision required unless owner objects — kept, never loosened)
| Field | Mandate | Effective | Source | Note |
|---|---|---|---|---|
| max_account_drawdown_pct | 5% | 2.0% | `configs/base.yaml` (owner sign-off noted in S08 roll-up) | stricter — kept |
| max_concurrent_positions | 3 | 2 | `configs/live.yaml:46` | stricter — kept |
| entries/instrument/EAT day | 30 | 2 | mandate YAML stricter-wins | stricter — D-O5 |
| entries/EAT day | 10,000 (ceiling) | 6 | mandate YAML stricter-wins | stricter — D-O5 |
| max_allowed_lots | (not in mandate table) | live.yaml 3.0 vs library default 2.0 | `configs/live.yaml:45`, `config.py:143` | operational; recorded |
| 07:00 EAT daily report | 07:00 | `morning_report_eat: "07:00"` | research YAML + S15-1 repair | matches |

## Resolved owner-directed items (for completeness, no action pending)
- Default Grok base URL `api.grok.com` configurable (S12-11, executed per owner direction).
- S15-1 daily report 07:00 EAT wall clock (repaired to mandate).
- BUG-212 launcher PAPER boundary, BUG-232 explicit-mode-wins (repaired, pinned).
- S17-1/S17-2 settings-DB pollution + sandbox DB cleanup (executed, documented in `docs/audit/section17/defects_and_repairs.md`).

---

# STAGE COMPLETION — 2026-12-25 (Phases D + E executed; appended, history kept)

## PHASE D — Section 06 fresh standalone audit: COMPLETE
Register: `docs/audit/section6_model_lifecycle/defects_and_evidence.md`
(existing `docs/audit/section6/` preserved). One HIGH defect found+repaired:
S06-1 XAUUSD-trained artifact could silently serve other instruments →
`instrument_binding.py` + inference-seam gate (fail-closed per instrument,
independent paths proven unaffected). 9 new universe-compatibility tests over
all mandated asset classes (FIXTURE-labelled). **3 consecutive clean circles
466/0/21 ×3** (counter reset on every change per owner rule, re-run clean).

## PHASE E — regression + verification: COMPLETE
- Combined final wave (prior-program manifest + D-O4 gate + new S06 universe
  suite + multi_symbol_runtime): **786/0/20, rc=0**, profile untouched.
- Persisted-settings guard after restart: persisted LIVE → REFUSED, PAPER,
  journal `PERSISTED_LIVE_REFUSED_AT_BOOT` (proven in D-O4 suite, re-proven
  in wave). PAPER default + unarmed state verified (base.yaml PAPER/auto_arm
  false; library defaults PAPER/False/False; live.yaml profile untouched,
  sha 20d8e5eb…). Effective risk mandate reconciled: 0.25% / 1.0% daily / 2.0%
  maxDD / 1 position / 2x / 3 losses — mandate intact, values never altered.
- Two legacy pins asserting the OLD unsafe defaults ("work live" / "no
  arming ceremony") superseded per D-O4 owner order — recorded in the S06
  register, not hidden.

## FINAL DECISION STATUS
D-O1 PREPARATION COMPLETE (owner installs digest locally — nothing installed
by agent; candidate digest e3944337…dea7e inspection-only; embeds 30/10000).
D-O4 CLOSED with executed evidence. D-O5 OPEN — effective enforcement 2/6 via
stricter-wins TODAY; Options A/B await owner. D-O6 CLOSED (prior). D-O7
OPEN (consolidation recommended, mechanism unchanged/unweakened). D-O8 OPEN
(evidence lands in `<cwd>/artifacts/audit.db` on non-frozen runs — anchoring
awaits owner). D-O9 CLOSED (no production-reachable stubs).

## RELEASE VERDICT (unchanged, truthful)
**NOT READY — BLOCKED-external**: authentic MT5 terminal/account verification
and authentic Grok provider verification remain impossible in this
environment. No full release readiness is claimed. No LIVE, no orders, no
push/deploy/commit; HEAD c214c77 unchanged; working tree preserved (140
entries, all audit work); user settings DB 0 rows.

---

# OWNER-DECISION RESOLUTION PACKAGE — 2026-12-25 (pointer, appended)

Full package delivered: **`docs/audit/OWNER_FINAL_DECISION_PACKAGE.md`**
— §1 field-by-field risk-mandate reconciliation (resolves the 0.25/1.0/2.0/1/2x/3
labelling ambiguity: runtime enforces STRICTER 2.0% drawdown + 1 position vs owner
ceilings 5%/3; all other fields match; entries 2/6 vs owner-stated 30/10,000 = owner-
source conflict, nothing changed) · §2 D-O5 complete consumer map (mandate resolver,
config defaults, mandate_guard ceiling-refusal, live_portfolio_authority 6/2 constants,
risk_agent floor, durable entry ledger) + Options A/B, recommend A, awaiting approval ·
§3 D-O1 full canonical payload v1 + serialization + SHA-256 + candidate digest
e3944337…dea7e (NOT installed; embeds 30/10000 — recompute if D-O5=A) + verification
commands + owner installation procedure + field-change effects · §4 D-O7 authorization
defaults (PAPER/disarmed/no digest/deny-all mutations) + 64-hex vs 12-hex fingerprint
analysis + restart/mode-change behavior + recommended safe config, nothing weakened ·
§5 D-O8 PROVEN: authoritative DB = repo artifacts/audit.db (live rows: audit_orders 26,
model_governance_events 31, mtime today); stray /home/user/NexusTradingForexBot DB holds
2 real governance events — wrong-DB writes have already occurred; anchoring recommended,
awaiting approval · §6 final report separating owner decisions / completed repairs /
remaining engineering / external blockers. D-O4 + Section 06 evidence and 3/3 status
preserved unchanged. HEAD c214c77; no digest installed, no LIVE, no orders, no push/
deploy/commit, no mandate value changed.

---

# WINDOWS MT5 COMMISSIONING PACKAGE — 2026-12-25 (pointer, appended)

Owner clarified the two-environment process (MT5 terminal on owner's Windows
PC; Arena = Linux). Package built: `tools/windows_mt5_commissioning/` (13
components: PowerShell launcher, orchestrator, 9 stages s00-s09, read-only
guard, redaction, provenance labelling, README + TROUBLESHOOTING). No MT5
connection attempted from Linux; none claimed. PRODUCTION DEFECT WMT5-C1
found OFFLINE by the package selftest and REPAIRED: multi_scanner._specs_dict
read `contract_size` but every production adapter's SymbolInfo model carries
`trade_contract_size` -> every instrument was BAD_CONTRACT_SIZE -> empty active
universe at boot; name binding repaired (gate unchanged), 5 regression pins
added. Verified: package safety suite 27/27; real-adapter mutation-block proof
10/10; FIXTURE selftest all-PASS ×3; regression wave 233/0/0; S06 gate + new
suites 498/0/21. Register: `docs/audit/windows_mt5_commissioning/
PACKAGE_PREPARATION_REGISTER.md`. Owner-decision items D-O1/D-O5/D-O7/D-O8
unchanged and still awaiting owner approval. HEAD c214c77; no LIVE/orders/
digest/mandate change/commit/push/deploy.
