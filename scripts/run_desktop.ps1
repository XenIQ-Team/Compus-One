$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'

Push-Location (Join-Path $RepoRoot 'desktop')
try {
    & $VenvPython -m app.main
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
