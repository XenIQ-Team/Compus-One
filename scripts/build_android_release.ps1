param(
    [string]$SigningPropertiesPath = "",
    [switch]$UseLocalVerificationKey
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$AndroidDir = Join-Path $RepoRoot 'android'
$DistDir = Join-Path $RepoRoot 'dist'
$env:PATH = $env:PATH.Replace('"', '')

# Resolve Android SDK build-tools
$SdkRoot = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } elseif ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } else { 'C:\Android\Sdk' }
$BuildToolsDir = Get-ChildItem (Join-Path $SdkRoot 'build-tools') -Directory | Sort-Object Name -Descending | Select-Object -First 1
if (-not $BuildToolsDir) {
    throw "No Android build-tools found under $SdkRoot\build-tools"
}
$Aapt2 = Join-Path $BuildToolsDir.FullName 'aapt2.exe'
$ApkSigner = Join-Path $BuildToolsDir.FullName 'apksigner.bat'
$DexDump = Join-Path $BuildToolsDir.FullName 'dexdump.exe'

# Resolve external signing configuration (never stored in repository)
if (-not $SigningPropertiesPath -and $UseLocalVerificationKey) {
    $BuildKeyDir = Join-Path $env:LOCALAPPDATA 'CampusOneBuild'
    New-Item -ItemType Directory -Force -Path $BuildKeyDir | Out-Null
    $KeystorePath = Join-Path $BuildKeyDir 'campusone-local-release.jks'
    $PropsPath = Join-Path $BuildKeyDir 'signing.properties'
    if (-not (Test-Path $KeystorePath) -or -not (Test-Path $PropsPath)) {
        $bytes = New-Object byte[] 24
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $pass = [Convert]::ToBase64String($bytes).Replace('+', 'A').Replace('/', 'B').TrimEnd('=')

        $keytool = Get-Command keytool -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
        if (-not $keytool) {
            throw "keytool.exe not found in PATH."
        }
        Remove-Item $KeystorePath -Force -ErrorAction SilentlyContinue
        & $keytool -genkeypair -v `
            -keystore $KeystorePath `
            -storepass $pass `
            -alias campusone `
            -keypass $pass `
            -keyalg RSA -keysize 2048 -validity 3650 `
            -dname "CN=CAMPUS ONE University Release Verification, OU=IT Administration, O=CAMPUS ONE, L=Campus, C=US"
        if ($LASTEXITCODE -ne 0) { throw "keytool failed ($LASTEXITCODE)" }

        $escapedKs = $KeystorePath.Replace('\', '\\')
        $propsBody = "storeFile=$escapedKs`r`nstorePassword=$pass`r`nkeyAlias=campusone`r`nkeyPassword=$pass`r`n"
        [System.IO.File]::WriteAllText($PropsPath, $propsBody, [System.Text.UTF8Encoding]::new($false))
    }
    $SigningPropertiesPath = $PropsPath
}

$gradleArgs = @(':app:testDebugUnitTest', ':app:lintRelease', ':app:assembleRelease', '--no-daemon')
if ($SigningPropertiesPath) {
    $resolvedProps = (Resolve-Path $SigningPropertiesPath).Path
    $gradleArgs += "-PcampusoneSigningProperties=$resolvedProps"
}

Push-Location $AndroidDir
try {
    & .\gradlew.bat @gradleArgs
    if ($LASTEXITCODE -ne 0) { throw "Gradle release build failed ($LASTEXITCODE)" }
}
finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
$ReleaseApkSrc = Join-Path $AndroidDir 'app\build\outputs\apk\release\app-release.apk'
$UnsignedApkSrc = Join-Path $AndroidDir 'app\build\outputs\apk\release\app-release-unsigned.apk'
$ChosenSrc = if (Test-Path $ReleaseApkSrc) { $ReleaseApkSrc } elseif (Test-Path $UnsignedApkSrc) { $UnsignedApkSrc } else { throw "No release APK found." }
$DestApk = Join-Path $DistDir 'CAMPUS-ONE-Android-v1.0.0-release.apk'
Copy-Item -Path $ChosenSrc -Destination $DestApk -Force

Write-Host "=== AAPT2 BADGING VERIFICATION ==="
& $Aapt2 dump badging $DestApk | Select-String -Pattern "package:|sdkVersion:|targetSdkVersion:|uses-permission:|application-label:|launchable-activity:"

Write-Host "=== AAPT2 MANIFEST SECURITY CHECK ==="
& $Aapt2 dump xmltree $DestApk --file AndroidManifest.xml | Select-String -Pattern "allowBackup|networkSecurityConfig|authorities|usesCleartextTraffic"

if ($ChosenSrc -eq $ReleaseApkSrc) {
    Write-Host "=== APKSIGNER SIGNATURE VERIFICATION ==="
    & $ApkSigner verify --verbose --print-certs $DestApk
    if ($LASTEXITCODE -ne 0) { throw "apksigner verification failed ($LASTEXITCODE)" }
}
else {
    Write-Warning "APK is unsigned because no external signing.properties or -UseLocalVerificationKey was supplied."
}

# Verify zero android.webkit.WebView usage in compiled DEX classes
$tempDexDir = Join-Path $env:TEMP ("campusone_dex_audit_" + [guid]::NewGuid().ToString("N"))
try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($DestApk, $tempDexDir)
    $dexFiles = Get-ChildItem -Path $tempDexDir -Filter "classes*.dex"
    $webviewRefs = @()
    foreach ($df in $dexFiles) {
        $hits = & $DexDump -f $df.FullName | Select-String -Pattern "Class descriptor\s+:\s+'Lcom/campusone/android/.*WebView|L.*WebViewClient"
        if ($hits) { $webviewRefs += $hits }
    }
    if ($webviewRefs.Count -gt 0) {
        throw "Forbidden WebView classes detected in compiled DEX!"
    }
    Write-Host "DEX Audit: 0 forbidden WebView descriptors in com.campusone.android (checked $($dexFiles.Count) DEX files)."
}
finally {
    Remove-Item -Recurse -Force -Path $tempDexDir -ErrorAction SilentlyContinue
}

$apkSize = (Get-Item $DestApk).Length
$apkHash = (Get-FileHash -Path $DestApk -Algorithm SHA256).Hash.ToLowerInvariant()
$sumsPath = Join-Path $DistDir 'SHA256SUMS.txt'
$existingSums = if (Test-Path $sumsPath) {
    Get-Content $sumsPath | Where-Object { $_ -notmatch 'CAMPUS-ONE-Android-v1\.0\.0-release\.apk' }
}
else { @() }
$newSums = @($existingSums) + @("$apkHash  CAMPUS-ONE-Android-v1.0.0-release.apk")
[System.IO.File]::WriteAllLines($sumsPath, $newSums, [System.Text.UTF8Encoding]::new($false))

Write-Host "Release APK ready: $DestApk ($apkSize bytes, SHA256=$apkHash)"

