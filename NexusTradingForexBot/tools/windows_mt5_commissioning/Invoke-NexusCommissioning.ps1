<#
.SYNOPSIS
    NexusTradingForexBot -- Windows MT5 READ-ONLY commissioning launcher.

.DESCRIPTION
    Runs the commissioning stages against YOUR logged-in MT5 terminal session
    (DEMO account). READ-ONLY: no orders, no position changes, no LIVE, no
    arming, no digests. No credentials are asked for or stored -- the tools
    attach to the already-running, already-logged-in terminal.

.EXAMPLE
    .\Invoke-NexusCommissioning.ps1
    .\Invoke-NexusCommissioning.ps1 -EngineSoakSeconds 120
    .\Invoke-NexusCommissioning.ps1 -FullUniverse -PerClass 5
#>
[CmdletBinding()]
param(
    [string]$PythonExe = "python",
    [string]$EvidenceDir = "",
    [int]$PerClass = 3,
    [switch]$FullUniverse,
    [int]$EngineSoakSeconds = 0
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = (Resolve-Path (Join-Path $here "..\..")).Path

if ([string]::IsNullOrWhiteSpace($EvidenceDir)) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $EvidenceDir = Join-Path $repo "commissioning_evidence_$stamp"
}

Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host " NexusTradingForexBot -- Windows MT5 READ-ONLY Commissioning" -ForegroundColor Cyan
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host "Repo:         $repo"
Write-Host "Evidence dir: $EvidenceDir"
Write-Host ""
Write-Host "SAFETY: this run CANNOT submit orders, modify positions," -ForegroundColor Yellow
Write-Host "arm execution, enable LIVE, or install digests. It attaches" -ForegroundColor Yellow
Write-Host "to your ALREADY RUNNING, ALREADY LOGGED-IN MT5 terminal." -ForegroundColor Yellow
Write-Host ""

# refuse if a LIVE-enabling variable is present
if ($env:NEXUS_ALLOW_LIVE) {
    Write-Host "REFUSED: NEXUS_ALLOW_LIVE is set in this environment." -ForegroundColor Red
    Write-Host "Remove it (Remove-Item Env:NEXUS_ALLOW_LIVE) and re-run." -ForegroundColor Red
    exit 1
}

# python present?
try {
    & $PythonExe --version
} catch {
    Write-Host "Python not found as '$PythonExe'. Install Python 3.11+ from python.org" -ForegroundColor Red
    Write-Host "or pass -PythonExe 'C:\Path\To\python.exe'." -ForegroundColor Red
    exit 1
}

# MT5 terminal running?
$term = Get-Process -Name "terminal64","terminal" -ErrorAction SilentlyContinue
if (-not $term) {
    Write-Host "WARNING: no running MT5 terminal process detected." -ForegroundColor Yellow
    Write-Host "Start MetaTrader 5 and log into your DEMO account first." -ForegroundColor Yellow
    Write-Host "The connectivity stage will fail honestly if it cannot attach." -ForegroundColor Yellow
}

# dependencies (Windows): MetaTrader5 + project requirements
Write-Host ""
Write-Host "[1/2] Ensuring Python dependencies (MetaTrader5 package)..." -ForegroundColor Cyan
& $PythonExe -c "import MetaTrader5" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing MetaTrader5 package (pip install MetaTrader5)..." -ForegroundColor Yellow
    & $PythonExe -m pip install MetaTrader5
}

$env:PYTHONPATH = Join-Path $repo "src"
$argsList = @(
    (Join-Path $here "run_all.py"),
    "--evidence", $EvidenceDir,
    "--per-class", $PerClass
)
if ($FullUniverse) { $argsList += "--full-universe" }
if ($EngineSoakSeconds -gt 0) { $argsList += @("--engine-soak-seconds", $EngineSoakSeconds) }

Write-Host ""
Write-Host "[2/2] Running commissioning stages s00..s09..." -ForegroundColor Cyan
& $PythonExe @argsList
$code = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
    Write-Host "COMMISSIONING RUN COMPLETE." -ForegroundColor Green
} else {
    Write-Host "COMMISSIONING RUN FINISHED WITH FAILURES (exit code $code)." -ForegroundColor Red
    Write-Host "Read the report and TROUBLESHOOTING.md." -ForegroundColor Red
}
Write-Host ""
Write-Host "Evidence package to return to Arena:" -ForegroundColor Cyan
Write-Host "  $EvidenceDir" -ForegroundColor Cyan
Write-Host "(zip the whole directory; it is self-contained and redacted)" -ForegroundColor Cyan
exit $code
