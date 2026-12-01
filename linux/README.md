# Linux SNMP monitoring demo

This is our Linux version of the Windows monitoring demo. It runs NetXMS 7.0.x,
Net-SNMP, SQLite, and the web console directly on a **clean Debian 12 or Ubuntu
24.04 host with systemd**. Docker is not needed.

The dashboard checks the SNMP agent and two network interfaces every 10 seconds.
During the test, we disable a spare interface, watch its alarm appear, then
restore it and check that the alarm clears. The main connection stays active.

To view the team's running demo, use the [SSH access guide](../access/).
The presentation shows that [remote Debian 12 demo](../evidence/remote-debian/),
which runs in a Docker environment. This guide covers a local installation.

We tested the local installer on Debian 12.15 in VirtualBox with one virtual CPU and 3 GB RAM,
using NetXMS 7.0.5, Net-SNMP 5.9.3, and Tomcat 10.1.60. The secondary interface
went from up (`1`) to down (`2`) and back to up (`1`), its alarm raised and cleared,
and the main link stayed up. All 13 offline regression checks also passed on
Debian. The [screenshots](../evidence/linux/) show the three phases.

The installer also targets Ubuntu 24.04, but we have not completed a live test
on Ubuntu yet.

## Install

Start with a disposable demo host and two Ethernet interfaces: one for the main
connection and one dedicated to the test. The spare can be a physical adapter
connected to a powered switch or a second virtual Ethernet adapter in VirtualBox.
It must have carrier, but no configured IPv4 or global IPv6 address, default
route, bridge/bond membership, or established TCP connections.

Leave the main connection active and turn off automatic addressing for the
spare in your network manager. Otherwise, the network manager may bring it back
up during the test. Use a local terminal for your first run.

In VirtualBox, set Adapter 1 to NAT for the main connection and Adapter 2 to
Internal Network for the test. Enable **Cable Connected** for both and use an
emulated Intel PRO/1000 adapter. Inside Linux, bring the spare up without assigning
an IP address or default route. Take a VM snapshot before installing.

You can run the browser and commands inside the guest, or forward the console
through SSH as described below. The test changes only the guest's spare
interface; the host's adapters stay untouched.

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

   The installer expects a clean host and stops if it finds an existing NetXMS,
   SNMP, Tomcat, or demo configuration. It keeps the default package services
   stopped while it creates the private SQLite database and configures the
   listeners. It then starts `netxms-demo`, `snmp-demo`, and `tomcat10`.
   If installation is interrupted, check the error and rebuild the disposable
   host. Do not remove the checks just to force another installation attempt.

4. Wait for the services to start, discover actual SNMP indices, and select names:

   ```bash
   sudo python3 demo.py discover
   sudo python3 demo.py configure --main enp1s0 --secondary enx001122334455
   sudo python3 demo.py credentials
   ```

   Replace both example names with your own. Both interfaces must report SNMP
   status `1` (up). Discovery matches IF-MIB `ifName` values to the SNMP indices;
   those indices are not assumed to match the kernel indices. Run configuration
   again after replacing an adapter or changing its index. This updates the
   existing demo metrics and dashboard.

## Run

Open [the local console](http://127.0.0.1:4788/nxmc/) and sign in with the
credentials displayed by the command above. Open **Dashboards → Linux SNMP
Interface Demo**, then run:

```bash
sudo python3 demo.py run
```

The runner checks fresh NetXMS readings and the alarm state at each phase.
Before disabling the spare, it schedules a separate four-minute systemd recovery
timer. It then holds the interface down for 45 seconds, restores it, and checks
recovery. You can choose a hold time between 20 and 90 seconds with `--hold`.

Only one test can run at a time. An active recovery timer also blocks another
run until it has been handled. Ctrl+C and SIGTERM trigger immediate recovery;
the separate timer provides a fallback if the process is terminated. Before
changing the interface, the recovery helper checks its name, MAC address, and
kernel index. If the adapter was removed or replaced, it needs manual recovery.

These were the results from our live Debian/VirtualBox test:

| Phase | Secondary ifOperStatus | Main link | Secondary alarm |
| --- | --- | --- | --- |
| Baseline | 1 (up) | Up | Inactive |
| Secondary disabled | 2 (down) | Up | Outstanding |
| Recovered | 1 (up) | Up | Cleared |

The runner saves timestamps and observed values to
`/var/lib/netxms-snmp-demo/test-results.json`. Stale or failed polls and missing
alarms cause the test to fail. Check that the live run finishes with
`passed: true`; starting the script alone does not establish a successful test.

## Private state and troubleshooting

The demo keeps its credentials, machine-specific settings, database, version
records, setup logs, and generated results in **`/var/lib/netxms-snmp-demo`**,
outside the repository. Credentials and results are readable only by root.
NetXMS runs under a dedicated service account with access to its configuration
and database. The credential files have restricted permissions, but are not
encrypted at rest.

Never commit that state directory. Keep raw output and new captures outside the
repository while working. The selected screenshots in [`evidence/linux/`](../evidence/linux/)
were checked before sharing.

SNMPv2c is read-only on `127.0.0.1:161`; NetXMS and its API bind to loopback,
and Tomcat binds to `127.0.0.1:4788`. No firewall ports need opening. The NetXMS
package's default server and agent services remain disabled; the dedicated demo
services handle monitoring. Net-SNMP's unused SMUX module is disabled to prevent
an additional TCP listener on port 199. The NetXMS
API is configured according to the [vendor API reference](https://www.netxms.org/documentation/adminguide/rest-api.html).
For a VPS console, forward the web port over your existing authenticated SSH connection:
`ssh -L 4788:127.0.0.1:4788 user@your-host`, then use the local console URL.
For the team's live Debian host, use the [access scripts](../access/) to open
the SSH tunnel. After signing in, select **Dashboards → Linux SNMP Interface Demo**.
This setup monitors the Linux host itself, not the original project's remote laptop.

```bash
sudo systemctl status netxms-demo snmp-demo tomcat10
sudo journalctl -u netxms-demo -u snmp-demo -u tomcat10 --since '-10 minutes'
sudo tail /var/lib/netxms-snmp-demo/server/netxmsd.log
sudo systemctl list-timers 'netxms-demo-restore-*'
sudo ss -lntup
```

After an interrupted run, use `ip link show` to confirm that the spare is up.
If needed, restore it with `sudo ip link set dev YOUR_SECONDARY up`. Leave the
recovery timer in place if automatic restoration failed. Check the reported
errors before trying again; the test uses real readings throughout.

We use SNMP `sysUpTime.0` to check that the agent responds. It is not a ping test,
and a monitor on the same host cannot report its own power loss in real time.
NetXMS generates the alarm events from polling rather than SNMP traps. SQLite
and unencrypted SNMPv2c fit this local classroom demo; they do not make it a
complete production deployment.

To stop the demo: `sudo systemctl disable --now netxms-demo snmp-demo tomcat10`.
Keep the installed server and WAR versions matched when updating.

## Offline checks

```bash
python3 -m unittest discover -s linux -p 'test_*.py' -v  # from repository root
bash -n linux/install-demo.sh
```

These checks cover routing and connection safeguards, adapter identity changes,
fresh samples, alarm transitions, and recovery after a failed down-phase check.
Run them when changing the scripts, and use a live interface test to confirm
that the complete setup still works.

## Other environments

There are two details to keep in mind when using a different adapter or a shared
host:

- A WWAN adapter can report `operstate UNKNOWN` while carrier is up. Both the
  preflight and recovery checks accept `UNKNOWN` when the kernel reports
  `LOWER_UP`. The runner still requires a fresh SNMP status of `1` before the
  test and after recovery.
- If port 8000 is already taken (common on shared or host-networked hosts),
  the WebAPI port can be changed in `netxmsd.conf`; `demo.py` reads it from
  there, and `NXMC_PORT` overrides it for one run.

Changing the WebAPI port does not change the console's server connection.
Tomcat still uses `NXMC_SERVER` and the NetXMS server port, which is separate
from the WebAPI port.
