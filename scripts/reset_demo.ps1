param(
    [string]$DataDir = "",
    [string]$EnvPath = "",
    [switch]$EnableLanTls
)

$ErrorActionPreference = 'Stop'
$initArgs = @{ Reset = $true }
if ($DataDir) { $initArgs['DataDir'] = $DataDir }
if ($EnvPath) { $initArgs['EnvPath'] = $EnvPath }
if ($EnableLanTls) { $initArgs['EnableLanTls'] = $true }

& (Join-Path $PSScriptRoot 'init_demo.ps1') @initArgs
