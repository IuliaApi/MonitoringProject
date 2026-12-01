#!/usr/bin/env bash
# Run with sudo on a clean Debian 12 / Ubuntu 24.04 demo host.
set -euo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
[[ $# == 1 && -f $1 ]] || { echo 'Usage: sudo bash install-demo.sh /path/to/nxmc-7.0.x.war' >&2; exit 1; }
war=$(realpath "$1")
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f $script_dir/restore-interface.py ]] || { echo 'Missing restore-interface.py; use the complete linux/ folder.' >&2; exit 1; }
source /etc/os-release
case "$ID:$VERSION_ID" in debian:12|ubuntu:24.04) ;; *) echo 'Requires Debian 12 or Ubuntu 24.04 with systemd.' >&2; exit 1;; esac
[[ -d /run/systemd/system ]] || { echo 'Requires a running systemd host.' >&2; exit 1; }
state=/var/lib/netxms-snmp-demo
for path in "$state" /etc/netxmsd.conf /etc/snmp/snmpd.conf /usr/sbin/policy-rc.d /usr/local/libexec/netxms-snmp-demo /etc/systemd/system/netxms-demo.service /etc/systemd/system/snmp-demo.service; do
    [[ ! -e $path ]] || { echo "Existing $path; use a clean host. No configuration overwritten." >&2; exit 1; }
done
for package in netxms-server snmpd tomcat10; do
    if dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -q 'install ok installed'; then
        echo "Existing $package installation; use a clean host." >&2; exit 1
    fi
done
getent passwd netxms-demo >/dev/null && { echo 'Existing netxms-demo user; use a clean host.' >&2; exit 1; }
# Require the signed vendor APT repository to be configured first (see README).
apt-get update
version=$(apt-cache madison netxms-server | awk '$3 ~ /^7\.0\./ {print $3; exit}')
[[ -n $version ]] || { echo 'No NetXMS 7.0.x package found. Configure the official 7.x APT repository.' >&2; exit 1; }
[[ $(basename "$war") == "nxmc-${version%%-*}.war" ]] || { echo "Use nxmc-${version%%-*}.war to match server $version." >&2; exit 1; }
# Prevent package defaults from opening listeners before local configuration exists.
trap 'rm -f /usr/sbin/policy-rc.d' EXIT
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    "netxms-server=$version" "netxms-dbdrv-sqlite3=$version" snmpd snmp \
    python3 iproute2 tomcat10 default-jre-headless
# netxms-agent is a server-package dependency; keep its default listener disabled too.
systemctl disable --now netxms-server netxms-agent snmpd tomcat10
install -d -m 755 /usr/local/libexec/netxms-snmp-demo
install -m 644 "$script_dir/restore-interface.py" /usr/local/libexec/netxms-snmp-demo/restore-interface.py
useradd --system --home-dir "$state/server" --shell /usr/sbin/nologin netxms-demo
install -d -m 750 -o root -g netxms-demo "$state"
install -d -m 700 -o netxms-demo -g netxms-demo "$state/server"
python3 - "$state" <<'PY'
import json, secrets, sys
from pathlib import Path
p = Path(sys.argv[1])
c = {'username': 'admin', 'password': secrets.token_hex(24), 'community': secrets.token_hex(24)}
(p / 'credentials.json').write_text(json.dumps(c) + '\n')
(p / 'snmpd.conf').write_text('agentaddress udp:127.0.0.1:161\n'
    'rocommunity ' + c['community'] + ' 127.0.0.1\n')
PY
cat > "$state/netxmsd.conf" <<EOF
DBDriver = sqlite.ddr
DBName = $state/server/netxmsd.db
LogFile = $state/server/netxmsd.log
DataDirectory = $state/server
ListenAddress = 127.0.0.1
ManagementAgentAddress = 127.0.0.1
Module = webapi
[WEBAPI]
Enable = yes
Address = loopback
Port = 8000
EOF
chgrp netxms-demo "$state/netxmsd.conf"
chmod 640 "$state/netxmsd.conf"
# Capture initialization output privately (it may contain the initial password).
password=$(python3 -c 'import json; print(json.load(open("/var/lib/netxms-snmp-demo/credentials.json"))["password"])')
runuser -u netxms-demo -- nxdbmgr -c "$state/netxmsd.conf" -F sqlite -p "$password" init > "$state/database-init.log" 2>&1
unset password
cat > /etc/systemd/system/netxms-demo.service <<EOF
[Unit]
Description=Local NetXMS SNMP demo
After=network.target snmp-demo.service
[Service]
Type=simple
User=netxms-demo
ExecStart=$(command -v netxmsd) -S -c $state/netxmsd.conf
Restart=on-failure
UMask=0077
[Install]
WantedBy=multi-user.target
EOF
cat > /etc/systemd/system/snmp-demo.service <<EOF
[Unit]
Description=Loopback read-only SNMP demo agent
After=network.target
[Service]
Type=simple
ExecStart=/usr/sbin/snmpd -f -Lo -C -I -smux -c $state/snmpd.conf
Restart=on-failure
UMask=0077
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/snmp
[Install]
WantedBy=multi-user.target
EOF
# Bind Tomcat before its first start. Refuse unexpected packaging layouts.
python3 - <<'PY'
from pathlib import Path
import xml.etree.ElementTree as ET
p = Path('/etc/tomcat10/server.xml')
t = ET.parse(p)
connectors = t.findall('.//Connector')
if len(connectors) != 1:
    raise SystemExit('Unexpected Tomcat connectors; configure loopback manually before starting.')
connectors[0].set('address', '127.0.0.1')
connectors[0].set('port', '4788')
t.write(p, encoding='utf-8', xml_declaration=True)
PY
install -d -m 755 /etc/systemd/system/tomcat10.service.d
printf '[Service]\nEnvironment=NXMC_SERVER=127.0.0.1\n' > /etc/systemd/system/tomcat10.service.d/snmp-demo.conf
install -m 644 "$war" /var/lib/tomcat10/webapps/nxmc.war
dpkg-query -W netxms-server netxms-dbdrv-sqlite3 snmpd tomcat10 > "$state/package-versions.txt"
systemctl daemon-reload
systemctl enable --now snmp-demo netxms-demo tomcat10
echo 'Installed. Wait for NetXMS to start, then run sudo python3 demo.py discover.'
echo 'Private credentials and state: /var/lib/netxms-snmp-demo'
