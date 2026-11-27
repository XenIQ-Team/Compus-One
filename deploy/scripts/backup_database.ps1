param(
    [string]$EnvPath = "",
    [string]$OutputPath = ""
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
    throw "server.env not found at $EnvPath. Run init_server_env.ps1 first."
}

$argsList = @('--env-file', $EnvPath, '--backup')
if ($OutputPath) {
    $argsList += @('--output', $OutputPath)
}

& $ServerExe @argsList
exit $LASTEXITCODE

