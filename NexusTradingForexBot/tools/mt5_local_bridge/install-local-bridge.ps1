param(
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'
$TaskName = 'Nexus MT5 Local Bridge (Demo Monitor)'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Python = Join-Path $RepoRoot '.venv\Scripts\python.exe'

if ($Uninstall) {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Removed scheduled task: $TaskName"
    } else {
        Write-Host 'Bridge scheduled task is not installed.'
    }
    exit 0
}

if (-not (Test-Path $Python)) {
    throw "Project venv not found at $Python. Create .venv and install the project on Windows first."
}

# User-scoped task: starts at interactive logon and waits for MT5 terminals to appear.
# It does not launch terminals, log in to accounts, or submit orders.
$action = New-ScheduledTaskAction `
    -Execute $Python `
    -Argument '-m tools.mt5_local_bridge.bridge' `
    -WorkingDirectory $RepoRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet `
    -MultipleInstances IgnoreNew `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description 'Read-only, loopback-only MT5 terminal monitor. DEMO/PAPER status only; no order APIs.' `
    -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "Installed and started: $TaskName"
Write-Host 'The bridge listens only on 127.0.0.1:8765 and scans for already-open MT5 terminals.'
Write-Host 'To remove it: .\install-local-bridge.ps1 -Uninstall'
