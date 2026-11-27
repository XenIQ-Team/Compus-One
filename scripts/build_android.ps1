$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$AndroidDir = Join-Path $RepoRoot 'android'

# Strip any stray quotes in PATH that can break Gradle test executor java.library.path quoting on Windows
$env:PATH = $env:PATH.Replace('"', '')

Push-Location $AndroidDir
try {
    & (Join-Path $AndroidDir 'gradlew.bat') --stop | Out-Null
    & (Join-Path $AndroidDir 'gradlew.bat') testDebugUnitTest assembleDebug --no-daemon
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
