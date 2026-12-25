# PHASE C — Owner-decision preparation (2026-12-25)

## D-O1 — authorization_mandate_digest (PREPARED — owner inspection required)
Code reality: `execution/local_authorization.py` treats the digest as an OPAQUE
64-hex SHA-256 value supplied ONLY by the owner (`LiveExecutionAuthorization
.__init__` :87-91 validates the format; `arm_live` :151-161 requires presenting
the SAME digest plus exact typed phrases). The code itself never derives it.
Therefore the canonical payload is defined by procedure:

- **Tool (owner runs locally):** `python3 scripts/manual/compute_mandate_digest.py`
- **Canonical payload v1** (every field, exact order): mandate_version "1";
  owner "DAR_QUANT_DESK_OWNER"; phrase_approve_account "APPROVE DAR QUANT
  ACCOUNT"; phrase_arm_live "ARM LIVE"; risk_per_trade_pct 0.25;
  daily_loss_budget_pct 1.0; max_account_drawdown_pct 5.0;
  max_aggregate_open_risk_pct 0.75; max_effective_portfolio_leverage 2.0;
  max_concurrent_positions 3; max_entries_per_symbol_per_eat_day 30;
  max_entries_per_eat_day 10000; risk_day_timezone "Africa/Dar_es_Salaam";
  minimum_lot_must_not_override_risk_limit true; required_confirmation "ARM LIVE".
- **Serialization:** canonical JSON — UTF-8, sorted keys, separators (',',':'),
  no whitespace, no trailing newline → SHA-256 → lowercase hex.
- **Candidate digest for inspection only:** `e394433731008e282a80079904b903350c408c5a4aafe9dc110acd11597dea7e`
  (computed from YOUR approved table; NOTE it embeds the §E table values
  30/10,000 — if D-O5 resolves to 2/6, the payload/digest must be recomputed).
- **Authorizes:** binding live arming to this mandate + the locally approved
  account fingerprint + the typed phrases (READ_ONLY → LIVE_ARMED in-process).
- **Does NOT authorize:** placing orders by itself, changing risk limits,
  bypassing PAPER/SHADOW boundaries, arming across restart (authorization is
  process-local, armed_on_start=False), or arming an unapproved/changed account.
- **Owner adoption procedure:** inspect payload → run the tool yourself →
  if approved, write the digest into `execution.authorization_mandate_digest`
  and `execution.require_local_authorization: true` in YOUR config → runtime:
  approve account ("APPROVE DAR QUANT ACCOUNT") → arm (digest + "ARM LIVE").
- NOTHING was installed; the agent neither generated an owner digest for use
  nor approved anything.

## D-O5 — Entry-limit conflict (consumers + exact proposal)
**2/6 consumers (enforced TODAY, stricter):**
1. `configuration/mandate.py::resolve_risk_mandate()` — stricter-wins over
   APPROVED_TABLE(30/10,000) + owner YAML `configs/dar_quant_desk_mandate.yaml`
   (2/6) → effective 2/6, provenance recorded at every boot (executed).
2. `configuration/config.py:127-155` — RiskConfig defaults from that resolution.
3. `risk/risk_engine.py` — per-trade sizing/breakers read config.risk (2/6).
4. `risk/live_portfolio_authority.py:39-40` — `DAILY_ENTRY_LIMIT=6`,
   `INSTRUMENT_ENTRY_LIMIT=2` module constants, passed at :627-628 and :667.
5. `agents/risk_agent.py:35-46` — floor REJECT decisions use MANDATE fallback 2/6.
6. `database/fabric/durable_entry_counter.py` — durable counters enforce the
   passed caps (thread-storm pinned).
**30/10,000 consumers:** `mandate.py::APPROVED_TABLE` (comparison/divergence
recording only — never enforced directly); `strategy_research/schema_v2.py`
sri_consts (declared-data schema gate, unenforced); digest payload candidate.
**Override direction:** stricter-wins means the YAML 2/6 currently OVERRIDES
the §E table 30/10,000 everywhere effective. Risk Engine receives 2/6 via
config.risk AND via the authority constants — both agree.
**Exact proposed configuration for decision (nothing changed):**
- Option A (ratify current): declare YAML 2/6 authoritative; §E text corrected
  by owner; authority constants stay. Digest payload v1 recomputed with 2/6.
- Option B (ratify table): owner edits their mandate YAML to 30/10,000
  (agent NEVER writes that file) or authorizes removing stricter-wins for
  these two fields AND aligning risk_agent/authority constants (code change
  requiring explicit authorization). Digest payload v1 already matches 30/10000.
- max_total_exposure 1-vs-3 (RGC-001) remains part of this decision.

## D-O7 — Authorization defaults + dual fingerprints (inspection, no weakening)
- Defaults (verified by pin): `require_local_authorization=False`,
  `authorization_mandate_digest=""`, `live_arming_enabled=False`,
  `auto_arm=False` (D-O4) → library default boots are PAPER, unarmed,
  digest-gated OFF — but the LocalAuthorizationAdapter deny-all boundary is
  only INSTALLED when the flag is true (S08-1/D-O1). Shipped dar_quant_desk
  YAMLs set it true.
- 64-hex fingerprint (`execution/local_authorization.py:35-64`): sha256 over
  the FULL account+terminal identity tuple (login, server, trade_mode,
  currency, terminal path, company) — protects the live ARMING boundary
  (approve/arm only the exact observed account; change ⇒ instant disarm).
- 12-hex fingerprint (`agents/execution_mode.py:29-34`): sha256(login:server)
  truncated — protects the AGENTS control-plane mode switch (approval of an
  account for agent-initiated mode changes; disarm-on-change).
- Why two: they guard DIFFERENT transitions (broker-mutation arming vs agent
  mode switching) built in different subsystems; today an approval in one does
  NOT bind the other (no cross-binding exists — a gap, not a weakening).
- Recommendation (owner): consolidate onto the 64-hex scheme with an explicit
  migration; do not weaken either boundary. No change made.

## D-O8 — Audit database authority + unintended-write analysis
- Authoritative store: `AuditRepository` — URL resolved by
  `resolve_audit_db_url` (audit_repository.py:208): explicit config provider →
  `NEXUS_AUDIT_DB` env → persisted provider (PG or SQLite) → default
  `sqlite:///artifacts/audit.db`. BUG-149 anchors relative paths to the
  runtime workspace for FROZEN builds; **for source (non-frozen) runs
  `get_runtime_workspace()` == Path.cwd()** — so a source run launched from an
  arbitrary directory writes audit evidence to `<that cwd>/artifacts/audit.db`
  (verified by code read :419-455; documented as intended for repo-root runs).
  ⇒ YES, evidence can land in an unintended database in non-frozen runs.
  Loss-on-recovery: async queue + dead-letter store (S13/S16 pinned durability;
  repo._queue.join + flush_pending seams); no loss found in tests.
- Recommendation (owner): anchor non-frozen runs to the repo/data root
  (one-line change, but it RELOCATES existing evidence paths — hence the
  decision is yours). No change made.

## D-O9 — Stub/placeholder sweep (production-reachable)
- `adapters/mt5/mcp_adapter.py` NotImplementedError on broker MUTATIONS — BY
  DESIGN (read-only adapter refuses writes; a safety feature, retained).
- `database/drivers/base.py:474` — abstract methods (legitimate).
- "dummy" hits — tensor warmup inferences (legitimate).
- No production-reachable incomplete implementation found in src/nexus_scalp.
- Known retained items: `.grok_stub` test artifacts in repo root (harmless,
  agent-repairable fixture path — queued); external dependencies remain
  BLOCKED as always (MT5 terminal, Grok API).
