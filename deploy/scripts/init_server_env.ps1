param(
    [string]$EnvPath = "",
    [string]$DataDir = "C:\CampusOneData",
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$InstallRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ConfigDir = Join-Path $InstallRoot 'config'
if (-not $EnvPath) {
    $EnvPath = Join-Path $ConfigDir 'server.env'
}

if ((Test-Path $EnvPath) -and (-not $Force)) {
    throw "Refusing to overwrite existing $EnvPath. Re-run with -Force if intentional."
}

$TemplatePath = Join-Path $ConfigDir 'server.env.example'
if (-not (Test-Path $TemplatePath)) {
    throw "Template not found: $TemplatePath"
}

$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $rng.GetBytes($bytes)
}
finally {
    $rng.Dispose()
}
$secret = [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_').TrimEnd('=')

$content = Get-Content $TemplatePath -Raw -Encoding UTF8
$content = $content -replace 'CAMPUSONE_JWT_SECRET=REPLACE_WITH_64_CHAR_RANDOM_SECRET', "CAMPUSONE_JWT_SECRET=$secret"
$content = $content -replace 'CAMPUSONE_DATA_DIR=.*', "CAMPUSONE_DATA_DIR=$DataDir"
$content = $content -replace 'CAMPUSONE_HOST=.*', "CAMPUSONE_HOST=$BindHost"
$content = $content -replace 'CAMPUSONE_PORT=.*', "CAMPUSONE_PORT=$Port"

New-Item -ItemType Directory -Force -Path (Split-Path $EnvPath) | Out-Null
[System.IO.File]::WriteAllText($EnvPath, $content, [System.Text.UTF8Encoding]::new($false))

# Restrict Windows NTFS ACLs to current user + SYSTEM + Administrators when possible
try {
    & icacls $EnvPath /inheritance:r /grant:r "$($env:USERNAME):(R,W)" "SYSTEM:(F)" "Administrators:(F)" | Out-Null
}
catch {
    Write-Warning "Could not tighten ACL on ${EnvPath}: $_"
}

Write-Host "Initialized production config at $EnvPath with generated JWT secret and restricted ACLs."

