# Nexus Windows-local MT5 bridge (read-only first stage)

This component discovers **already-running** MT5 terminal processes and starts one isolated worker per terminal. Each worker attaches with the official `MetaTrader5` package without `login()`, account switching, or terminal launch. It captures active account/terminal facts using the canonical local-authorization fingerprint, actual symbol aliases/specifications/current ticks/sessions, all current positions and pending orders, recent historical orders/deals, and rolling broker tick/bar data for the nine approved Forex pairs. SQLite evidence is partitioned by fingerprint and records actual timestamps, retrieval windows, data quality and source provenance.

**Hard boundary:** the service has no order placement, modification, cancellation or close route; `trading_enabled` is always false. Newly observed account identities remain `PENDING_LOCAL_APPROVAL`; raw account login is not persisted or returned. Unknown/ambiguous symbols are not guessed, XAUUSD is not included, and no research data is synthesized. It does not authorize trading or prove strategy profitability.

## Prerequisites

- Windows 10/11, Python 3.11 x64, this project installed in `.venv`, and the official MetaTrader5 package available in that venv. The intended terminal must already be open and authenticated by the user; any account identity stays pending local approval.
- The bridge monitors all discovered terminals, keeps evidence separated by terminal and account fingerprint, and does not launch terminals or change account sessions.
- No broker password is requested, read, or stored by this integration.

## Start and auto-start

From the repository root, run once to check locally:

```powershell
.\.venv\Scripts\python.exe -m tools.mt5_local_bridge.bridge
```

It binds **only** to `127.0.0.1:8765`. The supervisor discovers running `terminal64.exe` / `terminal.exe` processes within about two seconds and starts/stops isolated read-only workers. It never opens a terminal or logs into an account. Use `scripts/windows/start.ps1`, `stop.ps1`, `restart.ps1`, `health-check.ps1` and `connect-mt5.ps1` for managed local lifecycle. The evidence database is stored below `%LOCALAPPDATA%\\Nexus\\mt5-bridge\\evidence\\`; per-terminal JSON heartbeat is sanitized and exposes only the masked login plus fingerprint.

Install the user-logon scheduled task (no admin elevation):

```powershell
.\tools\mt5_local_bridge\install-local-bridge.ps1
```

The task starts the monitor at interactive Windows logon; it waits for MT5 to be opened and does not launch or log in to a terminal. Remove it with:

```powershell
.\tools\mt5_local_bridge\install-local-bridge.ps1 -Uninstall
```

## Status endpoints

- `GET http://127.0.0.1:8765/health` — monitor health and discovered process/worker counts.
- `GET http://127.0.0.1:8765/api/bridge/terminals` — sanitized terminal/account mode and symbol inventory; no credentials.

The Vite dev server exposes the service through the relative `/mt5-bridge/` proxy path. Browser code must use the relative path, never a hard-coded localhost URL. On the Arena preview there is no Windows bridge, so it correctly remains offline.

## Visible status inside MT5

1. Copy `NexusBridgeStatus.mq5` into one terminal's `MQL5/Experts/Nexus/` folder.
2. Compile once in MetaEditor, then attach **NexusBridgeStatus** to a chart in each terminal. This one-time MT5 action is needed for an in-terminal status panel; the bridge cannot safely force-install/attach an EA without operator approval.
3. The Python worker writes `MQL5/Files/Nexus/bridge_status.txt` in that terminal's data folder. The panel shows broker, server, masked account identity, available approved-pair count and heartbeat age. Every account is read-only and pending local approval. The EA contains no trade request functions.

## READ_ONLY profile validation (configuration gate only)

```powershell
.\.venv\Scripts\python.exe -m tools.mt5_local_bridge.profile configs/mt5_demo/broker.example.yaml
```

The template validates the exact approved Dar limits: 0.25% risk/trade, 1% daily loss, 5% overall drawdown, 0.75% aggregate open risk, 2× leverage, three concurrent positions, six accepted entries/EAT day and two/instrument/EAT day. It requires READ_ONLY, exact nine-pair allowlist, XAUUSD disabled, no credentials/account switching, and live arming disabled. `ready: true` validates only read-only collection configuration; `entry_eligible` is always false. Unknown alias/session/news/spread/volatility/currency-cap/baseline facts are blockers, not guessed values.

## Evidence and history verification

Run `scripts/windows/verify-mt5-readonly.ps1` to attach read-only to an already-running terminal and persist an evidence report. `-HistoryYears N` requests actual broker ticks plus M1/M5/M15/H1 bars in one-day UTC chunks. Existing completed retrieval windows are skipped, duplicate ticks are idempotently deduplicated, and no-record windows/invalid bars/timestamp issues are reported. Multi-year download duration and coverage depend on the broker's actual retention and terminal availability; the tool never claims data it did not receive.

## Remaining integration boundary

This reader does not itself create local account approval or authorize a trading provider. Risk totals and EAT baseline remain blocked until actual evidence is composed with verified account-currency conversions and baseline recovery. Event-calendar and numeric spread/volatility policy remain unapproved/unavailable. Do not remove the LiveEngine deny-all guard or release latch until the entire runtime path is integrated and verified.
