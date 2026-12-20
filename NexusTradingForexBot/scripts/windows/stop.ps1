$ErrorActionPreference = 'Stop'
$pidPath = Join-Path $env:LOCALAPPDATA 'Nexus\mt5-bridge\bridge.pid'
if (-not (Test-Path $pidPath)) { Write-Host 'Read-only bridge is not running.'; exit 0 }
$bridgePid = 0
if ([int]::TryParse((Get-Content $pidPath -Raw), [ref]$bridgePid) -and $bridgePid -gt 0) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $bridgePid" -ErrorAction SilentlyContinue
    if ($proc -and $proc.CommandLine -match 'tools\.mt5_local_bridge\.bridge') {
        Stop-Process -Id $bridgePid -Force -ErrorAction SilentlyContinue
        Write-Host 'Stopped only the Nexus read-only bridge process.'
    }
}
Remove-Item $pidPath -Force -ErrorAction SilentlyContinue
