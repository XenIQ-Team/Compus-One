param(
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [string]$EnvName = "development"
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
$DataDir = Join-Path $RepoRoot 'data'

Push-Location (Join-Path $RepoRoot 'backend')
try {
    & $VenvPython -m app.server --host $BindHost --port $Port --data-dir $DataDir --env $EnvName
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
