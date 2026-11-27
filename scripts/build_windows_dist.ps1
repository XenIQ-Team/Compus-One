param(
    [switch]$SkipZip
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$PyInstaller = Join-Path $RepoRoot '.venv\Scripts\pyinstaller.exe'
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
$DistDir = Join-Path $RepoRoot 'dist'
$IconFile = Join-Path $RepoRoot 'desktop\assets\campusone.ico'

if (-not (Test-Path $PyInstaller)) {
    throw "PyInstaller not found at $PyInstaller"
}
if (-not (Test-Path $IconFile)) {
    & $VenvPython (Join-Path $RepoRoot 'scripts\generate_app_icon.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Push-Location $RepoRoot
try {
    & $PyInstaller --noconfirm --clean (Join-Path $RepoRoot 'packaging\campusone_server.spec')
    if ($LASTEXITCODE -ne 0) { throw "campusone_server.spec build failed ($LASTEXITCODE)" }

    & $PyInstaller --noconfirm --clean (Join-Path $RepoRoot 'packaging\campusone_desktop.spec')
    if ($LASTEXITCODE -ne 0) { throw "campusone_desktop.spec build failed ($LASTEXITCODE)" }
} finally {
    Pop-Location
}

$RawServerDir = Join-Path $DistDir 'campusone-server'
$RawDesktopDir = Join-Path $DistDir 'CampusOneDesktop'

# Forbidden technology check on PyInstaller outputs
$forbiddenFiles = Get-ChildItem -Path $RawServerDir, $RawDesktopDir -Recurse -File |
    Where-Object { $_.Name -match 'WebEngine|PyQt6|PyQt5' }
if ($forbiddenFiles) {
    $names = ($forbiddenFiles | Select-Object -ExpandProperty FullName) -join "`n"
    throw "Forbidden WebEngine/PyQt files detected in PyInstaller output:`n$names"
}

$ServerBundleDir = Join-Path $DistDir 'CAMPUS-ONE-Server-Windows-x64'
$DesktopBundleDir = Join-Path $DistDir 'CAMPUS-ONE-Desktop-Windows-x64'
foreach ($d in @($ServerBundleDir, $DesktopBundleDir)) {
    if (Test-Path $d) { Remove-Item -Recurse -Force $d }
}

New-Item -ItemType Directory -Force -Path `
    $ServerBundleDir, (Join-Path $ServerBundleDir 'config'), (Join-Path $ServerBundleDir 'scripts'), (Join-Path $ServerBundleDir 'docs'), `
    $DesktopBundleDir, (Join-Path $DesktopBundleDir 'server'), (Join-Path $DesktopBundleDir 'config'), (Join-Path $DesktopBundleDir 'scripts'), (Join-Path $DesktopBundleDir 'docs') | Out-Null

# Populate Server Standalone Distribution
Copy-Item -Path (Join-Path $RawServerDir '*') -Destination $ServerBundleDir -Recurse -Force
Copy-Item -Path (Join-Path $RepoRoot 'deploy\server.env.example') -Destination (Join-Path $ServerBundleDir 'config\server.env.example') -Force
Copy-Item -Path (Join-Path $RepoRoot 'deploy\scripts\*.ps1') -Destination (Join-Path $ServerBundleDir 'scripts') -Force

# Populate Desktop Standalone Distribution (with embedded decoupled server/)
Copy-Item -Path (Join-Path $RawDesktopDir '*') -Destination $DesktopBundleDir -Recurse -Force
Copy-Item -Path (Join-Path $RawServerDir '*') -Destination (Join-Path $DesktopBundleDir 'server') -Recurse -Force
Copy-Item -Path (Join-Path $RepoRoot 'deploy\desktop_config.template.json') -Destination (Join-Path $DesktopBundleDir 'config\desktop_config.template.json') -Force
Copy-Item -Path (Join-Path $RepoRoot 'deploy\server.env.example') -Destination (Join-Path $DesktopBundleDir 'config\server.env.example') -Force
Copy-Item -Path (Join-Path $RepoRoot 'deploy\scripts\*.ps1') -Destination (Join-Path $DesktopBundleDir 'scripts') -Force

$docsToCopy = @(
    'INSTALLATION_GUIDE.md',
    'LAN_DEPLOYMENT_GUIDE.md',
    'ADMINISTRATOR_GUIDE.md',
    'USER_GUIDE.md',
    'TROUBLESHOOTING_GUIDE.md'
)
foreach ($docName in $docsToCopy) {
    $srcDoc = Join-Path $RepoRoot "docs\$docName"
    if (Test-Path $srcDoc) {
        Copy-Item -Path $srcDoc -Destination (Join-Path $ServerBundleDir "docs\$docName") -Force
        Copy-Item -Path $srcDoc -Destination (Join-Path $DesktopBundleDir "docs\$docName") -Force
    }
}

$serverReadme = @"
CAMPUS ONE — Standalone Windows Server Distribution (v1.0.0)
==============================================================
Requires NO Python installation. Runs strictly on your university LAN.

Quick Start:
1. Open PowerShell in this folder.
2. Run: .\scripts\init_server_env.ps1
3. Run: .\scripts\init_database.ps1
4. (As Administrator) Run: .\scripts\configure_firewall.ps1
5. Run: .\scripts\start_server.ps1
6. Check health: .\scripts\health_check.ps1
7. Optional boot-time hosting: .\scripts\install_windows_service.ps1

Full guides are included inside docs\.
"@
[System.IO.File]::WriteAllText((Join-Path $ServerBundleDir 'README.txt'), $serverReadme, [System.Text.UTF8Encoding]::new($false))

$desktopReadme = @"
CAMPUS ONE — Standalone Windows Desktop Distribution (v1.0.0)
===============================================================
Native PySide6 desktop console with embedded decoupled LAN backend.
Closing the Desktop window never stops a running detached backend server.

Quick Start:
1. Double-click CampusOneDesktop.exe (or Start-CampusOne-Desktop.bat).
2. Either connect to an existing university LAN backend URL or sign in as
   Super Administrator / use Server Control Center to launch the local
   detached server (campusone-server.exe in server\).

Full guides are included inside docs\.
"@
[System.IO.File]::WriteAllText((Join-Path $DesktopBundleDir 'README.txt'), $desktopReadme, [System.Text.UTF8Encoding]::new($false))

$startBat = "@echo off`r`nstart `"`" `"%~dp0CampusOneDesktop.exe`"`r`n"
[System.IO.File]::WriteAllText((Join-Path $DesktopBundleDir 'Start-CampusOne-Desktop.bat'), $startBat, [System.Text.ASCIIEncoding]::new())

$checksumLines = New-Object System.Collections.Generic.List[string]
if (-not $SkipZip) {
    $serverZip = Join-Path $DistDir 'CAMPUS-ONE-Server-Windows-x64.zip'
    $desktopZip = Join-Path $DistDir 'CAMPUS-ONE-Desktop-Windows-x64.zip'
    Remove-Item $serverZip, $desktopZip -Force -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $ServerBundleDir '*') -DestinationPath $serverZip -CompressionLevel Optimal
    Compress-Archive -Path (Join-Path $DesktopBundleDir '*') -DestinationPath $desktopZip -CompressionLevel Optimal
    foreach ($z in @($serverZip, $desktopZip)) {
        $h = (Get-FileHash -Path $z -Algorithm SHA256).Hash.ToLowerInvariant()
        $checksumLines.Add("$h  $(Split-Path $z -Leaf)")
    }
}

foreach ($exe in @(
    (Join-Path $ServerBundleDir 'campusone-server.exe'),
    (Join-Path $DesktopBundleDir 'CampusOneDesktop.exe')
)) {
    $h = (Get-FileHash -Path $exe -Algorithm SHA256).Hash.ToLowerInvariant()
    $checksumLines.Add("$h  $(Split-Path (Split-Path $exe -Parent) -Leaf)/$(Split-Path $exe -Leaf)")
}

$sumsPath = Join-Path $DistDir 'SHA256SUMS.txt'
[System.IO.File]::WriteAllLines($sumsPath, $checksumLines, [System.Text.UTF8Encoding]::new($false))

Write-Host "Built standalone Windows distributions cleanly with 0 forbidden WebEngine/PyQt binaries."
Write-Host "Server bundle : $ServerBundleDir"
Write-Host "Desktop bundle: $DesktopBundleDir"

