param(
    [string]$ApkPath = "",
    [string]$ExpectedCertSha256 = "",
    [string]$PreviousApkPath = ""
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:PATH = $env:PATH.Replace('"', '')

if (-not $ApkPath) {
    $ApkPath = Join-Path $RepoRoot 'dist\CAMPUS-ONE-Android-v1.0.0-release.apk'
}
if (-not (Test-Path $ApkPath)) {
    throw "Target APK not found: $ApkPath"
}

$SdkRoot = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } elseif ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } else { 'C:\Android\Sdk' }
$BuildToolsDir = Get-ChildItem (Join-Path $SdkRoot 'build-tools') -Directory | Sort-Object Name -Descending | Select-Object -First 1
if (-not $BuildToolsDir) {
    throw "No Android build-tools found under $SdkRoot\build-tools"
}
$ApkSigner = Join-Path $BuildToolsDir.FullName 'apksigner.bat'

function Get-ApkCertInfo {
    param([string]$TargetApk)
    $outLines = & $ApkSigner verify --verbose --print-certs $TargetApk 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "apksigner verification failed for $TargetApk : $($outLines -join "`n")"
    }
    $raw = ($outLines | Out-String)
    $shaMatch = [regex]::Match($raw, 'Signer #1 certificate SHA-256 digest:\s*([0-9a-fA-F]+)')
    $dnMatch = [regex]::Match($raw, 'Signer #1 certificate DN:\s*(.+)')
    $v2Ok = ($raw -match 'Verified using v2 scheme \(APK Signature Scheme v2\):\s*true')
    $v3Ok = ($raw -match 'Verified using v3 scheme \(APK Signature Scheme v3\):\s*true')
    return @{
        sha256    = if ($shaMatch.Success) { $shaMatch.Groups[1].Value.ToLowerInvariant() } else { '' }
        dn        = if ($dnMatch.Success) { $dnMatch.Groups[1].Value.Trim() } else { '' }
        v2_scheme = $v2Ok
        v3_scheme = $v3Ok
    }
}

$info = Get-ApkCertInfo -TargetApk $ApkPath
if (-not $info.sha256) {
    throw "Could not parse Signer #1 SHA-256 digest from apksigner output."
}

$upgradeCompatible = $true
$comparisonBaselineSha = ""
if ($PreviousApkPath) {
    if (-not (Test-Path $PreviousApkPath)) {
        throw "Previous APK for upgrade compatibility check not found: $PreviousApkPath"
    }
    $prevInfo = Get-ApkCertInfo -TargetApk $PreviousApkPath
    $comparisonBaselineSha = $prevInfo.sha256
    if ($info.sha256 -ne $prevInfo.sha256) {
        $upgradeCompatible = $false
        throw "SIGNING MISMATCH: Target APK signer ($($info.sha256)) != Previous APK signer ($($prevInfo.sha256)). Android updates would fail!"
    }
}

if ($ExpectedCertSha256) {
    $normExpected = ($ExpectedCertSha256 -replace '[:\s-]', '').ToLowerInvariant()
    $comparisonBaselineSha = $normExpected
    if ($info.sha256 -ne $normExpected) {
        $upgradeCompatible = $false
        throw "SIGNING MISMATCH: Target APK signer ($($info.sha256)) != ExpectedCertSha256 ($normExpected)."
    }
}

# Verify zero committed signing keys, keystores, or TLS private keys inside tracked source trees
$scanDirs = @('backend', 'desktop', 'android', 'deploy', 'scripts', 'docs', 'packaging') |
    ForEach-Object { Join-Path $RepoRoot $_ } |
    Where-Object { Test-Path $_ }
$secretHits = @()
foreach ($dir in $scanDirs) {
    $secretHits += Get-ChildItem -Path $dir -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
        $_.FullName -notmatch '\\\.gradle\\' -and
        $_.FullName -notmatch '\\build\\' -and
        $_.Name -match '\.(jks|keystore|p12|pfx)$|^(signing\.properties|server\.env|campus_root_ca\.key|server\.key)$'
    }
}
if ($secretHits.Count -gt 0) {
    $paths = ($secretHits | Select-Object -ExpandProperty FullName) -join '; '
    throw "Forbidden key/secret artifacts detected in repository: $paths"
}

$result = [ordered]@{
    ok                      = $true
    apk_path                = (Resolve-Path $ApkPath).Path
    signer_dn               = $info.dn
    signer_sha256           = $info.sha256
    v2_scheme_verified      = $info.v2_scheme
    v3_scheme_verified      = $info.v3_scheme
    upgrade_compatible      = $upgradeCompatible
    baseline_sha256_checked = $comparisonBaselineSha
    repo_secret_key_hits    = $secretHits.Count
}
$result | ConvertTo-Json -Depth 4
