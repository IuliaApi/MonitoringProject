#!/usr/bin/env bash
# Opens the console through the tunnel on a free local port.
set -euo pipefail
cd "$(dirname "$0")"
host=$(cat ../endpoint.txt)
key=$HOME/.ssh/webmon_key

free_port() {
    local p
    for _ in $(seq 1 200); do
        p=$(( 20000 + RANDOM % 20000 ))
        if command -v ss >/dev/null 2>&1; then
            ss -Htln "sport = :$p" 2>/dev/null | grep -q . || { echo "$p"; return; }
        else
            python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" "$p" 2>/dev/null \
                && { echo "$p"; return; }
        fi
    done
    echo "no free port" >&2; exit 1
}

port=$(free_port)
url="http://127.0.0.1:$port/nxmc/"

printf 'Console: %s\nSign in as admin / demo123. Ctrl+C to disconnect.\n\n' "$url"
printf 'Then open Dashboards > Linux SNMP Interface Demo.\n'
if command -v xdg-open >/dev/null 2>&1; then
    ( sleep 2; xdg-open "$url" >/dev/null 2>&1 ) &
elif command -v open >/dev/null 2>&1; then
    ( sleep 2; open "$url" ) &
fi

exec ssh -N -L "$port:127.0.0.1:4788" \
    -o "ProxyCommand=cloudflared access ssh --hostname %h" \
    -o UserKnownHostsFile="$HOME/.ssh/webmon_known_hosts" \
    -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes \
    -i "$key" "monitor@$host"
