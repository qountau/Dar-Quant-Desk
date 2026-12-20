[CmdletBinding()]
param(
    [switch]$BridgeOnly,
    [switch]$SkipDependencyInstall
)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $repoRoot
if (-not $IsWindows -and $env:OS -ne 'Windows_NT') { throw 'MT5 read-only integration requires Windows.' }
$launcher = Get-Command py -ErrorAction SilentlyContinue
if ($launcher) { & py -3.11 --version } else { throw 'Python launcher with Python 3.11 x64 is required.' }
if (-not (Test-Path '.venv\Scripts\python.exe')) { & py -3.11 -m venv .venv }
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not $SkipDependencyInstall) {
    if ($BridgeOnly) {
        & $python -m pip install --upgrade 'MetaTrader5>=5.0.45' 'fastapi>=0.110,<1' 'uvicorn>=0.27,<1'
    } else {
        & $python -m pip install --upgrade -e '.[dev]'
    }
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed ($LASTEXITCODE)." }
}
& $python -c "import MetaTrader5; print('MetaTrader5 API import: OK')"
if ($LASTEXITCODE -ne 0) { throw 'Official MetaTrader5 Python package is not installed in .venv.' }
Write-Host 'Installed. No terminal was launched, no account was switched, and no credentials were requested.'
Write-Host 'Next: run .\scripts\windows\connect-mt5.ps1 after opening the intended terminal.'
