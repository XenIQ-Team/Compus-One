param(
    [string]$DataDir = "",
    [string]$EnvPath = "",
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [switch]$AutoInit,
    [switch]$Foreground = $true
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
$BackendDir = Join-Path $RepoRoot 'backend'

if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment Python not found at $VenvPython. Run scripts\dev_setup.ps1 first."
}

if (-not $DataDir) {
    $DataDir = Join-Path $RepoRoot 'data_demo'
}
$DataDir = [System.IO.Path]::GetFullPath($DataDir)
if (-not $EnvPath) {
    $EnvPath = Join-Path $DataDir 'demo.env'
}
$DemoDbPath = Join-Path $DataDir 'campus_one_demo.db'

if ((-not (Test-Path $EnvPath)) -or (-not (Test-Path $DemoDbPath))) {
    if ($AutoInit) {
        & (Join-Path $PSScriptRoot 'init_demo.ps1') -DataDir $DataDir -EnvPath $EnvPath -BindHost $BindHost -Port $Port
    } else {
        throw "Isolated demo environment not initialized yet ($EnvPath / $DemoDbPath missing). Run .\scripts\init_demo.ps1 first (or pass -AutoInit)."
    }
}

$envMap = @{}
foreach ($raw in (Get-Content $EnvPath -Encoding UTF8)) {
    $line = $raw.Trim()
    if (-not $line -or $line.StartsWith('#') -or ($line -notmatch '=')) { continue }
    $parts = $line -split '=', 2
    $envMap[$parts[0].Trim()] = $parts[1].Trim().Trim('"').Trim("'")
}
$tlsOn = ($envMap.ContainsKey('CAMPUSONE_SSL_CERTFILE') -and $envMap['CAMPUSONE_SSL_CERTFILE'] -and $envMap.ContainsKey('CAMPUSONE_SSL_KEYFILE') -and $envMap['CAMPUSONE_SSL_KEYFILE'])
$scheme = if ($tlsOn) { 'https' } else { 'http' }

$lanIps = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    Select-Object -ExpandProperty IPAddress -Unique

Write-Host "=== CAMPUS ONE DEMO BACKEND (ISOLATED SHOWCASE MODE) ==="
Write-Host "Database : $DemoDbPath"
Write-Host "Local URL: ${scheme}://127.0.0.1:${Port}"
if ($lanIps) {
    foreach ($ip in $lanIps) {
        Write-Host "LAN URL  : ${scheme}://${ip}:${Port}"
    }
}
if ($tlsOn) {
    Write-Host "Root CA  : $($envMap['CAMPUSONE_SSL_CA_CERTFILE'])"
}
Write-Host "See DEMO_ACCOUNTS.md for demo login credentials."
Write-Host ""

$pidFile = Join-Path $DataDir 'backend_demo.pid'
Push-Location $BackendDir
try {
    if ($Foreground) {
        & $VenvPython -m app.server --env-file $EnvPath --env demo --data-dir $DataDir --host $BindHost --port $Port --pid-file $pidFile
        exit $LASTEXITCODE
    }
    $logDir = Join-Path $DataDir 'logs'
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $argList = @(
        '-m', 'app.server',
        '--env-file', "`"$EnvPath`"",
        '--env', 'demo',
        '--data-dir', "`"$DataDir`"",
        '--host', $BindHost,
        '--port', "$Port",
        '--pid-file', "`"$pidFile`""
    )
    $proc = Start-Process -FilePath $VenvPython `
        -ArgumentList $argList `
        -WorkingDirectory $BackendDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'demo_host.log') `
        -RedirectStandardError (Join-Path $logDir 'demo_host.err.log') `
        -PassThru
    Write-Host "Demo backend started detached (PID $($proc.Id))."
}
finally {
    Pop-Location
}
