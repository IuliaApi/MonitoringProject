# Linux SNMP monitoring demo

Native NetXMS 7.0.x, Net-SNMP, SQLite and the NetXMS web console on one
**clean Debian 12 or Ubuntu 24.04 host with systemd**. No Docker is required.
This mirrors the Windows demo: ten-second polling, host SNMP availability,
main/secondary interface status, alarms, a chart, and recent events.

Live validation passed on Debian 12.15 with NetXMS 7.0.5, Net-SNMP 5.9.3,
and Tomcat 10.1.60 in VirtualBox (one virtual CPU and 3 GB RAM). The secondary
interface changed `1 -> 2 -> 1`, its alarm raised and cleared, and the main link
stayed up. All 13 offline regression checks also passed on Debian. The installer
also targets Ubuntu 24.04; that path has not yet been live validated.

## Install

Use a disposable demo host with a main connection and a dedicated spare Ethernet
adapter. A physical adapter connected to a powered switch or a second emulated
Ethernet adapter inside VirtualBox can be used. The spare must have carrier but no
configured IPv4 or global IPv6 address, default route, bridge/bond membership,
or established TCP connections. Leave the main connection active. Disable
automatic addressing for the spare in your network manager before configuring
the demo; network-manager policy may otherwise bring it back up during the test.
Use a local terminal for the first run.

For VirtualBox, use Adapter 1 in NAT mode for the main connection and Adapter 2
in Internal Network mode for the demo. Enable **Cable Connected** for both, and
use an emulated Intel PRO/1000 adapter. Inside Linux, bring the second interface
up without configuring IP addresses or a default route. Run the browser and
commands inside the guest. The demo toggles only the guest's secondary interface;
it does not change the host's network adapters. Take a VM snapshot before installing.

1. Clone this repository. Add the vendor's signed **7.x** APT repository using
   the [official NetXMS Linux installation instructions](https://docs.netxms.org/admin/7.0/installation/linux/).
   Do this on the Linux host, outside the repository. Do not use an unsigned APT source.
2. Run `sudo apt update` and `apt-cache madison netxms-server`. Select the latest
   available **7.0.x** release. Download the matching `nxmc-7.0.x.war` web console
   from [NetXMS downloads](https://netxms.org/download/) into your Downloads
   directory and verify the vendor's published checksum/signature. The installer
   checks the filename against the selected package release; that check does not
   verify the WAR's authenticity. Other major/minor API versions are not supported.
3. From `linux/`, run (replace the version with the selected release):

   ```bash
   sudo bash install-demo.sh "$HOME/Downloads/nxmc-7.0.5.war"
   ```

   The installer refuses existing NetXMS, SNMP, Tomcat, demo state and service
   configuration. It installs packages without allowing their default services
   to start, initializes a private SQLite database, and configures listeners
   before starting `netxms-demo`, `snmp-demo`, and `tomcat10`.
   An interrupted install may leave packages or state behind: inspect the error
   and rebuild the disposable host rather than deleting guards or rerunning blindly.

4. Wait for the services to start, discover actual SNMP indices, and select names:

   ```bash
   sudo python3 demo.py discover
   sudo python3 demo.py configure --main enp1s0 --secondary enx001122334455
   sudo python3 demo.py credentials
   ```

   Replace both interface names with your own. Both must report SNMP status `1`.
   Discovery maps IF-MIB `ifName` to SNMP indices instead of assuming the kernel
   index is identical. Configure again after replacing an adapter or changing indices.
   Reconfiguration updates the demo's tagged metrics and existing dashboard.

## Run

Open [the local console](http://127.0.0.1:4788/nxmc/) and sign in with the
credentials displayed by the command above. Open **Dashboards → Linux SNMP
Interface Demo**, then run:

```bash
sudo python3 demo.py run
```

The runner checks fresh NetXMS samples and the alarm state at every phase. It
registers an independent four-minute systemd restore timer before disabling
the spare, holds it down for 45 seconds, restores it, and verifies recovery.
`--hold 20` through `--hold 90` overrides the hold time. Concurrent runs are refused.
An existing active recovery timer also blocks a new run until it is handled.
Ctrl+C and SIGTERM trigger immediate recovery; the independent timer also covers
process termination. The recovery helper checks interface name, MAC and kernel
index before changing anything. A removed/replaced adapter requires manual recovery.

Verified phase results from the Debian/VirtualBox live run:

| Phase | Secondary ifOperStatus | Main link | Secondary alarm |
| --- | --- | --- | --- |
| Baseline | 1 (up) | Up | Inactive |
| Secondary disabled | 2 (down) | Up | Outstanding |
| Recovered | 1 (up) | Up | Cleared |

The runner writes `/var/lib/netxms-snmp-demo/test-results.json`, including
timestamps and observed values. A failed/stale poll or missing alarm fails the
test. Only a completed live run with `passed: true` constitutes evidence.

## Private state and troubleshooting

All credentials, machine-specific configuration, database, versions, initialization
logs and generated results live in **`/var/lib/netxms-snmp-demo`**, outside the clone.
Credentials and results are readable only by root. The NetXMS daemon runs as a
dedicated service account with access to its configuration and database. Credentials
are stored as protected local files, not encrypted at rest. Keep screenshots and
output outside the repository as well; never commit the state directory.

SNMPv2c is read-only on `127.0.0.1:161`; NetXMS and its API bind to loopback,
and Tomcat binds to `127.0.0.1:4788`. No firewall ports need opening. The NetXMS
package's default server and agent services remain disabled; the dedicated demo
services handle monitoring. Net-SNMP's unused SMUX module is disabled to prevent
an additional TCP listener on port 199. The NetXMS
API is configured according to the [vendor API reference](https://www.netxms.org/documentation/adminguide/rest-api.html).
For a VPS console, forward the web port over your existing authenticated SSH connection:
`ssh -L 4788:127.0.0.1:4788 user@your-host`, then use the local console URL.
This setup monitors the Linux host itself, not the original project's remote laptop.

```bash
sudo systemctl status netxms-demo snmp-demo tomcat10
sudo journalctl -u netxms-demo -u snmp-demo -u tomcat10 --since '-10 minutes'
sudo tail /var/lib/netxms-snmp-demo/server/netxmsd.log
sudo systemctl list-timers 'netxms-demo-restore-*'
sudo ss -lntup
```

If interrupted, confirm the spare is up with `ip link show`, or manually run
`sudo ip link set dev YOUR_SECONDARY up`. Preserve the recovery timer if automatic
restoration failed. Configuration and runtime errors are intentionally visible;
the test does not substitute simulated values. SNMP `sysUpTime.0` measures agent
reachability, not ICMP availability; an observer on the host cannot report its own
power loss in real time. Alarm events come from polling, not traps. SQLite and
SNMPv2c here are for a local classroom demo.

To stop the demo: `sudo systemctl disable --now netxms-demo snmp-demo tomcat10`.
Keep the installed server and WAR versions matched when updating.

## Offline checks

```bash
python3 -m unittest discover -s linux -p 'test_*.py' -v  # from repository root
bash -n linux/install-demo.sh
```

These cover route/connection safeguards, identity changes, fresh samples, alarm
transitions, and restoration after a failed down-phase check. They do not replace
a clean install or live interface test.

## Container / spare-link notes

Two adapter cases the guard accepts beyond the usual cable:

- A WWAN adapter reports `operstate UNKNOWN` while carrier is up. `guard()`
  therefore accepts `UNKNOWN` when `/sys/class/net/<if>/carrier` is `1`; a real
  Ethernet adapter still has to be operationally `UP`.
- If port 8000 is already taken (common on shared or host-networked hosts),
  the WebAPI port can be changed in `netxmsd.conf`; `demo.py` reads it from
  there, and `NXMC_PORT` overrides it for one run.

Neither changes the console: Tomcat keeps `NXMC_SERVER` and the NetXMS server
port, which is not the WebAPI port.
