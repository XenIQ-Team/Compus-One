param(
    [string]$EnvPath = "",
    [string]$TaskName = "CAMPUS ONE Backend Server"
)

$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    throw "Administrator privileges are required to register a system-level startup task."
}

$InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $EnvPath) {
    $EnvPath = Join-Path $InstallRoot 'config\server.env'
}
$EnvPath = (Resolve-Path $EnvPath).Path

$ServerExe = @(
    (Join-Path $InstallRoot 'campusone-server.exe'),
    (Join-Path $InstallRoot 'server\campusone-server.exe')
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $ServerExe) {
    throw "campusone-server.exe not found under $InstallRoot"
}

$dataDir = Join-Path $InstallRoot 'data'
foreach ($raw in (Get-Content $EnvPath -Encoding UTF8)) {
    if ($raw -match '^\s*CAMPUSONE_DATA_DIR\s*=\s*(.+)$') {
        $dataDir = $matches[1].Trim().Trim('"').Trim("'")
        break
    }
}
$pidFile = Join-Path $dataDir 'backend.pid'

$action = New-ScheduledTaskAction -Execute $ServerExe `
    -Argument "--env-file `"$EnvPath`" --pid-file `"$pidFile`"" `
    -WorkingDirectory (Split-Path $ServerExe)
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Host "Registered Windows startup service task '$TaskName' running as SYSTEM cleanly on boot."
Write-Host "Start immediately with: Start-ScheduledTask -TaskName `"$TaskName`""

