[CmdletBinding()]
param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Project venv is missing. Run scripts/windows/install.ps1 first.' }
$pidPath = Join-Path $env:LOCALAPPDATA 'Nexus\mt5-bridge\bridge.pid'
$logDir = Split-Path -Parent $pidPath
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (Test-Path $pidPath) {
    $oldPid = 0
    [int]::TryParse((Get-Content $pidPath -Raw), [ref]$oldPid) | Out-Null
    if ($oldPid -gt 0 -and (Get-Process -Id $oldPid -ErrorAction SilentlyContinue)) {
        Write-Host "MT5 read-only bridge already running (PID $oldPid)."
        exit 0
    }
    Remove-Item $pidPath -Force -ErrorAction SilentlyContinue
}
$proc = Start-Process -FilePath $python -ArgumentList @('-m','tools.mt5_local_bridge.bridge') -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'bridge.out.log') -RedirectStandardError (Join-Path $logDir 'bridge.err.log')
Set-Content -Path $pidPath -Value $proc.Id -NoNewline
$deadline = (Get-Date).AddSeconds(20)
do {
    Start-Sleep -Milliseconds 500
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
        if ($health.read_only -and -not $health.trading_enabled) {
            Write-Host "Read-only bridge healthy on loopback (PID $($proc.Id)); discovered terminals: $($health.terminal_count)."
            exit 0
        }
    } catch { }
} while ((Get-Date) -lt $deadline)
throw 'Bridge did not become healthy. Inspect %LOCALAPPDATA%\Nexus\mt5-bridge\bridge.err.log.'
