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
if [[ ! -f $key ]]; then
    ssh-keygen -q -t ed25519 -N '' -C "$(whoami)@webmon" -f "$key"
fi
install -m600 ../known_hosts "$HOME/.ssh/webmon_known_hosts"

say ""
say "Send this line back so it gets authorised:"
say ""
cat "$key.pub"
say ""
say "Then run: bash linux/connect.sh"
