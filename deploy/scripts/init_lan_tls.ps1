param(
    [string]$EnvPath = "",
    [string]$TlsDir = "",
    [string]$Organization = "CAMPUS ONE University",
    [string[]]$SanIp = @(),
    [string[]]$SanDns = @(),
    [switch]$UpdateEnv,
    [switch]$Overwrite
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

$argsList = @('--init-lan-tls', '--org-name', $Organization)
if (Test-Path $EnvPath) {
    $argsList += @('--env-file', $EnvPath)
}
if ($TlsDir) {
    $argsList += @('--tls-dir', $TlsDir)
}
foreach ($ip in $SanIp) {
    if ($ip) { $argsList += @('--san-ip', $ip) }
}
foreach ($dns in $SanDns) {
    if ($dns) { $argsList += @('--san-dns', $dns) }
}
if ($Overwrite) {
    $argsList += '--overwrite'
}

$jsonRaw = & $ServerExe @argsList
if ($LASTEXITCODE -ne 0) {
    throw "LAN TLS bundle generation failed ($LASTEXITCODE)"
}
$result = $jsonRaw | ConvertFrom-Json

if ($UpdateEnv) {
    if (-not (Test-Path $EnvPath)) {
        throw "Cannot update $EnvPath because it does not exist. Run init_server_env.ps1 first."
    }
    $lines = Get-Content $EnvPath -Encoding UTF8 | Where-Object {
        $_ -notmatch '^\s*CAMPUSONE_SSL_(CERTFILE|KEYFILE|CA_CERTFILE)='
    }
    $lines += @(
        "CAMPUSONE_SSL_CERTFILE=$($result.server_cert_path)",
        "CAMPUSONE_SSL_KEYFILE=$($result.server_key_path)",
        "CAMPUSONE_SSL_CA_CERTFILE=$($result.ca_cert_path)"
    )
    [System.IO.File]::WriteAllLines($EnvPath, $lines, [System.Text.UTF8Encoding]::new($false))
    Write-Host "Updated $EnvPath with native LAN HTTPS certificate paths."
}

Write-Host "Offline Institutional Root CA: $($result.ca_cert_path)"
Write-Host "CA SHA-256 Fingerprint      : $($result.ca_sha256_fingerprint)"
Write-Host "Server SAN IPs              : $($result.san_ips -join ', ')"
Write-Host "Distribute ONLY campus_root_ca.crt (never .key files) to Android/Desktop clients."
