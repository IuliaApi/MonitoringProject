# One-time setup: ssh, cloudflared, key, pinned host keys.
# Uses the key shipped in the bundle when present; otherwise mints one and
# prints it for authorisation (repo-clone path).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$ssh = Join-Path $env:USERPROFILE '.ssh'
$key = Join-Path $ssh 'webmon_key'
$root = (Resolve-Path ..\..).Path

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
$bundled = $false
if (-not (Test-Path $key) -and (Test-Path (Join-Path $root 'webmon_key'))) {
    Copy-Item (Join-Path $root 'webmon_key') $key
    ssh-keygen -y -f $key | Set-Content "$key.pub"
    $bundled = $true
}
if (Test-Path (Join-Path $root 'webmon_known_hosts')) {
    Copy-Item (Join-Path $root 'webmon_known_hosts') (Join-Path $ssh 'webmon_known_hosts') -Force
} else {
    Copy-Item ..\known_hosts (Join-Path $ssh 'webmon_known_hosts') -Force
}
icacls $key /inheritance:r /grant:r "$($env:USERNAME):R" | Out-Null

if ($bundled) {
    Write-Host ''
    Write-Host 'Key installed from the bundle - it is already authorised.'
    Write-Host 'Double-click windows\connect.cmd'
} elseif (Test-Path $key) {
    Write-Host ''
    Write-Host "Using the existing key at $key."
    Write-Host 'Double-click windows\connect.cmd'
} else {
    ssh-keygen -q -t ed25519 -N '""' -C "$env:USERNAME@webmon" -f $key
    Write-Host ''
    Write-Host 'Send this line back so it gets authorised:'
    Write-Host ''
    Get-Content "$key.pub" | Tee-Object -Variable pub | Out-Host
    $pub | Set-Clipboard
    Write-Host ''
    Write-Host '(already copied to the clipboard)'
    Write-Host 'Then double-click windows\connect.cmd'
}
