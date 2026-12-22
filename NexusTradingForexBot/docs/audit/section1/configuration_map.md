# SECTION 1 — Configuration Chain Map (VERIFIED, 2026-12-22)

Evidence labels per mandate G. Every claim below was traced in source during
Circle 1 and re-verified by the repairs' regression tests
(`tests/unit/test_config_startup_section1.py` + neighbours).

## 1. Precedence chain (definition → consumption)

```
CLI flags (--mode/--symbol, BUG-148 highest)            [live_engine boot]
  > settings DB rows (%LOCALAPPDATA%\NexusScalpEngine\databases\app_settings.db)
      [PersistentConfigStore.get_all — authoritative at boot (§68)]
  > NSE_-prefixed environment variables                   [pydantic-settings]
  > YAML (live.yaml / configs/base.yaml)                  [AppConfig.load_from_yaml]
  > code defaults (mandate-resolved — see below)          [config.py / _empty_values]
```

- **Boot chain (VERIFIED)** `live_engine.py:914-1040`: `load_settings_service`
  → `RuntimeConfigStore(PersistentConfigStore, bootstrap)` (persist/restore
  across restarts) → `migrate_legacy_yaml` → secret-store telegram creds →
  mode precedence (BUG-148) → `align_adapter_to_boot_mode` (BUG-212) →
  local-auth adapter (LIVE writes guarded, disarmed at boot).
- **Env > YAML (REPAIRED, was silently wrong)**: `load_from_yaml` passed YAML
  as explicit pydantic init kwargs, which BEAT env vars despite the documented
  precedence. Now the loader drops YAML keys that an `NSE_*` var also sets and
  lets the env source fill them (same validators). Covered by
  `test_conflicting_sources_env_beats_yaml`.
- **Snapshots (VERIFIED)**: `build_runtime_configuration` (runtime_config.py)
  assembles immutable `RuntimeConfiguration` snapshots atomically — invalid
  updates are refused whole (`test_invalid_values_are_refused_atomically`),
  previous good values survive.

## 2. Risk mandate (mandate E) — effective values

| Key | Effective | Source of effective value |
|---|---|---|
| risk_per_trade_pct | 0.25 | mandate: table + YAML agree |
| daily_loss_budget_pct | 1.0 | mandate: table + YAML agree |
| max_account_drawdown_pct | 5.0 | mandate: table + YAML agree |
| max_aggregate_open_risk_pct | 0.75 | mandate: table + YAML agree |
| max_effective_portfolio_leverage | 2.0 | mandate: table + YAML agree |
| max_concurrent_positions | 3 | mandate: table (owner resolved 1-vs-3) |
| max_entries_per_symbol_per_eat_day | **2** | mandate: **stricter_wins**(table 30 vs YAML 2) |
| max_entries_per_eat_day | **6** | mandate: **stricter_wins**(table 10,000 vs YAML 6) |
| risk_day_timezone | Africa/Dar_es_Salaam | mandate: YAML precedence |

Resolution lives in `src/nexus_scalp/configuration/mandate.py`
(`resolve_risk_mandate`): every field records provenance and the two entry-cap
divergences are RETURNED, never silently changed. Effective values flow to:
`RiskConfig` (config.py), `_empty_values()`/`RiskSnapshot` (runtime_config.py),
`RiskEngine`/`OrderManager` (`MAX_TOTAL_EXPOSURE = 3`, both modules, drift-guard
`test_exposure_constant_sync.py`).

## 3. Instrument universe (mandate D) — dynamic, broker-discovered

```
broker catalogue (_raw_symbols)                          [multi_scanner.discover]
  -> structural eligibility (NO_SPECS / TRADE_DISABLED /
     BAD_CONTRACT_SIZE / BAD_DIGITS = legitimate gates)  [_structural_eligibility]
  -> explicit operator scope (execution.enabled_symbols; empty = NONE)
     applied LOUDLY: reason OPERATOR_RESTRICTED + WARN + report
  -> fold-dedupe (symbols_match) -> ACTIVE universe
  -> govern_universe: write-back to execution.enabled_symbols (D-34
     ticket-matching contract: canonicals + broker spellings) and
     injection into the policy symbol gate (prevents XAUUSD-only reversion)
```

- Default scope is **empty** (`ExecutionConfig().enabled_symbols == []`) — the
  historical XAUUSD-only default and the hardcoded nine-pair fallback are GONE.
- A non-empty `enabled_symbols` is an auditable operator restriction; it never
  silently overrides the catalogue (`test_discover_enumerates…`).
- Gold/XAUUSD can never be excluded by historical configuration (asserted in
  `test_govern_universe_injects_catalogue_into_policy`).
- Hard cap `multi_symbol.max_instruments` (default 512) = enumeration safety,
  not a scope.

## 4. PAPER / SHADOW / LIVE

- Default mode is **PAPER** (`ExecutionConfig().mode`, snapshot default,
  `test_mode_default_is_paper_never_silent_live`).
- `build_scanner` maps SHADOW/DRY/REPLAY → scanner "shadow" mode; LIVE requires
  the arming chain (BUG-212 adapter alignment + local-auth guard + typed
  ARMA LIVE per configs/base.yaml comments) — verified in Section 0 boot trace.
- **PRE-EXISTING CONTRADICTION (recorded, not resolved)**: the packaged
  template `configs/base.yaml` is `mode: "LIVE"` per owner instruction
  2026-12-21 (commit a55ede6), while
  `test_healthfix_config_bootstrap.py:78` asserts the repair template "must
  never default to LIVE". Proven pre-existing at d683a78 (pristine tree,
  same failure). Left untouched for an owner ruling — neither the test nor the
  template was weakened.

## 5. Grok (xAI) configuration (mandate F)

`GrokConfig` (config.py): `api_base_url=https://api.x.ai/v1`,
`responses_path=/v1/responses`, `api_key_source=env:XAI_API_KEY` (or
`secret_store`), `model` configurable with NO assumed default.
`resolve_credential()` returns honest states —
`BLOCKED_MISSING_MODEL` / `BLOCKED_MISSING_CREDENTIAL` / `CONFIGURED` — and
never fabricates a credential or response (4 tests). The research workflow
itself is a future section; this section delivers the config surface only.

## 6. Provenance (D3)

`RuntimeConfiguration.field_provenance` maps every critical key to its source:
`env:NSE_*` > `yaml:<path>` > `mandate:<…>` > `code_default` >
`settings_db_or_ui_override` (honest combined label — the settings DB and UI
share one write path). The boot log line `runtime_config.provenance …` carries
the per-key sources (the owner's proof artifact in
`logs/info/2026/12/2026-12-22.log`).
