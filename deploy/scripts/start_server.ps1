param(
    [string]$EnvPath = "",
    [switch]$Foreground
)

$ErrorActionPreference = 'Stop'
$InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $EnvPath) {
    $EnvPath = Join-Path $InstallRoot 'config\server.env'
}
if (-not (Test-Path $EnvPath)) {
    throw "server.env not found at $EnvPath. Run init_server_env.ps1 first."
}

$ServerExe = @(
    (Join-Path $InstallRoot 'campusone-server.exe'),
    (Join-Path $InstallRoot 'server\campusone-server.exe')
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $ServerExe) {
    throw "campusone-server.exe not found under $InstallRoot"
}

$envMap = @{}
foreach ($raw in (Get-Content $EnvPath -Encoding UTF8)) {
    $line = $raw.Trim()
    if (-not $line -or $line.StartsWith('#') -or ($line -notmatch '=')) { continue }
    $parts = $line -split '=', 2
    $k = $parts[0].Trim()
    $v = $parts[1].Trim().Trim('"').Trim("'")
    $envMap[$k] = $v
}

$secret = $envMap['CAMPUSONE_JWT_SECRET']
if (-not $secret -or $secret.Contains('REPLACE_WITH') -or $secret.Length -lt 32) {
    throw "Invalid CAMPUSONE_JWT_SECRET in $EnvPath. Must be >= 32 characters and not a placeholder."
}

$dataDir = if ($envMap.ContainsKey('CAMPUSONE_DATA_DIR')) { $envMap['CAMPUSONE_DATA_DIR'] } else { Join-Path $InstallRoot 'data' }
$bindHost = if ($envMap.ContainsKey('CAMPUSONE_HOST')) { $envMap['CAMPUSONE_HOST'] } else { '0.0.0.0' }
$port = if ($envMap.ContainsKey('CAMPUSONE_PORT')) { [int]$envMap['CAMPUSONE_PORT'] } else { 8000 }
$pidFile = Join-Path $dataDir 'backend.pid'
$logDir = Join-Path $dataDir 'logs'
$hostLog = Join-Path $logDir 'backend_host.log'

New-Item -ItemType Directory -Force -Path $dataDir, $logDir | Out-Null

if (Test-Path $pidFile) {
    $existingPid = (Get-Content $pidFile -Raw).Trim()
    if ($existingPid -match '^\d+$' -and (Get-Process -Id ([int]$existingPid) -ErrorAction SilentlyContinue)) {
        Write-Host "CAMPUS ONE backend already running (PID $existingPid)."
        exit 0
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

if ($Foreground) {
    & $ServerExe --env-file $EnvPath --pid-file $pidFile
    exit $LASTEXITCODE
}

$errLog = Join-Path $logDir 'backend_host.err.log'
$proc = Start-Process -FilePath $ServerExe `
    -ArgumentList @('--env-file', $EnvPath, '--pid-file', $pidFile) `
    -WorkingDirectory (Split-Path $ServerExe) `
    -WindowStyle Hidden `
    -RedirectStandardOutput $hostLog `
    -RedirectStandardError $errLog `
    -PassThru

$probeHost = if ($bindHost -eq '0.0.0.0') { '127.0.0.1' } else { $bindHost }
$tlsEnabled = ($envMap.ContainsKey('CAMPUSONE_SSL_CERTFILE') -and $envMap['CAMPUSONE_SSL_CERTFILE'] -and $envMap.ContainsKey('CAMPUSONE_SSL_KEYFILE') -and $envMap['CAMPUSONE_SSL_KEYFILE'])
$scheme = if ($tlsEnabled) { 'https' } else { 'http' }
$healthUrl = "${scheme}://${probeHost}:${port}/api/v1/system/health"
$deadline = (Get-Date).AddSeconds(25)
$healthy = $false
while ((Get-Date) -lt $deadline) {
    if ($proc.HasExited) {
        throw "Backend exited prematurely with code $($proc.ExitCode). Inspect $hostLog and $errLog."
    }
    $probeJson = & $ServerExe --check-health --env-file $EnvPath --url "${scheme}://${probeHost}:${port}" 2>$null
    if ($LASTEXITCODE -eq 0 -and $probeJson) {
        $healthy = $true
        break
    }
    Start-Sleep -Milliseconds 300
}

if (-not $healthy) {
    throw "Backend did not become healthy at $healthUrl within 25s. Inspect $hostLog."
}

Write-Host "CAMPUS ONE backend running detached (PID $($proc.Id)) at ${scheme}://${probeHost}:${port}"

