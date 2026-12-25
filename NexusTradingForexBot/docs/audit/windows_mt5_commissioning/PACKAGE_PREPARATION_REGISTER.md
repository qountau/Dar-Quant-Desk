# WINDOWS MT5 COMMISSIONING — PACKAGE PREPARATION REGISTER
# (Arena/Linux side, 2026-12-25)

Owner order: controlled two-environment verification. The MT5 terminal runs on
the owner's Windows computer; Arena (Linux) prepares the package; the owner runs
it read-only on Windows and returns the evidence directory to Arena.

**STATUS: PACKAGE COMPLETE AND VERIFIED OFFLINE. Authentic broker verification
has NOT yet run — no MT5 connection was attempted from Linux (owner order), and
none is claimed. Next step is the owner's Windows run.**

## 1. Inspection performed (production seams the package exercises)

| Component | File | Verdict |
|---|---|---|
| MT5 adapter | `adapters/mt5/mt5_adapter.py` (DirectMT5Adapter, 2809L) | Windows-ready: native `MetaTrader5` driver, auto terminal discovery (`NSE_MT5_TERMINAL_PATH`/Program Files/registry), `connect()` attaches to the ALREADY RUNNING logged-in session without credentials; read surface `get_terminal_state/get_account_snapshot/get_symbol_catalog/get_symbol_snapshot/get_broker_tick/get_rate_history/get_historical_bars/get_last_tick` |
| Broker interfaces | `ports/mt5_port.py`, `adapters/mt5/providers.py` (AccountSnapshot/SymbolSnapshot/BrokerTickSnapshot/RateBarSnapshot), `domain/models.py` (TickData/SymbolInfo/AccountInfo), `application/live/symbol_context.py` `BrokerSpec.from_symbol_info` | Ready; domain models are pydantic; snapshot dataclasses carry explicit availability/error fields (fail-honest, never fabricated) |
| Runtime configuration | `configuration/config.py` AppConfig.load_from_yaml; `configs/base.yaml` | Ready; package FORCES in-memory SHADOW/unarmed/empty-digest/empty-scope, never writes files |
| Scanner | `application/live/multi_scanner.py` + `scanner_integration.py` (`build_scanner/govern_universe/scan_and_feed`); `multi_symbol.py` (`owner_universe/probe_broker_spelling`); `instrument_class` | Ready AFTER WMT5-C1 repair (below) |
| Strategy pipeline | `signals/policy.py` `SignalPolicy.evaluate_probabilities` — probs None → honest NO_TRADE `PROBS_UNAVAILABLE_DEGRADED` | Ready |
| Logging | `observability/logging`; adapter `diagnostics_summary()` + connection state | Ready |
| SHADOW execution controls | `domain/enums.py:19` (SHADOW = live data, live prediction, NO execution); `decision_executor.py:330-360` BUG-212 boundary `SHADOW_OBSERVATION_ONLY`; `live_engine.py:1089` "SHADOW remains read-only even if an arm exists" | Ready — production contract, used as-is |
| Windows design review | engine_boot adapter selection (DirectMT5Adapter only on win32+native, BUG-148 mode boundary); BUG-130 connect retries; BUG-310 stale-attach release; `get_runtime_workspace` frozen/cwd semantics | Designed for Windows; no Linux-only blocker found in the commissioned paths |

## 2. Production defect FOUND by the selftest and REPAIRED (WMT5-C1, HIGH)

`multi_scanner._specs_dict()` collected a `contract_size` ATTRIBUTE, but EVERY
production adapter (DirectMT5Adapter, RemoteMT5GatewayAdapter, PaperAdapter)
returns the domain `SymbolInfo` model whose field is `trade_contract_size`
(`domain/models.py:90`) — no `contract_size` attribute exists. Consequence on
every real adapter: `_structural_eligibility` saw size 0 → `BAD_CONTRACT_SIZE`
→ **every broker instrument structurally ineligible → empty active universe at
boot** (`live_engine.py:2579-2621` uses this path). Invisible to the suite
because scanner tests used dict fixtures with a literal `"contract_size"` key.
Found entirely OFFLINE by the commissioning selftest using the REAL production
domain model — NOT by probing for a missing terminal.
**Repair (safely repairable, executed):** `_specs_dict` now binds
`trade_contract_size → contract_size` for both model and dict-transport rows
(`multi_scanner.py`, WMT5-C1 comments). The `BAD_CONTRACT_SIZE` gate itself is
UNCHANGED and still fails closed on a genuinely missing/zero size.
**Regression pins:** `tests/unit/test_scanner_specs_symbolinfo_binding_wmt5c1.py`
(5 tests: real SymbolInfo bound; dict alias bound; zero/missing still rejected;
scanner admits real-model instruments; zero-size instrument still
BAD_CONTRACT_SIZE). This repair is a name-binding fix, not a weakening.

## 3. Package created — `tools/windows_mt5_commissioning/`

- `Invoke-NexusCommissioning.ps1` — PowerShell launcher (env refusal on
  `NEXUS_ALLOW_LIVE`, python/dependency bootstrap, terminal-running check,
  evidence dir creation, clear next-step instructions).
- `run_all.py` — orchestrator s00..s09, per-stage JSON, manifest with SHA-256,
  guard tripwire hard-fail, `--selftest` (FIXTURE, Linux-runnable),
  `--full-universe`, `--per-class`, `--engine-soak-seconds` (max 900, Windows
  only), `--stop-on-fail`.
- `commissioning/common.py` — safety core: `ReadOnlyBrokerGuard` (whitelist
  only; NAME-level fail-closed; tripwire; blocklist covers the full production
  `_MUTATING_METHODS` surface), redaction (login→last-2, server→3+***,
  Windows/Linux user paths), provenance enum AUTHENTIC_MT5/FIXTURE/MOCK/
  HISTORICAL_EXPORT, `build_safe_config()` (SHADOW/unarmed/empty digest/empty
  scope, in-memory only), `assert_environment_safe()`, `EvidenceWriter`
  (JSON+CSV+logs+manifest), `FixtureBrokerAdapter` (FIXTURE-labelled, selftest
  only).
- `commissioning/adapter_factory.py` — authentic path = production
  `DirectMT5Adapter(account=None,password=None,server=None)` (attach to running
  logged-in terminal; NO credentials) wrapped in the guard; refuses authentic
  path off-Windows; fixture path only under `--selftest`.
- Stages: `s00_preflight` · `s01_connectivity` · `s02_account_identity`
  (terminal identity FIRST, production 64-hex fingerprint, redacted export,
  REAL-account = hard FAIL, DEMO confirmed) · `s03_symbol_catalogue` (COMPLETE
  broker catalogue, trade permissions, production `instrument_class`) ·
  `s04_contract_specs` (specs + scanner eligibility + REJECTION REASONS) ·
  `s05_ticks` (per-class selection from the REAL catalogue, timestamps,
  freshness vs UTC) · `s06_historical_bars` (M1/M5/M15/H1 ordering + OHLC
  integrity) · `s07_universe_scanner` (production build_scanner →
  discover → govern_universe with EMPTY operator scope = full dynamic universe →
  scan_and_feed ×3, per-instrument states + isolation) · `s08_shadow_pipeline`
  (tick → `BrokerSpec` → `ScalpFeatureEngine.compute_from_bars` → S06-1
  `artifact_serves_symbol` compatibility → honest `evaluate_probabilities(probs=
  None)` NO_TRADE reasons → SHADOW boundary + empty tripwire) ·
  `s08b_shadow_engine_soak` (optional production CLI `start --mode shadow`
  bounded soak, harvests SHADOW_BOUNDARY/ORDER_MUTATION_SUPPRESSED lines, FAILS
  on any arm-related line) · `s09_report` (readable report + summary with the
  explicit authentic-vs-offline statement).
- `README_COMMISSIONING.md` — commands, dependencies, expected outputs, safety
  guarantees, stage table, Phase-6 boundary statement.
- `TROUBLESHOOTING.md` — per-stage failure guidance (terminal not running,
  REAL-account stop, Market Watch, closed-market staleness, tripwire, etc.).

## 4. Linux-side verification executed (all green)

- Package safety suite `tests/unit/test_windows_commissioning_package.py` —
  **27/27**: every mutation + non-whitelisted member blocked & tripwired; guard
  blocklist ⊇ production `_MUTATING_METHODS`; redaction pins; safe-config pins
  (SHADOW/unarmed/empty digest/empty scope, config file bytes unchanged);
  `NEXUS_ALLOW_LIVE` refusal; no-credential pattern scan over all package
  sources; full FIXTURE selftest end-to-end (exit 0, all stages PASS/SKIPPED,
  provenance FIXTURE on every stage JSON, empty tripwire, report says
  "NEVER broker evidence" + "NO AUTHENTIC MT5 DATA").
- Mutation-impossibility proof against the REAL `DirectMT5Adapter` class
  behind the guard: **10/10 mutation methods blocked, tripwire=10, read
  whitelist intact**.
- Commissioning selftest runs (FIXTURE provenance, three complete runs):
  s00–s09 all PASS (s08b SKIPPED by design on Linux), rc=0.
- Affected regression wave after the WMT5-C1 production repair: **233/0/0**
  (scanner/interlink/catalogue-discovery/multi_symbol/config-startup/S13/live-
  runtime/universe-scheduling/S06-universe-compat + new WMT5-C1 + package
  suites), real profile untouched.
- Prior Section 06 gate + new suites combined: **498/0/21** — Section 06
  evidence remains green after the repair (evidence and 3/3 status preserved;
  the repair post-dates it and is regression-covered separately).
- User settings DB: 0 rows. `configs/live.yaml` untouched (sha 20d8e5eb…).
  HEAD `c214c77` unchanged. No commit/push/deploy/LIVE/orders/digest/mandate
  change.

## 5. What the owner must run on Windows (READ-ONLY, DEMO account)

```powershell
cd <repo>\NexusTradingForexBot\tools\windows_mt5_commissioning
.\Invoke-NexusCommissioning.ps1                    # standard run
.\Invoke-NexusCommissioning.ps1 -EngineSoakSeconds 120   # + real-engine SHADOW soak (optional)
```
Return to Arena: the entire `commissioning_evidence_<timestamp>/` directory
(zip). Arena will then (Phase 5) analyse the authentic evidence, identify real
failures, repair source code, add regression tests, and prepare an updated
package. **Authentic broker verification is NOT claimed until that evidence
has been returned and examined. Phase 6 (controlled DEMO order test) remains a
separate stage requiring the owner's explicit approval.**
