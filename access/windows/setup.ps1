# One-time setup: ssh, cloudflared, key, pinned host keys. Prints the public key.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$ssh = Join-Path $env:USERPROFILE '.ssh'
$key = Join-Path $ssh 'webmon_key'

if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing the OpenSSH client (admin prompt follows)...'
    Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0 | Out-Null
}

if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing cloudflared...'
    winget install --id Cloudflare.cloudflared --accept-package-agreements --accept-source-agreements
    $links = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links'
    if (Test-Path $links) { $env:PATH = "$links;$env:PATH" }
    if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
        Write-Host 'cloudflared installed but not on PATH yet - close this window and rerun this script.'
        exit 1
    }
}

New-Item -ItemType Directory -Force $ssh | Out-Null
if (-not (Test-Path $key)) {
    ssh-keygen -q -t ed25519 -N '""' -C "$env:USERNAME@webmon" -f $key
}
Copy-Item ..\known_hosts (Join-Path $ssh 'webmon_known_hosts') -Force
icacls $key /inheritance:r /grant:r "$($env:USERNAME):R" | Out-Null

Write-Host ''
Write-Host 'Send this line back so it gets authorised:'
Write-Host ''
Get-Content "$key.pub" | Tee-Object -Variable pub | Out-Host
$pub | Set-Clipboard
Write-Host ''
Write-Host '(already copied to the clipboard)'
Write-Host 'Then double-click windows\connect.cmd'
