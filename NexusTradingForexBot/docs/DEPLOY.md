# DEPLOY — how new code reaches your machine

GitHub (`qountau/Dar-Quant-Desk`, branch `main`) is the single delivery pipe for
**code**. Your machine is where code **runs** and where **state** lives. Git moves
one and never the other.

| Travels through git | NEVER travels through git (stays on your machine) |
|---|---|
| agents, web API, CLI, adapters | `artifacts/trading_floor.db` (trades, mode, approvals) |
| dashboard source + Backtest Lab / Execution Mode UI | `data/raw/*.parquet`, any market data |
| tests, docs, this launcher | `configs/` + your account fingerprint approval |
| | `.env` keys, MT5 terminal connection, live-armed state |

## First time on a machine

```powershell
git clone https://github.com/qountau/Dar-Quant-Desk.git
cd Dar-Quant-Desk\NexusTradingForexBot

# bring your private runtime state from your existing tree (gitignored on purpose)
Copy-Item C:\Users\qount\NexusTradingForexBot\configs   .\configs   -Recurse -Force
Copy-Item C:\Users\qount\NexusTradingForexBot\data      .\data      -Recurse -Force
Copy-Item C:\Users\qount\NexusTradingForexBot\artifacts .\artifacts -Recurse -Force

.\start_trading_floor.bat      # installs deps, builds dashboard, starts API :8080
```

Open the dashboard URL the launcher prints (`/alt?token=...`) → Trade Desk shows
**◆ EXECUTION MODE** and **◆ BACKTEST LAB** at the top.

## Every time after (this is the whole update loop)

```powershell
cd Dar-Quant-Desk\NexusTradingForexBot
git pull                         # ← new code takes effect here
.\start_trading_floor.bat        # rebuilds dashboard only if needed, restarts API
```

Restart is required (Python loads code at startup). Your state survives: the DB
keeps trades/lessons, the execution mode stays where you set it, and LIVE stays
disarmed until you complete the gate chain yourself.

## Verifying an update landed

1. `git log --oneline -1` shows the new commit (latest at time of writing: `25ad6da`).
2. `python -m pytest tests/unit/test_trading_floor_agents.py -q` → all green.
3. Dashboard → Trade Desk → the Execution Mode / Backtest Lab panels are visible.
4. `GET /api/agents/execution/mode` with your token returns `200` + gate checklist.

## Going live (only ever by hand)

PAPER → MT5 DEMO → LIVE buttons in the Execution Mode panel. LIVE additionally
requires: MT5 terminal running → approve the account fingerprint shown →
type exactly `ARM LIVE` → set `live_arming_enabled: true` in
`configs/dar_quant_desk_runtime.yaml` (or `NEXUS_ALLOW_LIVE=1`). Account change
auto-disarms. Every transition is audited in the event log.
