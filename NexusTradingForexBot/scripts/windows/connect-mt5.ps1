[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Project venv is missing. Run scripts/windows/install.ps1 first.' }
# The supervisor discovers and attaches only to already-running terminal processes.
& (Join-Path $PSScriptRoot 'start.ps1')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$deadline = (Get-Date).AddSeconds(45)
do {
    Start-Sleep -Seconds 2
    try {
        $response = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/bridge/terminals' -TimeoutSec 3
        $connected = @($response.terminals | Where-Object { $_.state -eq 'CONNECTED_UNAPPROVED' -and $_.account.account_fingerprint })
        if ($connected.Count -gt 0) {
            $connected | ForEach-Object {
                Write-Host "Read-only terminal attached: broker=$($_.account.broker) server=$($_.account.server) identity=$($_.account.account_fingerprint.Substring(0,12))… approval=$($_.account.account_approval)"
            }
            Write-Host 'New account identities remain PENDING_LOCAL_APPROVAL. No login, account switch, or broker mutation was performed.'
            exit 0
        }
    } catch { }
} while ((Get-Date) -lt $deadline)
throw 'BLOCKED: no verified read-only MT5 evidence arrived. Open the intended terminal manually; this script will not launch or log into it.'
