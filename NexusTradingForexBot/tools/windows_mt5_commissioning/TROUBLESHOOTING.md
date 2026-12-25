# Troubleshooting -- Windows MT5 Commissioning

## s00 preflight FAILs
- **"MetaTrader5 package missing"** → `pip install MetaTrader5` (64-bit Python required).
- **"production package not importable"** → run from the repo checkout; the
  launcher sets `PYTHONPATH=<repo>\src`. Ensure you cloned the full repository.
- **"NEXUS_ALLOW_LIVE is set"** → the package refuses to run by design.
  `Remove-Item Env:NEXUS_ALLOW_LIVE` and re-run.

## s01 connectivity FAILs (most common)
1. **Start MetaTrader 5 and log into your DEMO account first.** The tools
   attach to the running session; they never log in themselves.
2. Keep the terminal open and NOT showing a modal dialog (login, update,
   "invalid account" popups block the IPC channel).
3. In MT5: `Tools → Options → Expert Advisors → Allow algorithmic trading`
   does not need to be ON for reads, but the terminal must be fully started.
4. Multiple terminals installed? The adapter auto-discovers
   `terminal64.exe` (Program Files / registry). If yours is elsewhere, set
   `NSE_MT5_TERMINAL_PATH` to the full path of `terminal64.exe`.
5. Error `(-6, 'Terminal: Authorization failed')` → another process is
   attached to the terminal; close other Python/MT5 tools and retry.

## s02 account identity FAILs
- **"CONNECTED ACCOUNT IS A REAL-MONEY ACCOUNT"** → this is a deliberate hard
  stop. Log the terminal into the DEMO account and re-run. Commissioning must
  never run against real money.
- **fingerprint None warning** → some identity fields were unavailable;
  evidence still exports, but note it in the returned package.

## s03/s04 catalogue empty or tiny
- In MT5, `View → Symbols`: enable "Show all" / unhide the groups your broker
  offers. Some brokers serve the full list only after the Market Watch is
  populated once.
- A symbol with no specification is listed in `contract_spec_failures.csv`
  with its exact error — this is evidence, not a crash.

## s05 ticks stale / failed
- **Weekend / market closed**: ticks are legitimately old. The stage labels
  them stale instead of fabricating freshness. Re-run during the live session
  for fresh-tick evidence.
- A symbol that never ticks may be disabled server-side — the CSV records it.

## s06 bars anomalies
- "non-monotonic timestamps" / "OHLC integrity violation" rows are GENUINE
  FINDINGS — return the evidence as-is; Arena will analyse them.

## s07 scanner FAILs ("fed no ticks")
- Usually means the market is closed or nothing was structurally eligible.
  Check `csv/scanner_per_instrument.csv`: every instrument carries its state
  and rejection reason (e.g. `TRADE_DISABLED`, `BAD_CONTRACT_SIZE`,
  `NO_SPECS`). Return the evidence regardless — rejection reasons ARE results.

## s08 shadow pipeline
- **"champion artifact not found"** warning is EXPECTED on a fresh machine.
  Every instrument then honestly reports `MODEL_UNAVAILABLE` /
  `PROBS_UNAVAILABLE_DEGRADED` — no predictions are invented. This is the
  production behavior and correct commissioning output.
- **Tripwire non-empty = hard failure** — a mutation attempt was blocked and
  recorded. Return the evidence immediately; do not proceed to any later
  stage.

## s08b engine soak
- The soak launches the real engine with `--mode shadow`; the engine also
  starts its local web dashboard (default port). If the port is busy, close
  other instances first. The soak terminates the process when time is up.

## Returning evidence
- Zip the ENTIRE evidence directory (JSON + CSV + logs + manifest). Files are
  already redacted; double-check you are comfortable sharing
  `commissioning_report.md` — account login/server are masked.
