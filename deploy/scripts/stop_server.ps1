param(
    [string]$EnvPath = "",
    [int]$TimeoutSeconds = 10
)

$ErrorActionPreference = 'Stop'
$InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $EnvPath) {
    $EnvPath = Join-Path $InstallRoot 'config\server.env'
}

$dataDir = Join-Path $InstallRoot 'data'
if (Test-Path $EnvPath) {
    foreach ($raw in (Get-Content $EnvPath -Encoding UTF8)) {
        if ($raw -match '^\s*CAMPUSONE_DATA_DIR\s*=\s*(.+)$') {
            $dataDir = $matches[1].Trim().Trim('"').Trim("'")
            break
        }
    }
}

$pidFile = Join-Path $dataDir 'backend.pid'
if (-not (Test-Path $pidFile)) {
    Write-Host "No PID file found at $pidFile. Server may already be stopped."
    exit 0
}

$pidText = (Get-Content $pidFile -Raw).Trim()
if ($pidText -notmatch '^\d+$') {
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    throw "Invalid PID file content in $pidFile"
}
$targetPid = [int]$pidText
$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if (-not $proc) {
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Process $targetPid is not running; removed stale PID file."
    exit 0
}

Stop-Process -Id $targetPid -ErrorAction SilentlyContinue
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
        break
    }
    Start-Sleep -Milliseconds 250
}

if (Get-Process -Id $targetPid -ErrorAction SilentlyContinue) {
    Write-Warning "Process $targetPid did not exit gracefully within ${TimeoutSeconds}s; forcing termination."
    Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
}

Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
Write-Host "CAMPUS ONE backend stopped (PID $targetPid)."

