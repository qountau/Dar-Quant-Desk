# OWNER FINAL DECISION PACKAGE — Dar Quant Desk / NexusTradingForexBot

**Date:** 2026-12-25 (Africa/Dar_es_Salaam) · **Prepared by:** agent (safe inspection and reporting only)
**State:** NO digest installed. NO LIVE enabled. NO orders. NO mandate value changed. NO commit/push/deploy.
HEAD `c214c77cfc0c41da0b984fa1927036c1e6e285f5` unchanged; D-O4 and Section 06 evidence and 3/3 completion status preserved untouched.

---

## 0. Why the earlier report line was ambiguous — resolved up front

The earlier summary "`0.25% / 1.0% / 2.0% / 1 position / 2× / 3 losses`" listed **runtime
enforcement values**, not your approved mandate ceilings, and did not label which was which.
The exact relationship (proven below, field by field):

* Your approved mandate is a set of **ceilings**. The repository enforces **the stricter of
  (your mandate, the repo's own safety configuration)** — the "stricter-wins" doctrine you
  approved on 2026-12-21 ("do not silently relax stricter active restrictions").
* The runtime config (`configs/base.yaml`) is **stricter than your mandate on exactly two
  fields**: max drawdown **2.0% enforced vs 5% allowed** and concurrent positions
  **1 enforced vs 3 allowed**. Every other field equals your approved value.
* The entry limits are the one genuine conflict: **you state 30/10,000, but your approved
  mandate file contains 2/6** — see D-O5 below. Nothing was changed; the conflict is yours
  to resolve.

No value below has been modified. This document only reports and proposes.

---

## 1. RISK MANDATE — FIELD-BY-FIELD RECONCILIATION

Your previously approved values (restated from your message) versus the current effective
runtime state, measured today by executing the real production loaders
(`AppConfig.load_from_yaml("configs/base.yaml")`, `mandate.resolve_risk_mandate()`).

| # | 1. Exact configuration key | 2. What it controls | 3. Your approved value | 4. Current effective runtime value | 5. Source file / record | 6. Which component enforces it | 7. Classification | 8. Operational consequence of the difference |
|---|---|---|---|---|---|---|---|---|
| 1 | `risk.risk_per_trade_pct` (base.yaml :69) | Equity risked per trade (position sizing) | **0.25%** | **0.25%** | `configs/base.yaml:69`; `configuration/mandate.py` `APPROVED_TABLE["risk_per_trade_pct"]=0.25` (:38) | `risk/risk_engine.py:715,:958` (sizing); ceiling guard `configuration/mandate_guard.py` (`LOOSER_THAN_OWNER_MANDATE` refused) | **Global limit — matches mandate exactly** | None. |
| 2 | `risk.daily_loss_budget_pct` (mandate-effective) | Daily loss budget (realized + floating, EAT day) blocking NEW entries | **1.0%** | **1.0%** | `APPROVED_TABLE["daily_loss_budget_pct"]=1.0` (:39); `configs/dar_quant_desk_mandate.yaml:74` (`maximum_daily_loss_equity_pct: 1.0`) | `risk/risk_engine.py:96-97` → `CircuitBreakerConfig(daily_loss_budget_pct=…)` (new-entry gate; open-position protection untouched) | **Global limit — matches mandate exactly** | None. |
| 3 | `risk.max_account_drawdown_pct` (base.yaml :68) | Maximum overall equity drawdown | **5.0%** | **2.0%** (stricter) | `configs/base.yaml:68` (`max_account_drawdown_pct: 2.0`, with the 2026-12-21 reconciliation comment :61-67); mandate ceiling 5.0 in `APPROVED_TABLE` (:40) + mandate YAML :75 | `risk/risk_engine.py:536` (drawdown gate) + `mandate_guard.validate_risk_value` (accepts 2.0 because stricter; would REFUSE anything > 5.0) | **Stricter safety limit** (repo-stricter, deliberately kept per your own 2026-12-21 §8 "do not silently relax stricter active restrictions") | The engine halts new entries at 2% drawdown instead of your allowed 5% — you stop earlier than your mandate requires. Loosening to 5% needs your explicit sign-off (comment in base.yaml :66 says exactly this). |
| 4 | `risk.max_aggregate_open_risk_pct` | Maximum aggregate open risk across positions | **0.75%** | **0.75%** | `APPROVED_TABLE` (:41); mandate YAML :76 (`maximum_aggregate_open_risk_equity_pct: 0.75`); `RiskConfig` default from `_MANDATE_EFFECTIVE` (config.py:147-149) | `risk/portfolio_guard.py:63,:169` (entry evaluation) via `risk/live_portfolio_authority.py:630` — **installed only when `require_local_authorization: true`, currently `false` → S08-1 REPORT-ONLY** (see §6, engineering/decision item) | **Global limit — matches mandate exactly** | Value matches. Enforcement path is installed only under local authorization (currently off) — a standing reported finding (S08-1), unchanged. |
| 5 | `risk.max_effective_portfolio_leverage` | Maximum effective portfolio leverage | **2.0×** | **2.0×** | `APPROVED_TABLE` (:42); mandate YAML :77; config.py:150-152 | `risk/portfolio_guard.py:64` via `live_portfolio_authority.py:631` (same S08-1 condition as #4) + `risk/risk_engine.py:246-260,:322-336` (broker-leverage validation in sizing) | **Global limit — matches mandate exactly** | None on value. Same S08-1 installation condition as #4. |
| 6 | `risk.max_concurrent_positions` (base.yaml :70) | Maximum simultaneous open positions | **3** | **1** (stricter) | `configs/base.yaml:70` (`max_concurrent_positions: 1`, reconciliation comment :67 "repo stricter than mandate 3; owner sign-off"); mandate ceiling 3 in `APPROVED_TABLE` (:43) + mandate YAML :78 | `risk/risk_engine.py:559` (`MAX_EXPOSURE_REACHED` gate) + `mandate_guard` (accepts 1; refuses > 3) | **Stricter safety limit** (repo-stricter, kept per your 2026-12-21 §8 order) | At most ONE position at a time instead of your allowed three — the engine forgoes two permitted concurrent positions. Loosening to 3 needs your explicit sign-off. |
| 7 | `risk.max_entries_per_symbol_per_eat_day` | Max entries per instrument per EAT day | **30** (your statement now) | **2** (stricter) — **CONFLICT, see D-O5** | Your mandate file `configs/dar_quant_desk_mandate.yaml:80` says **2**; `APPROVED_TABLE` (:44) says **30**; `resolve_risk_mandate()` stricter-wins → effective **2** (measured today: provenance `stricter_wins(approved_mandate_table_2026-12-22, mandate_yaml)`) | `risk/live_portfolio_authority.py:40` (`INSTRUMENT_ENTRY_LIMIT=2`, used :628,:668); `agents/risk_agent.py:40,:231-235` (agent floor); `database/fabric/durable_entry_counter.py` (durable EAT-day ledger); `mandate_guard.py:65,:193` (ceiling) | **Stricter safety limit AND owner-source conflict** | At most 2 entries per instrument per EAT day instead of the 30 you stated. Your own approved mandate file is the source of the 2. See D-O5. |
| 8 | `risk.max_entries_per_eat_day` | Max total entries per EAT day | **10,000** (your statement now) | **6** (stricter) — **CONFLICT, see D-O5** | Mandate YAML :79 says **6**; `APPROVED_TABLE` (:45) says **10000**; stricter-wins → effective **6** (measured today) | `risk/live_portfolio_authority.py:39` (`DAILY_ENTRY_LIMIT=6`, used :627,:667); `agents/risk_agent.py:41,:225-226`; `durable_entry_counter.py`; `mandate_guard.py:66,:193` | **Stricter safety limit AND owner-source conflict** | At most 6 total entries per EAT day instead of 10,000. Same conflict as #7. See D-O5. |
| 9 | `risk.risk_day_timezone` | The EAT-day boundary for daily counters/budgets | **Africa/Dar_es_Salaam** | **Africa/Dar_es_Salaam** | `APPROVED_TABLE` (:46); mandate YAML :85 | `config.py:159` + validator (ZoneInfo) + `mandate_guard` (exact-name match enforced) | **Global limit — matches mandate exactly** | None. |
| 10 | `risk.allow_min_lot_risk_override` | Whether min broker lot may override the risk limit | `minimum_lot_must_not_override_risk_limit: true` (mandate YAML :90) | **`false`** = override forbidden (matches mandate) | `config.py:165` (D-O3 note) | `mandate_guard.py:212-217` (`MIN_LOT_OVERRIDE_REFUSED_BY_MANDATE`) | **Unrelated control enforcing mandate §:90** | None — micro accounts REJECT instead of oversizing. |
| 11 | `risk.enforce_stop_loss` | Protective stop required on every entry | (mandate: protective stops) | **`true`** | `configs/base.yaml:72` | `mandate_guard.py:204-209` (`STOP_LOSS_DISABLE_REFUSED`) | **Global safety control** | None. |

**Measured effective runtime values today** (real `AppConfig.load_from_yaml(Path("configs/base.yaml"))`):
`risk_per_trade_pct=0.25 · daily_loss_budget_pct=1.0 · max_account_drawdown_pct=2.0 ·
max_aggregate_open_risk_pct=0.75 · max_effective_portfolio_leverage=2.0 ·
max_concurrent_positions=1 · max_entries_per_eat_day=6 ·
max_entries_per_symbol_per_eat_day=2 · risk_day_timezone='Africa/Dar_es_Salaam' ·
allow_min_lot_risk_override=False · enforce_stop_loss=True`.

**Mandate-layer resolution measured today** (`resolve_risk_mandate()`): all fields
`approved_mandate_table_2026-12-22+mandate_yaml(agree)` EXCEPT the two entry fields, whose
provenance is `stricter_wins(approved_mandate_table_2026-12-22, mandate_yaml)` → 2 and 6,
with the resolver printing both divergences explicitly.

**Nothing was silently changed. Nothing will be until you decide.**

---

## 2. D-O5 — ENTRY LIMITS: 2/6 vs 30/10,000

### 2.1 The two configurations

| Configuration | Per instrument / EAT day | Total / EAT day | Where each is written |
|---|---|---|---|
| **Stricter current enforcement** | **2** | **6** | `configs/dar_quant_desk_mandate.yaml:80` (`maximum_entries_per_instrument_per_eat_day: 2`) and `:79` (`maximum_new_trades_per_eat_day: 6`) — **your approved mandate file itself**; mirrored as code constants and fallbacks |
| **Previously approved intended limits** | **30** | **10,000** | `src/nexus_scalp/configuration/mandate.py:44-45` `APPROVED_TABLE["max_entries_per_symbol_per_eat_day"]=30` / `["max_entries_per_eat_day"]=10_000`, labelled "the owner's approved mandate table (master prompt §E, 2026-12-22)"; also stated in your message today |

**The conflict is between two owner-authored sources.** Your approved mandate YAML contains
2/6; your approved table (master prompt §E, 2026-12-22) and today's message contain
30/10,000. Because the resolver applies stricter-wins, **2/6 is what is enforced everywhere
today**. Only you can say which source expresses your final intent. I have changed nothing.

### 2.2 Every consumer and guard layer (all verified by direct read today)

| Layer | File : line | What it does |
|---|---|---|
| Mandate resolver (doctrine) | `configuration/mandate.py:104-160` `resolve_risk_mandate()` | stricter-wins across APPROVED_TABLE + mandate YAML + settings DB; lower is stricter for both entry fields (`_LOWER_IS_STRICTER` :64-73); emits divergence lines |
| Config defaults | `configuration/config.py:153-158` `RiskConfig` defaults from `_MANDATE_EFFECTIVE` | Effective config default = 6 / 2 |
| Configuration guard | `configuration/mandate_guard.py:62-66` (key map), `:175-201` `validate_risk_value()` | Any config write **looser than the ceiling is REFUSED** (`LOOSER_THAN_OWNER_MANDATE`), fail closed, logged + journalled to `artifacts/mandate_rejections.jsonl` (:125-127). The ceiling itself comes from the resolver — **so today the guard refuses any attempt to raise the limits to 30/10,000** |
| Risk Engine / live authority | `risk/live_portfolio_authority.py:39-40` `DAILY_ENTRY_LIMIT=6`, `INSTRUMENT_ENTRY_LIMIT=2`; consumed `:627-628` (entry admission) and `:667-668` (report) | Hard production constants, deliberately not read from mutable test defaults; wired in `live_engine.py:1702-1723` into the order manager — **installed only when `require_local_authorization: true` (currently false → S08-1 REPORT-ONLY finding, preserved)** |
| Entry ledger | `database/fabric/durable_entry_counter.py` (:88,:96,:151,:157,:206) | Durable per-account, per-EAT-day entry counting (restart-safe) that the authority consults |
| Agent risk floor | `agents/risk_agent.py:35-43` `MANDATE` fallback (2/6 at :40-41) — "fail-closed fallbacks" parsed from your YAML when present; verdicts `:225-235` (`REJECT` when the count reaches the limit) | Independent agent-side validation layer |
| Research pipeline | `strategy_research/grok_trigger.py:28` (aggregate risk 0.75 among research guard values) — research gates read mandate values but do not set entry limits | No relaxation path in research |

### 2.3 Options (recommendation given; waiting for your explicit approval)

**Option A — ratify 2/6 as your final mandate (RECOMMENDED).** Rationale: it is the
strictest, it is already the value inside your approved mandate file, it is what every
layer enforces today, and choosing it requires **no code change** — only (with your
approval) aligning the comparison table `APPROVED_TABLE` (30/10,000 → 2/6) and recomputing
the D-O1 digest so the payload reflects your true intent. Lowest risk, smallest change.

**Option B — restore 30/10,000.** Requires, in this order, with your explicit written
approval: (1) **you** edit `configs/dar_quant_desk_mandate.yaml:79-80` (that file is
read-only to me by standing order); (2) your authorized code alignment of the hard
constants `live_portfolio_authority.py:39-40` and the `risk_agent.py:40-41` fallback;
(3) recomputing and re-installing the D-O1 digest (the candidate currently embeds
30/10,000 — see §3); (4) regression re-run of the risk gates. Until all four are done the
guard layers would (correctly) keep refusing the looser values.

**I recommend Option A, but I will not touch the stricter 2/6 enforcement without your
explicit approval, per your order.** If you choose B, say so explicitly and I will execute
steps 2 and 4 only after you have made edit 1 yourself.

---

## 3. D-O1 — CANONICAL MANDATE PAYLOAD AND DIGEST PROCEDURE (NOT INSTALLED)

Everything below was produced by the owner-runnable tool
`scripts/manual/compute_mandate_digest.py`, re-executed today for this document.
**Nothing has been installed or activated.**

### 3.1 The exact payload (canonical mandate payload v1 — 16 fields)

```json
{
  "mandate_version": "1",
  "owner": "DAR_QUANT_DESK_OWNER",
  "phrase_approve_account": "APPROVE DAR QUANT ACCOUNT",
  "phrase_arm_live": "ARM LIVE",
  "risk_per_trade_pct": 0.25,
  "daily_loss_budget_pct": 1.0,
  "max_account_drawdown_pct": 5.0,
  "max_aggregate_open_risk_pct": 0.75,
  "max_effective_portfolio_leverage": 2.0,
  "max_concurrent_positions": 3,
  "max_entries_per_symbol_per_eat_day": 30,
  "max_entries_per_eat_day": 10000,
  "risk_day_timezone": "Africa/Dar_es_Salaam",
  "minimum_lot_must_not_override_risk_limit": true,
  "required_confirmation": "ARM LIVE"
}
```

### 3.2 Every included field and what it authorizes

| Field | Value in payload v1 | What it binds |
|---|---|---|
| `mandate_version` | `"1"` | Payload format version |
| `owner` | `"DAR_QUANT_DESK_OWNER"` | Identity of the approving owner |
| `phrase_approve_account` | `"APPROVE DAR QUANT ACCOUNT"` | The exact typed account-approval phrase (`execution/local_authorization.py:77`) |
| `phrase_arm_live` | `"ARM LIVE"` | The exact typed live-arm phrase (`local_authorization.py:80`) |
| `risk_per_trade_pct` | `0.25` | §1 #1 |
| `daily_loss_budget_pct` | `1.0` | §1 #2 |
| `max_account_drawdown_pct` | `5.0` | §1 #3 — **note: payload uses your stated ceiling 5.0, while the runtime enforces the stricter 2.0** |
| `max_aggregate_open_risk_pct` | `0.75` | §1 #4 |
| `max_effective_portfolio_leverage` | `2.0` | §1 #5 |
| `max_concurrent_positions` | `3` | §1 #6 — **payload uses your stated 3, runtime enforces stricter 1** |
| `max_entries_per_symbol_per_eat_day` | `30` | §1 #7 — **EMBEDS 30; if you resolve D-O5 as 2 this field MUST change and the digest MUST be recomputed** |
| `max_entries_per_eat_day` | `10000` | §1 #8 — **EMBEDS 10000; same dependency on D-O5** |
| `risk_day_timezone` | `"Africa/Dar_es_Salaam"` | §1 #9 |
| `minimum_lot_must_not_override_risk_limit` | `true` | §1 #10 |
| `required_confirmation` | `"ARM LIVE"` | Re-states the arming confirmation inside the signed payload |

**What this digest authorizes if you install it:** it is the value the live arming ceremony
requires you to present (`arm_live`, `local_authorization.py:151-161` — presented digest
must equal the configured digest exactly, plus the typed phrases, plus the approved account
fingerprint). **What it does NOT do:** it does not itself enable LIVE, does not change any
risk value, does not submit anything — arming remains a separate, in-memory, per-boot
ceremony; every restart comes up disarmed (`armed_on_start: false`).

### 3.3 Canonical serialization (exact digest input)

Rules: the payload serialized as **canonical JSON — UTF-8, keys sorted, compact separators
(`,` and `:`), no whitespace, no trailing newline**:

```
{"daily_loss_budget_pct":1.0,"mandate_version":"1","max_account_drawdown_pct":5.0,"max_aggregate_open_risk_pct":0.75,"max_concurrent_positions":3,"max_effective_portfolio_leverage":2.0,"max_entries_per_eat_day":10000,"max_entries_per_symbol_per_eat_day":30,"minimum_lot_must_not_override_risk_limit":true,"owner":"DAR_QUANT_DESK_OWNER","phrase_approve_account":"APPROVE DAR QUANT ACCOUNT","phrase_arm_live":"ARM LIVE","required_confirmation":"ARM LIVE","risk_day_timezone":"Africa/Dar_es_Salaam","risk_per_trade_pct":0.25}
```

### 3.4 SHA-256 calculation and the candidate digest

SHA-256 of the UTF-8 bytes of that exact string, lowercase hex:

```
e394433731008e282a80079904b903350c408c5a4aafe9dc110acd11597dea7e
```

**This is a candidate for your inspection only. It was computed for you, NOT approved by
you, and it embeds the §E values 30/10000 and the ceilings 5.0/3 — if you resolve D-O5
differently, or want the stricter runtime values represented in the payload, the payload
must be amended and the digest RECOMPUTED before installation.**

### 3.5 Local verification commands (run them yourself)

```bash
cd /home/user/Dar-Quant-Desk/NexusTradingForexBot
python3 scripts/manual/compute_mandate_digest.py
# independent recomputation from the exact canonical string:
printf '%s' '{"daily_loss_budget_pct":1.0,"mandate_version":"1","max_account_drawdown_pct":5.0,"max_aggregate_open_risk_pct":0.75,"max_concurrent_positions":3,"max_effective_portfolio_leverage":2.0,"max_entries_per_eat_day":10000,"max_entries_per_symbol_per_eat_day":30,"minimum_lot_must_not_override_risk_limit":true,"owner":"DAR_QUANT_DESK_OWNER","phrase_approve_account":"APPROVE DAR QUANT ACCOUNT","phrase_arm_live":"ARM LIVE","required_confirmation":"ARM LIVE","risk_day_timezone":"Africa/Dar_es_Salaam","risk_per_trade_pct":0.25}' | sha256sum
# both must print: e394433731008e282a80079904b903350c408c5a4aafe9dc110acd11597dea7e
```

### 3.6 The exact installation procedure (owner-only; NOT performed)

1. Resolve D-O5 first (§2.3) and confirm every payload field in §3.1 matches your intent;
   if anything differs, the payload is amended and §3.4 recomputed before proceeding.
2. In **your** runtime profile (`configs/live.yaml` — your file; the agent never writes it),
   set:
   `execution.authorization_mandate_digest: "<the approved 64-hex digest>"` and
   `execution.require_local_authorization: true`.
   (Constructor `LiveExecutionAuthorization.__init__` validates 64-hex format and refuses
   anything else — `local_authorization.py:87-91`.) Setting
   `require_local_authorization: true` also installs the deny-all broker-mutation gate
   and the mandate admission authority (closing the S08-1 REPORT-ONLY gap described in §1
   #4/#5) — until armed in memory, every broker mutation returns a rejected result and logs
   `BROKER_MUTATION_BLOCKED` (`local_authorization.py:246-272`).
3. At each boot where you intend live execution: approve the account by typing
   `APPROVE DAR QUANT ACCOUNT`, then arm with the digest + typed `ARM LIVE`. Arming is
   process-local and never restored after restart.

### 3.7 Effect of changing any mandate field afterwards

The code treats the digest as **opaque 64-hex** — it validates only the format (:87-91)
and exact equality at arming (:151-161). It never re-derives it. Therefore:

* Changing any mandate **value** (YAML, config, or code table) does **not** automatically
  invalidate the installed digest — the code would still accept the old digest.
* The digest's meaning is **owner-side**: it is your cryptographic approval OF the exact
  payload above. If any approved field changes, you must recompute (§3.5) and re-install;
  otherwise the installed digest no longer represents your true mandate (a governance
  mismatch the software cannot detect for you).
* This is exactly why you must approve the final payload BEFORE installation, and why the
  D-O5 resolution must precede it.

---

## 4. D-O7 — AUTHORIZATION DEFAULTS AND THE DUAL FINGERPRINTS

### 4.1 Current authorization defaults (measured today from `configs/base.yaml` load)

| Key | Value | Effect |
|---|---|---|
| `execution.mode` | **`PAPER`** | Shipped default (D-O4, closed with evidence 2026-12-25) |
| `execution.live_arming_enabled` | **`false`** | Live arming disabled unless owner enables (runtime flag / `NEXUS_ALLOW_LIVE=1` / `configs/dar_quant_desk_runtime.yaml`) |
| `execution.require_local_authorization` | **`false`** | Authorization gate NOT installed by default (S08-1 finding; enabling it is part of the §3.6 procedure) |
| `execution.authorization_mandate_digest` | **`""`** (empty) | No digest installed — and the authorization constructor refuses to build without a valid 64-hex digest, so missing authorization **fails closed** |
| `execution.live.auto_arm` | **`false`** | Unarmed default (D-O4) |
| Broker mutations | **deny-all unless separately authorized** | `local_authorization.py:246-272`: every mutating method (`send_order`, `modify_position`, `close_position`, … — full list :20-31) is intercepted; without an in-memory armed authorization it logs `BROKER_MUTATION_BLOCKED` and returns a rejected result. PAPER simulation writes pass only when BOTH the wrapped adapter provenance AND the runtime mode are PAPER/REPLAY/BACKTEST (:258-261) |

### 4.2 The dual fingerprints — what each protects

**Fingerprint A — 64-hex account/terminal identity** (`execution/local_authorization.py:35-64`).
Input tuple: `login · server · trade_mode · currency · terminal_path · company`, canonicalized
(server/company casefolded, currency uppercased, terminal path normalized to backslashes) →
SHA-256 **full 64-hex**. Refuses to produce a hash if any identity field is missing (no
guessed identity → live authorization impossible, :44-49). **Protects: LIVE ARMING and every
broker mutation.**

* Mismatch detection: `observe_account()` runs on **every guarded mutation call** (:263);
  any change or loss of identity **immediately disarms and clears the account approval**
  (:126-137). `allows_live_execution()` re-checks identity, armed state, approved
  fingerprint, and mode=LIVE on every call; any context mismatch → disarm
  `authorization_context_mismatch` (:174-189).
* Restart behavior: state is process-local memory only — `armed_on_start: false`,
  `disarm_reason: "process_start_disarmed"` (:122); **a restart always comes up READ_ONLY
  and disarmed; approval and arming must be repeated by hand each boot.**
* Mode changes: arming applies only while mode is LIVE on the approved account; leaving
  LIVE disarms (:174-189). Changing the MT5 account disarms and requires re-approval
  (mandate YAML :27-29 `account_fingerprint_approval_required`,
  `account_change_disarms_execution`, `reauthorize_after_account_change` — implemented by
  `observe_account`).

**Fingerprint B — 12-hex agent/dashboard fingerprint** (`agents/execution_mode.py:29-34`).
Input: `sha256(f"{login}:{server}")[:12]` — a shorter identity handle used by the agent /
dashboard mode-switch state machine (`PAPER → MT5_DEMO → LIVE`): default always PAPER,
`fingerprint_approved` flag, typed `ARM LIVE` confirmation, `live_arming_enabled` /
`NEXUS_ALLOW_LIVE=1` pre-requirement, immutable audit event per transition (:1-16,:37-70).
**Protects: the agent/dashboard mode-switch state — NOT broker mutations.**

**Relationship (inspected, unchanged):** the two fingerprints guard **different
transitions** (agent mode state vs. actual broker mutation rights). There is **no
cross-binding**: the 12-hex state machine can record a mode switch without the 64-hex
armed authorization, but without the 64-hex armed gate **no broker mutation can execute**
(they are blocked at the adapter). So the duality is not a weakening — the outer gate is
strictly stronger — but the agent-visible "LIVE" state can be ahead of the mutation gate.
**The mechanism was NOT altered in any way (your order).**

### 4.3 Recommended safe configuration (no weakening)

1. Keep today's defaults exactly as shipped: PAPER / arming disabled / authorization not
   required / empty digest / auto_arm false. **This is already the recommended
   configuration until you deliberately go live.**
2. If/when you decide to operate LIVE: install the approved digest (§3.6),
   `require_local_authorization: true` (which also closes the S08-1 admission-gate gap),
   and perform the two-step ceremony per boot (approve account phrase, then `ARM LIVE`
   with the digest). Nothing arms itself.
3. Optional future engineering (needs your approval, NOT done): cross-bind the 12-hex
   agent state machine to the 64-hex armed authorization so a mode switch to LIVE cannot
   even be *recorded* unless the mutation gate is armed — consolidation, not relaxation.

---

## 5. D-O8 — THE AUTHORITATIVE AUDIT DATABASE (PROVEN, NOT ASSUMED)

### 5.1 Which database receives audit events today — evidence

* The live engine constructs `self.audit = AuditRepository(config=load_database_config("audit"))`
  (`application/live_engine.py:671`).
* Resolution order (`database/config.py:424-446` + `adapters/database/audit_repository.py:208-252`):
  explicit config provider → `NSE_DATABASE__*` env overrides → `NEXUS_AUDIT_DB` env seam
  (currently **empty**, measured) → persisted settings provider (settings DB has **0**
  `database.*` rows, measured today) → default `sqlite:///artifacts/audit.db`
  (`audit_repository.py:193`).
* For non-frozen (source) runs, `get_runtime_workspace()` returns `Path.cwd()`
  (`release/paths.py:92-96`), and the default path is the canonical artifacts tree of the
  repo root when launched from the repo (`database/provider.py:95-105`, BUG-149 note).
* **Direct proof — I queried both candidate databases read-only today:**

| Database | Last modified | Real rows present |
|---|---|---|
| **`/home/user/Dar-Quant-Desk/NexusTradingForexBot/artifacts/audit.db`** | **2026-12-25 11:39 (today's audit runs)** | `audit_orders: 26` · `model_governance_events: 31` · `trading_rules_config: 30` · `experience_model_registry: 1` |
| `/home/user/NexusTradingForexBot/artifacts/audit.db` (an OLDER separate checkout at `/home/user`) | 2026-12-17 13:57 | **`model_governance_events: 2`** ← events that landed in the WRONG database |

**Conclusion:** the authoritative audit database for launches from the repo directory is
`/home/user/Dar-Quant-Desk/NexusTradingForexBot/artifacts/audit.db`. And the hazard I
reported in Phase C is **not theoretical — it has already happened**: 2 real governance
events sit in the stray `/home/user/NexusTradingForexBot` checkout because some process
ran with a different working directory on Dec 17. Any non-frozen run started from another
directory writes its audit evidence into **that directory's** `artifacts/audit.db`.

### 5.2 How records survive

* **Restarts:** the audit DB is a persistent SQLite file (or PostgreSQL if ever configured
  via the persisted provider/`NSE_DATABASE__*`); rows survive process restarts by design.
  Arming state does NOT live here (authorization is memory-only) — audit and authorization
  are separate.
* **Database recovery / corruption:** the boot path reads safety state via
  `get_runtime_risk_state()`, which raises `RuntimeRiskStateReadError` when the DB cannot
  be trusted — **boot and release fail CLOSED** (`audit_repository.py:255-262`). Failed
  audit writes go to the `audit_dead_letter` table rather than vanishing; schema changes
  are tracked in `schema_migrations`.
* **Configuration changes:** switching the provider (persisted setting or `NSE_DATABASE__*`
  env) redirects **every** `AuditRepository()` construction — history stays in the old DB
  unless migrated. Changing the working directory of a source run silently relocates the
  evidence DB (the §5.1 hazard).

### 5.3 Recommendation (owner decision required — no change made)

Anchor non-frozen (source) runs to the repository/data root instead of `Path.cwd()`, so
audit evidence can never land in an unintended database regardless of launch directory.
This relocates where future evidence is written (and would consolidate the stray
`/home/user/NexusTradingForexBot` events), so per your standing rule it awaits your
explicit approval. Say "approve D-O8 anchoring" and I will implement it with regression
tests.

---

## 6. FINAL OWNER-DECISION REPORT

### 6.1 DECISIONS ONLY YOU CAN MAKE

| ID | Decision | Options / exact actions | My recommendation |
|---|---|---|---|
| **D-O5** | Which entry limits are your final mandate | **A:** ratify 2/6 (I then align `APPROVED_TABLE` + recompute digest) · **B:** restore 30/10,000 (you first edit `configs/dar_quant_desk_mandate.yaml:79-80` yourself, then authorize my code alignment + digest recompute) | **A** (strictest, already in your mandate file, no relaxation) |
| **D-O1** | Approve the canonical payload and digest | Inspect §3.1-3.4; confirm or amend each field (note the candidate embeds 30/10,000 + ceilings 5.0/3 — your D-O5 answer and your stance on §1 #3/#6 determine the final payload); then install via §3.6 yourself | Approve only after D-O5; recompute if any field changes |
| **D-O7** | Keep dual fingerprints as-is, or authorize consolidation | Keep (mechanism unchanged) · or authorize future cross-binding of the 12-hex agent state to the 64-hex armed gate | Keep now; consolidation as a later approved engineering task |
| **D-O8** | Anchor audit DB for source runs to repo/data root | Approve (I implement + test) · or keep current cwd behavior | **Approve** — wrong-DB writes have already occurred (§5.1) |
| **Mandate ceilings §1 #3/#6** | Whether drawdown stays 2.0% and positions stay 1 (repo-stricter) or rise to your ceilings 5.0% / 3 | Keep stricter (no action) · or sign off on loosening (I then change base.yaml — only on your explicit written order) | Keep stricter until you explicitly need the headroom |
| **S08-1 / `require_local_authorization`** | Enable the mandate admission gate | Included in your §3.6 installation step when you decide to go live; until then it stays REPORT-ONLY (preserved finding) | Enable together with D-O1 installation |
| **D-O6** | — | CLOSED (previous stage) | — |

### 6.2 REPAIRS ALREADY COMPLETED (evidence preserved, 3/3 status intact)

* **D-O4** (closed 2026-12-25): shipped/generated config defaults to PAPER; persisted
  LIVE refused at boot with journal record; corrupted settings DB quarantined; unarmed
  defaults; restart-safety proven — 3 consecutive clean circles 360/0/10 ×3 + fast 313.
* **Section 06** fresh standalone audit (closed 2026-12-25): S06-1 XAUUSD-artifact
  cross-instrument serving defect found and repaired (fail-closed per instrument,
  independent paths proven unaffected); universe compatibility tests across Forex /
  gold / silver / indices / energy / crypto / commodities — 3 consecutive clean
  circles 466/0/21 ×3.
* Prior program Phases 1-6 (accepted): mandate guard wiring, S17-5 profile isolation,
  registers — 3/3 circles 749/0/20 ×3 + fast 313×3.
* No repair in this stage altered any mandate value, permission, or safeguard.

### 6.3 REMAINING ENGINEERING TASKS (blocked only on your approvals)

1. D-O5 alignment (table/digest for Option A, or authorized code steps for Option B).
2. D-O8 audit-DB anchoring implementation + regression tests (on your approval).
3. D-O7 fingerprint cross-binding consolidation (only if authorized).
4. Re-computation and installation support for the D-O1 digest (owner-performed; I
   verify afterwards on request).
5. S08-1 admission-gate activation verification (when you enable
   `require_local_authorization`).

### 6.4 EXTERNAL VERIFICATION BLOCKERS (unchanged, genuine)

* **Authentic MT5 terminal/account verification — BLOCKED**: no MT5 terminal or broker
  account exists in this environment. Mocks/fixtures are never treated as real-broker
  evidence; no order (not even demo) has been or will be submitted during audit.
* **Authentic Grok provider verification — BLOCKED**: `XAI_API_KEY` is unavailable. The
  provider is never substituted or invented; failed candidates stay rejected.
* **Release verdict: NOT READY — BLOCKED-external.** Full release readiness will not be
  claimed until both verifications are completed. LIVE stays disabled; no commit, push,
  or deployment has occurred; the working tree and all preserved evidence remain intact.

---

*Prepared from direct inspection of the production sources and live read-only queries
executed 2026-12-25. No value, permission, digest, or enforcement was changed in
producing this package.*
