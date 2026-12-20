[CmdletBinding()]
param([switch]$Json)
$ErrorActionPreference = 'Stop'
try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 5
    $terminalState = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/bridge/terminals' -TimeoutSec 5
    $report = [ordered]@{
        status = if ($health.platform_supported -and $health.read_only -and -not $health.trading_enabled) { 'PASS' } else { 'BLOCKED' }
        platform_supported = [bool]$health.platform_supported
        read_only = [bool]$health.read_only
        trading_enabled = [bool]$health.trading_enabled
        terminal_count = [int]$health.terminal_count
        worker_count = [int]$health.worker_count
        terminals = $terminalState.terminals
    }
    if ($Json) { $report | ConvertTo-Json -Depth 8 } else {
        $report.GetEnumerator() | ForEach-Object { '{0}: {1}' -f $_.Key, ($_.Value | ConvertTo-Json -Compress -Depth 8) }
    }
    if ($report.status -ne 'PASS') { exit 2 }
} catch {
    if ($Json) { @{ status = 'BLOCKED'; reason = 'READ_ONLY_BRIDGE_UNAVAILABLE'; detail = $_.Exception.Message; trading_enabled = $false } | ConvertTo-Json -Depth 4 }
    else { Write-Error 'BLOCKED: start the local read-only bridge and verify the current terminal.' }
    exit 3
}
