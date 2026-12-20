# Local Windows MT5 data workflow (multi-broker, demo-only)

Status: scaffold/workflow notes. No Windows MT5 terminal was reachable from the Linux build workspace, so no broker history has been downloaded or treated as test data.

## Safety and isolation

- Run the MT5-facing bot on the user's Windows VPS during the broker's actual market hours, with a separate terminal, config and bot process per broker. Keep each terminal in its own install/data folder and use **DEMO/PAPER only**.
- Schedule and display times in `Africa/Dar_es_Salaam` (EAT, UTC+3, no DST). Store event timestamps in UTC internally; convert broker/server timestamps to UTC using a measured, broker-specific offset, then render schedules, logs and reports in EAT. Do not assume broker server time equals EAT or use a fixed offset if the broker changes it seasonally.
- Target availability is approximately Monday 00:00–01:00 EAT through Saturday 00:00–01:00 EAT, but broker session/trading-hours data is authoritative. Reconcile actual open sessions on startup. No weekend holding: stop entries ahead of Friday close and close or protect open positions before the broker's weekly close.
- Block entries during each broker's daily rollover and widened-spread periods. Apply separate configured spread limits to Asia, London, New York and overlap profiles. Until the rollover intervals and per-profile limits are explicitly populated, entries must fail closed.
- Block high-impact US CPI, NFP, FOMC and ECB events using a verified calendar converted to EAT. If the calendar is stale, unavailable or cannot identify an event/time, block entries rather than treating the period as clear. The blackout lead/lag windows still need values.
- Health check every 2 minutes. A supervisor may restart a crashed bot/terminal only after recording the failure and reconciling broker positions and recent history; a disconnect halts new entries and raises an alert. Restart must not replay/duplicate an order. Require server-accepted stop loss and take profit on every order; reject the order if either protection is refused.
- Never put a password in YAML, source, command-line arguments, chat, or logs. Use the terminal's saved demo login or a process-scoped environment variable when a future broker runner explicitly needs it. Do not share terminal data folders between brokers.
- Each broker gets its own namespace below `data/raw/<broker-id>/`. Do not merge feeds: symbol names, history, spreads, server time and fills can differ.
- The actual symbol for a canonical instrument must be confirmed against that broker terminal's Market Watch/symbol list. Nexus' MT5 adapter has a broker symbol resolver, but record the resolved name per terminal rather than assuming a suffix or silently accepting an ambiguous match.
- M1 and M5 are separate captures. The symbol list and broker cost inputs are still unset; leave trading disabled until these are configured.

## Prerequisites on Windows

1. Install Python 3.11 x64 and create the project venv from this checkout (or copy the project to the PC first):

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -e ".[dev]"
   ```

2. Install/open the broker's official MetaTrader 5 terminal and log in to the demo account. Confirm the account and server in the terminal UI before running any capture. The official `MetaTrader5` Python module is Windows-bound; this Linux workspace cannot use it to reach the user's PC.
3. In each isolated PowerShell session set only that terminal path (these are examples, not real broker paths):

   ```powershell
   $env:NSE_MT5_TERMINAL_PATH = 'C:\BrokerA MT5\terminal64.exe'
   ```

   Nexus `DirectMT5Adapter` recognizes `NSE_MT5_TERMINAL_PATH`. The current `nexus data-fetch` CLI attaches to the terminal and does not take an account/password argument; therefore the correct demo login must already be active in that terminal. It fetches the broker's own history and disconnects after the request.

## Discover and record each broker's symbol names

For each broker terminal, inspect **Market Watch → Symbols** (or run a local MT5 `symbols_get()` inventory utility once the Windows runner is available). For each canonical symbol, record the exact tradeable terminal symbol in that broker's profile, e.g. `EURUSD -> EURUSD.a`; the example suffix is illustrative only. If more than one match exists, require an explicit operator choice. Never infer a mapping from another broker.

## Capture bars without overwriting another broker's feed

Run once per broker and per canonical symbol/timeframe. Substitute the real broker ID and the exact terminal symbol discovered above:

```powershell
nexus data-fetch `
  --symbol EURUSD.a `
  --timeframe M1 `
  --count 100000 `
  --out data/raw/broker-a/EURUSD_M1.parquet

nexus data-fetch `
  --symbol EURUSD.a `
  --timeframe M5 `
  --count 100000 `
  --out data/raw/broker-a/EURUSD_M5.parquet
```

The CLI normalizes the returned OHLCV bars and saves a Parquet file with a UTC time column and the MT5 bar `spread` field. It caps a request at 100,000 bars; use repeated, non-overlapping date-range exports for longer windows rather than assuming the terminal has every requested bar. Enable sufficient chart history in MT5, then verify the printed row count and UTC span. Preserve the original broker name in the output directory and in the run manifest.

Repeat in a separate terminal-bound process for broker B, changing both `NSE_MT5_TERMINAL_PATH` and the output namespace, for example `data/raw/broker-b/`.

## Dataset handoff and cost gates

- Keep a copy/hash of each raw capture and a manifest with broker ID, terminal path label (not credentials), account mode (`DEMO`), canonical and resolved symbols, timeframe, UTC span, row count, capture time, and software version.
- Nexus' existing dataset builder accepts one bars file per invocation. Example after capture:

  ```powershell
  nexus model-dataset-build `
    --bars data/raw/broker-a/EURUSD_M1.parquet `
    --symbol EURUSD `
    --timeframe M1 `
    --schema scalp_v1
  ```

  Confirm the output schema/feature version before training; keep broker datasets separate through validation and replay.
- The bar spread is not a complete transaction-cost model. Before any profitability claim, provide each broker/symbol's commission (round-turn basis), slippage assumptions, contract/tick values, and minimum stop distance. Measure spread from that broker's own feed; test base costs and **2× every cost component**. Reject a setup if it fails at 2× costs. Do not substitute the repository's generic calibration for broker-specific facts.
- This workflow does not fetch economic-calendar news, does not certify a strategy, does not make live orders, and does not prove profitability. The higher-priority news block and all entry gates must fail closed when local inputs are unavailable.

## Current blockers / next local actions

1. The schedule is now `Africa/Dar_es_Salaam` (EAT, UTC+3, no DST) and follows each broker's actual trading sessions; it is not the earlier Europe/Paris 08:00–17:00 proposal.
2. Confirm the first broker's name and demo terminal path locally; subsequent brokers can use the same per-terminal pattern. The earlier answer requested automatic suffix discovery; discovery can enumerate candidates, but the operator must resolve ambiguous names.
3. Provide the symbol universe and per-session spread limits, daily rollover block interval, and high-impact-news blackout lead/lag windows. Until these are explicitly set, entries must remain disabled.
4. Capture broker-specific M1/M5 data on Windows and supply historical commission/slippage/minimum-stop assumptions. Until those inputs exist, do not run train/validation/replay as evidence of profitability.
