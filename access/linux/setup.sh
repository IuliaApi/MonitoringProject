#!/usr/bin/env bash
# One-time setup: cloudflared, key, pinned host keys. Prints the public key.
set -euo pipefail
cd "$(dirname "$0")"
key=$HOME/.ssh/webmon_key

say() { printf '%s\n' "$*"; }

if ! command -v cloudflared >/dev/null 2>&1; then
    say "Installing cloudflared..."
    mkdir -p "$HOME/.local/bin"
    arch=$(uname -m)
    case $arch in
        x86_64|amd64) a=amd64 ;;
        aarch64|arm64) a=arm64 ;;
        *) say "Unsupported arch: $arch"; exit 1 ;;
    esac
    curl -fsSLo "$HOME/.local/bin/cloudflared" \
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-$a"
    chmod +x "$HOME/.local/bin/cloudflared"
    export PATH="$HOME/.local/bin:$PATH"
fi

mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

root=$(cd ../.. && pwd)   # bundle root when extracted, repo root in a clone
bundled=0
if [[ ! -f $key && -f $root/webmon_key ]]; then
    install -m600 "$root/webmon_key" "$key"
    ssh-keygen -y -f "$key" > "$key.pub"
    bundled=1
fi
install -m600 "$root/webmon_known_hosts" "$HOME/.ssh/webmon_known_hosts" 2>/dev/null \
    || install -m600 ../known_hosts "$HOME/.ssh/webmon_known_hosts"

if [[ $bundled == 1 ]]; then
    say "Key installed from the bundle - it is already authorised."
    say "Run: bash linux/connect.sh"
elif [[ -f $key ]]; then
    say "Using the existing key at $key."
    say "Run: bash linux/connect.sh"
else
    ssh-keygen -q -t ed25519 -N '' -C "$(whoami)@webmon" -f "$key"
    say ""
    say "Send this line back so it gets authorised:"
    say ""
    cat "$key.pub"
    say ""
    say "Then run: bash linux/connect.sh"
fi
