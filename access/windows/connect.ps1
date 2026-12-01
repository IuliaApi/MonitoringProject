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
Write-Host 'Then open Dashboards > Linux SNMP Interface Demo.'
Write-Host ''

$browserJob = Start-Job -ArgumentList $url -ScriptBlock {
    param($consoleUrl)
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    while ([DateTime]::UtcNow -lt $deadline) {
        try {
            Invoke-WebRequest -Uri $consoleUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop | Out-Null
        } catch {
            Start-Sleep -Milliseconds 500
            continue
        }
        Start-Process $consoleUrl
        break
    }
}

try {
    & ssh -N -L "127.0.0.1:${port}:127.0.0.1:4788" `
        -o 'ProxyCommand=cloudflared access ssh --hostname %h' `
        -o "UserKnownHostsFile=$ssh\webmon_known_hosts" `
        -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes `
        -i "$key" "monitor@$hostname"
    $sshExitCode = $LASTEXITCODE
} finally {
    Remove-Job $browserJob -Force
}
exit $sshExitCode
