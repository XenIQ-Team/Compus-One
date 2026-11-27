param(
    [string]$DataDir = "",
    [string]$EnvPath = "",
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [switch]$Reset,
    [switch]$EnableLanTls,
    [string[]]$SanIp = @()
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
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

if (-not $EnvPath) {
    $EnvPath = Join-Path $DataDir 'demo.env'
}

if (-not (Test-Path $EnvPath)) {
    $TemplatePath = Join-Path $RepoRoot 'deploy\demo.env.example'
    if (-not (Test-Path $TemplatePath)) {
        throw "Demo environment template missing: $TemplatePath"
    }
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $secret = [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_').TrimEnd('=')

    $content = Get-Content $TemplatePath -Raw -Encoding UTF8
    $content = $content -replace 'CAMPUSONE_JWT_SECRET=REPLACE_WITH_DEMO_RANDOM_SECRET', "CAMPUSONE_JWT_SECRET=$secret"
    $content = $content -replace 'CAMPUSONE_DATA_DIR=.*', "CAMPUSONE_DATA_DIR=$DataDir"
    $content = $content -replace 'CAMPUSONE_HOST=.*', "CAMPUSONE_HOST=$BindHost"
    $content = $content -replace 'CAMPUSONE_PORT=.*', "CAMPUSONE_PORT=$Port"
    [System.IO.File]::WriteAllText($EnvPath, $content, [System.Text.UTF8Encoding]::new($false))
    Write-Host "Created isolated demo config at $EnvPath"
}

Push-Location $BackendDir
try {
    if ($EnableLanTls) {
        $tlsDir = Join-Path $DataDir 'tls'
        $tlsArgs = @('-m', 'app.server', '--env-file', $EnvPath, '--env', 'demo', '--data-dir', $DataDir, '--init-lan-tls', '--tls-dir', $tlsDir, '--org-name', 'Northbridge Institute of Technology (DEMO)')
        foreach ($ip in $SanIp) {
            if ($ip) { $tlsArgs += @('--san-ip', $ip) }
        }
        $existingTlsCert = Join-Path $tlsDir 'server.crt'
        if (Test-Path $existingTlsCert) { $tlsArgs += '--overwrite' }
        $tlsJsonRaw = & $VenvPython @tlsArgs
        if ($LASTEXITCODE -ne 0) { throw "Demo LAN TLS setup failed ($LASTEXITCODE)" }
        $tlsInfo = $tlsJsonRaw | ConvertFrom-Json

        $lines = Get-Content $EnvPath -Encoding UTF8 | Where-Object {
            $_ -notmatch '^\s*CAMPUSONE_SSL_(CERTFILE|KEYFILE|CA_CERTFILE)='
        }
        $lines += @(
            "CAMPUSONE_SSL_CERTFILE=$($tlsInfo.server_cert_path)",
            "CAMPUSONE_SSL_KEYFILE=$($tlsInfo.server_key_path)",
            "CAMPUSONE_SSL_CA_CERTFILE=$($tlsInfo.ca_cert_path)"
        )
        [System.IO.File]::WriteAllLines($EnvPath, $lines, [System.Text.UTF8Encoding]::new($false))
        Write-Host "Enabled offline LAN HTTPS for demo backend (CA: $($tlsInfo.ca_cert_path))"
    }

    $opFlag = if ($Reset) { '--reset-demo' } else { '--init-demo' }
    $outJson = & $VenvPython -m app.server --env-file $EnvPath --env demo --data-dir $DataDir $opFlag
    if ($LASTEXITCODE -ne 0) {
        throw "Demo database operation $opFlag failed ($LASTEXITCODE): $outJson"
    }
    Write-Output $outJson
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "Demo environment ready! Start backend with:"
Write-Host "  .\scripts\run_demo_backend.ps1"
