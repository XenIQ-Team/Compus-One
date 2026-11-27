param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [string]$ExpectedSha256 = "",
    [string]$EnvPath = ""
)

$ErrorActionPreference = 'Stop'
$InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $EnvPath) {
    $EnvPath = Join-Path $InstallRoot 'config\server.env'
}

$ServerExe = @(
    (Join-Path $InstallRoot 'campusone-server.exe'),
    (Join-Path $InstallRoot 'server\campusone-server.exe')
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $ServerExe) {
    throw "campusone-server.exe not found under $InstallRoot"
}
if (-not (Test-Path $EnvPath)) {
    throw "server.env not found at $EnvPath."
}

# Ensure backend is stopped cleanly before offline file restore
& (Join-Path $PSScriptRoot 'stop_server.ps1') -EnvPath $EnvPath

$argsList = @('--env-file', $EnvPath, '--restore', $BackupPath)
if ($ExpectedSha256) {
    $argsList += @('--expected-sha256', $ExpectedSha256)
}

& $ServerExe @argsList
$code = $LASTEXITCODE
if ($code -eq 0) {
    Write-Host "Restore succeeded. Run scripts\start_server.ps1 to restart CAMPUS ONE backend."
}
exit $code

