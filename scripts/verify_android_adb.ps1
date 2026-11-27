param(
    [string]$ApkPath = "",
    [string]$CaCertPath = "",
    [switch]$AllowNoDevice
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:PATH = $env:PATH.Replace('"', '')

if (-not $ApkPath) {
    $ApkPath = Join-Path $RepoRoot 'dist\CAMPUS-ONE-Android-v1.0.0-release.apk'
}

$SdkRoot = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } elseif ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } else { 'C:\Android\Sdk' }
$Adb = Join-Path $SdkRoot 'platform-tools\adb.exe'
if (-not (Test-Path $Adb)) {
    $cmd = Get-Command adb.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
    if ($cmd) { $Adb = $cmd } else { throw "adb.exe not found under $SdkRoot\platform-tools or PATH." }
}

$rawDevices = & $Adb devices -l 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "adb devices failed: $($rawDevices -join "`n")"
}

$authorized = @()
$otherStates = @()
foreach ($line in $rawDevices) {
    $trimmed = $line.ToString().Trim()
    if (-not $trimmed -or $trimmed.StartsWith('List of devices') -or $trimmed.StartsWith('*')) { continue }
    if ($trimmed -match '^(\S+)\s+device\b') {
        $authorized += $Matches[1]
    } else {
        $otherStates += $trimmed
    }
}

$checklist = @(
    "1. Install CAMPUS-ONE-Android-v1.0.0-release.apk cleanly on Android 8.0+ (API 26+).",
    "2. First launch opens Server Configuration screen (never defaults to localhost).",
    "3. Import campus_root_ca.crt (Settings -> Security -> Encryption & credentials -> Install CA certificate) when using offline LAN HTTPS.",
    "4. Probe LAN discovery and HTTPS /api/v1/system/health connectivity over physical university Wi-Fi.",
    "5. Login, verify AndroidKeyStore AES-GCM token persistence across process kill & cold app restart.",
    "6. Logout and verify server session invalidation & local encrypted store wipe.",
    "7. Verify Jetpack Compose layout, 48.dp touch targets, TalkBack semantics, and Light/Dark theme parity.",
    "8. Submit a paperwork request with attachment, verify confirmation code, and inspect offline outbox if Wi-Fi drops.",
    "9. Approve request on Desktop Console -> generate PDF -> verify Android Notifications & Documents retrieval.",
    "10. Download & view issued PDF + verify QR code integrity.",
    "11. Toggle Wi-Fi off/on mid-session and confirm clean offline banner + recovery without duplicate requests."
)

if ($authorized.Count -eq 0) {
    Write-Host "ANDROID_DEVICE_VERIFICATION=NOT_VERIFIED_NO_DEVICE"
    if ($otherStates.Count -gt 0) {
        Write-Warning "Detected unready ADB entries: $($otherStates -join ' | ')"
    } else {
        Write-Host "No physical Android device or emulator connected to ADB."
    }
    Write-Host ""
    Write-Host "=== PHYSICAL ANDROID DEVICE ADB SETUP INSTRUCTIONS ==="
    Write-Host "1. On Android phone: Settings -> About phone -> tap Build number 7 times to enable Developer options."
    Write-Host "2. Settings -> Developer options -> enable USB debugging (or Wireless debugging -> Pair with pairing code)."
    Write-Host "3. Connect USB cable (accept RSA fingerprint prompt on device) or run: `"$Adb`" pair <ip>:<port>"
    Write-Host "4. Verify connection: `"$Adb`" devices -l"
    if ($CaCertPath) {
        Write-Host "5. Push campus CA cert for LAN HTTPS: `"$Adb`" push `"$CaCertPath`" /sdcard/Download/campus_root_ca.crt"
    }
    Write-Host "6. Re-run this script: .\scripts\verify_android_adb.ps1"
    Write-Host ""
    Write-Host "=== PHYSICAL DEVICE QA CHECKLIST (11 GATES) ==="
    $checklist | ForEach-Object { Write-Host "  $_" }

    if ($AllowNoDevice) { exit 0 }
    exit 2
}

$serial = $authorized[0]
if (-not (Test-Path $ApkPath)) {
    throw "APK not found: $ApkPath"
}

$model = (& $Adb -s $serial shell getprop ro.product.model).Trim()
$androidVer = (& $Adb -s $serial shell getprop ro.build.version.release).Trim()
$sdkVer = (& $Adb -s $serial shell getprop ro.build.version.sdk).Trim()
$abi = (& $Adb -s $serial shell getprop ro.product.cpu.abi).Trim()

Write-Host "Connected Android Device: $serial ($model, Android $androidVer / SDK $sdkVer, $abi)"
if ($CaCertPath -and (Test-Path $CaCertPath)) {
    & $Adb -s $serial push $CaCertPath /sdcard/Download/campus_root_ca.crt
}

& $Adb -s $serial install -r $ApkPath
if ($LASTEXITCODE -ne 0) { throw "adb install failed ($LASTEXITCODE)" }

& $Adb -s $serial logcat -c
& $Adb -s $serial shell am start -W -n com.campusone.android/.MainActivity
if ($LASTEXITCODE -ne 0) { throw "am start MainActivity failed ($LASTEXITCODE)" }

Start-Sleep -Seconds 2
$appPid = (& $Adb -s $serial shell pidof com.campusone.android).Trim()
if (-not $appPid) {
    throw "com.campusone.android process is not running after launch!"
}
$crashes = & $Adb -s $serial logcat -d *:E | Select-String -Pattern "FATAL EXCEPTION.*com\.campusone\.android"
if ($crashes) {
    throw "Fatal crash detected in logcat: $($crashes -join "`n")"
}

Write-Host "ANDROID_DEVICE_VERIFICATION=ADB_INSTALL_AND_LAUNCH_OK (device=$model, sdk=$sdkVer, pid=$appPid)"
Write-Host "Complete interactive UI walkthrough on device:"
$checklist | ForEach-Object { Write-Host "  $_" }
