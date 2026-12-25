# Windows MT5 Commissioning Package (READ-ONLY)

**Purpose.** Controlled two-environment verification ordered by the owner
(2026-12-25). Your MT5 terminal runs on YOUR Windows computer; this repository
lives in the Linux Arena workspace. This package lets YOU run the real,
read-only MT5 verification on Windows and return a self-contained evidence
directory to Arena for analysis.

**What this is NOT.** It is not a simulated trading robot. Every stage
exercises the ACTUAL production modules of this repository:
`DirectMT5Adapter`, `MultiInstrumentScanner` + `scanner_integration`
(`build_scanner` / `govern_universe` / `scan_and_feed`), `BrokerSpec`,
`ScalpFeatureEngine`, `SignalPolicy`, `ExecutionMode.SHADOW`,
`local_authorization.account_fingerprint`, and the S06-1 model
instrument-binding gate.

## Safety guarantees (first-stage tests are READ-ONLY)

- **No broker mutation is possible.** All adapter access goes through the
  package's `ReadOnlyBrokerGuard`: a strict method whitelist; every known
  mutation method (`send_order`, `execute_market_order`, `write_market_order`,
  `modify_position`, `close_position`, `cancel_*`, ...) is refused and any
  attempt is recorded in a tripwire that FAILS the run.
- **No credentials.** The tools attach to your ALREADY RUNNING, ALREADY
  LOGGED-IN terminal (`mt5.initialize()` without credentials, exactly like
  the production engine). You are never asked for passwords in code or chat.
- **No LIVE / no arming / no digest.** The config is forced in memory to
  `SHADOW` mode with `live_arming_enabled=false` and an empty digest;
  `NEXUS_ALLOW_LIVE` in the environment REFUSES the run. No configuration
  file is ever written.
- **Redaction.** Account login/server are redacted in every exported file;
  the production 64-hex account fingerprint is exported instead. Windows
  user names inside paths are redacted.
- **Honest provenance.** Every stage JSON is stamped `AUTHENTIC_MT5` (real
  broker data) or `FIXTURE` (offline). The report states explicitly which
  tests were authentic and which were offline. Offline results are NEVER
  presented as broker evidence.

## Required dependencies (Windows)

1. Windows 10/11 with your MetaTrader 5 terminal installed and **logged into
   your DEMO account** (terminal running).
2. Python 3.11+ (64-bit) from python.org.
3. `pip install MetaTrader5` (the launcher does this automatically if missing).
4. Project dependencies installed once: `pip install -r requirements.txt`
   (torch is optional for the read-only stages; stages report
   MODEL_UNAVAILABLE honestly when it is missing).

## How to run (Windows)

```powershell
cd <your repo checkout>\NexusTradingForexBot\tools\windows_mt5_commissioning
Set-ExecutionPolicy -Scope Process Bypass   # if PowerShell blocks the script
.\Invoke-NexusCommissioning.ps1
```

Options:

```powershell
.\Invoke-NexusCommissioning.ps1 -PerClass 5        # more symbols per asset class
.\Invoke-NexusCommissioning.ps1 -FullUniverse      # tick-test EVERY tradable symbol
.\Invoke-NexusCommissioning.ps1 -EngineSoakSeconds 120  # optional bounded full-engine SHADOW soak (max 900s)
```

Or without PowerShell:

```powershell
set PYTHONPATH=<repo>\src
python run_all.py --evidence <evidence dir>
```

## What each stage does

| Stage | What it verifies | Production seam used |
|---|---|---|
| s00_preflight | Python env, deps, config load, evidence dir writable | `AppConfig.load_from_yaml` + forced safe runtime config |
| s01_connectivity | Attach to the running, logged-in terminal | `DirectMT5Adapter.connect()` |
| s02_account_identity | Terminal identity FIRST, then redacted account identity + DEMO check (REAL account = loud FAIL) | `account_fingerprint` (production 64-hex) |
| s03_symbol_catalogue | COMPLETE broker catalogue — every symbol the broker serves (Forex, gold, silver, indices, energy, commodities, crypto, other), never the old fixed pair list | `get_symbol_catalog` + `instrument_class` |
| s04_contract_specs | Per-instrument contract specs + scanner eligibility + REJECTION REASONS | `get_symbol_snapshot` + `MultiInstrumentScanner.discover()` |
| s05_ticks | Real ticks across every offered asset class; timestamps + freshness vs UTC now | `get_broker_tick` / `get_last_tick` |
| s06_historical_bars | Real OHLC history on mandate timeframes M1/M5/M15/H1; ordering + OHLC integrity | `get_rate_history` / `get_historical_bars` |
| s07_universe_scanner | Full-universe scanner: discovery → govern_universe → scan_and_feed cycles; per-instrument states + isolation | `build_scanner` / `govern_universe` / `scan_and_feed` |
| s08_shadow_pipeline | Adapter tick → production features → model compatibility (S06-1 binding) → HONEST NO_TRADE reasons; SHADOW boundary + empty tripwire | `ScalpFeatureEngine.compute_from_bars`, `BrokerSpec`, `SignalPolicy.evaluate_probabilities`, `artifact_serves_symbol` |
| s08b_shadow_engine_soak | Optional: boots the REAL engine `--mode shadow` for N seconds; harvests SHADOW_BOUNDARY / ORDER_MUTATION_SUPPRESSED evidence | production CLI `start --mode shadow` |
| s09_report | Readable report + summary with the provenance statement | — |

## Expected evidence directory (return this to Arena)

```
commissioning_evidence_<timestamp>/
  commissioning_report.md        <- readable report (start here)
  commissioning_summary.json
  manifest.json                  <- file hashes + guard tripwire + read-call counts
  s00_preflight.json ... s09_report.json
  csv/broker_symbol_catalogue.csv
  csv/contract_specifications.csv
  csv/tick_provenance.csv
  csv/historical_bars_provenance.csv
  csv/scanner_per_instrument.csv
  csv/shadow_pipeline_chain.csv
  logs/commissioning.log
  logs/engine_shadow_soak.log    <- only when the soak was requested
```

Zip the whole directory and return it to Arena. Every file is redacted and
provenance-labelled.

## Offline selftest (Arena/Linux — already executed here)

```bash
PYTHONPATH=src python3 tools/windows_mt5_commissioning/run_all.py \
    --selftest --evidence /tmp/nexus_commissioning_selftest
```

This uses a FIXTURE adapter, is stamped FIXTURE everywhere, and is NEVER
broker evidence. It exists so the package itself can be tested without a
terminal. The repo test-suite additionally pins the package's safety
properties (`tests/unit/test_windows_commissioning_package.py`).

## Phase 6 boundary (owner order)

No broker order is prepared or submitted by this package. A controlled DEMO
order test plan is a SEPARATE stage, prepared only after authentic read-only
MT5 and SHADOW verification pass, and requires the owner's explicit approval.
