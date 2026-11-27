$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $VenvPython)) {
    uv venv (Join-Path $RepoRoot '.venv') --python 3.11
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

uv pip install --python $VenvPython -r (Join-Path $RepoRoot 'requirements-dev.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location (Join-Path $RepoRoot 'backend')
try {
    & (Join-Path $RepoRoot '.venv\Scripts\alembic.exe') upgrade head
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

Write-Host "CAMPUS ONE development environment ready."
