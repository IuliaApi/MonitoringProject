# Opens the console through the tunnel on a free local port.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$hostname = (Get-Content ..\endpoint.txt).Trim()
$ssh = Join-Path $env:USERPROFILE '.ssh'
$key = Join-Path $ssh 'webmon_key'

$listener = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
$url = "http://127.0.0.1:$port/nxmc/"

Write-Host "Console: $url"
Write-Host 'Sign in as admin / demo123. Press Ctrl+C to disconnect.'
Write-Host ''
Start-Process $url

& ssh -N -L "${port}:127.0.0.1:4788" `
    -o 'ProxyCommand=cloudflared access ssh --hostname %h' `
    -o "UserKnownHostsFile=$ssh\webmon_known_hosts" `
    -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes `
    -i "$key" "monitor@$hostname"
