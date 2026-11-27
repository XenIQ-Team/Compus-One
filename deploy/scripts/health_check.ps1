param(
    [string]$EnvPath = "",
    [string]$Url = ""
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

$argsList = @('--check-health')
if (Test-Path $EnvPath) {
    $argsList += @('--env-file', $EnvPath)
}
if ($Url) {
    $argsList += @('--url', $Url)
}

& $ServerExe @argsList
exit $LASTEXITCODE

