# ── DAR QUANT DESK · Trading Floor launcher ────────────────────────────────
# Usage:  .\start_trading_floor.ps1        (from this folder, after `git pull`)
# Builds the dashboard if missing, then starts the API on http://localhost:8080
# Paper mode by default. NOTHING here ever arms live trading automatically.
# ----------------------------------------------------------------------------
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# 1) Python deps (idempotent; safe to re-run)
if (-not (Test-Path ".venv")) { python -m venv .venv }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
& $py -m pip install -q -r requirements.txt

# 2) Dashboard build (only if dist is missing/stale)
$dist = "nexus-prototypes\dist\index.html"
if (-not (Test-Path $dist)) {
    Write-Host "[build] dashboard dist missing - running npm build..." -ForegroundColor Yellow
    Push-Location nexus-prototypes
    npm install --silent; npm run build
    Pop-Location
}

# 3) Local auth token (printed for YOUR browser only; override via $env:NSE_WEB_AUTH_TOKEN)
if (-not $env:NSE_WEB_AUTH_TOKEN) {
    $env:NSE_WEB_AUTH_TOKEN = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N").Substring(0,8)
    Write-Host "[auth] generated local session token (not a secret store - set NSE_WEB_AUTH_TOKEN to pin one)" -ForegroundColor Yellow
}

# 4) Runtime env: PAPER mode, real sqlite state, built dashboard
$env:PYTHONPATH = "src"
if (-not $env:NEXUS_TF_MODE)         { $env:NEXUS_TF_MODE = "paper" }
if (-not $env:NEXUS_TRADING_FLOOR_DB){ $env:NEXUS_TRADING_FLOOR_DB = "artifacts\trading_floor.db" }
$env:NEXUS_ALT_UI_DIR = (Resolve-Path "nexus-prototypes\dist").Path

Write-Host ""
Write-Host "  TRADING FLOOR starting on http://localhost:8080" -ForegroundColor Cyan
Write-Host "  Dashboard : http://localhost:8080/alt?token=$($env:NSE_WEB_AUTH_TOKEN)"
Write-Host "  Mode      : $env:NEXUS_TF_MODE   (LIVE requires the full gate chain - see docs/DEPLOY.md)"
Write-Host ""

& $py -c "import uvicorn; from nexus_scalp.web.server import create_app; uvicorn.run(create_app(), host='0.0.0.0', port=8080)"
