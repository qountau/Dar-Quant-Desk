[CmdletBinding()]
param(
    [double]$HistoryYears = 0,
    [string]$TerminalPath = '',
    [string]$OutputPath = ''
)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Project venv is missing. Run scripts/windows/install.ps1 first.' }
if ($HistoryYears -lt 0) { throw 'HistoryYears must be zero or positive.' }
$args = @('-m','tools.mt5_local_bridge.verify','--history-years',[string]$HistoryYears)
if ($TerminalPath) { $args += @('--terminal-path',$TerminalPath) }
if ($OutputPath) { $args += @('--output',$OutputPath) }
Write-Host 'READ-ONLY VERIFICATION ONLY. The command attaches only to an already-running terminal. It never logs in or calls trade functions.'
& $python @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
