param(
    [int]$ApiPort = 8000,
    [int]$DiscoveryPort = 41234
)

$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    throw "Administrator privileges are required to configure Windows Defender Firewall rules."
}

$apiRule = "CAMPUS ONE Backend API (TCP $ApiPort)"
$discRule = "CAMPUS ONE LAN Discovery (UDP $DiscoveryPort)"

Get-NetFirewallRule -DisplayName $apiRule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
Get-NetFirewallRule -DisplayName $discRule -ErrorAction SilentlyContinue | Remove-NetFirewallRule

New-NetFirewallRule -DisplayName $apiRule `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort $ApiPort `
    -Profile Private, Domain -Description "Allow CAMPUS ONE university LAN API traffic" | Out-Null

New-NetFirewallRule -DisplayName $discRule `
    -Direction Inbound -Action Allow -Protocol UDP -LocalPort $DiscoveryPort `
    -Profile Private, Domain -Description "Allow CAMPUS ONE LAN server discovery probes" | Out-Null

Write-Host "Configured Windows Firewall rules: '$apiRule' and '$discRule' (Private, Domain profiles)."

