# Windows SNMP monitoring demo

This is our Windows version of the interface monitoring demo. It runs NetXMS 7.0.4, its web console, and the Windows SNMP service directly on a Windows 11 x64 PC. NetXMS polls SNMPv2c every 10 seconds and saves the readings and alarms in a local SQLite database.

You need a main connection and a spare adapter for the test. An existing VirtualBox host-only adapter or a spare USB Ethernet adapter can work; you do not need to run a virtual machine. The demo disables only the spare so you can watch the alarm appear and clear without losing the main connection.

## Set up

1. Start with a clean demo PC. Download the [NetXMS server](https://netxms.org/download/releases/7.0/netxms-server-7.0.4-x64.exe) and [web console](https://netxms.org/download/releases/7.0/netxms-webui-7.0.4-x64.exe) installers into the same folder. The setup script checks their Windows signatures. Use a PC without an existing NetXMS or configured SNMP installation.
2. In Windows PowerShell as administrator, from `windows/`, run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-Demo.ps1 -InstallerDirectory "$env:USERPROFILE\Downloads"
   ```

   Windows needs access to Windows Update or your organization's feature source to install the SNMP optional feature. If it asks for a restart, restart the PC and run the installer again. Use the same Windows account throughout setup and testing, since the generated login and SNMP community are encrypted for that account.
3. With both links up, run `Get-NetAdapter` to find their names. Use your actual main and spare adapter names when configuring the dashboard. For example:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Configure-Demo.ps1 -MainAdapter 'Wi-Fi' -DemoAdapter 'Ethernet 2'
   ```

   The script discovers the adapter indices and checks that SNMP responds before setting up the dashboard. Run it again if an adapter name, index, or the main connection changes. Allow a few minutes for the web console to start.

## Run the demo

Double-click `Run-Demo.cmd`. Sign in to [the local console](http://127.0.0.1:4788/nxmc/) with the displayed credentials, then open **Dashboards → Windows SNMP Interface Demo**. Return to the launcher, press Enter, and approve the UAC prompt to start the test.

Watch the secondary interface change from up to down and back to up. The test waits for fresh SNMP readings and the threshold alarm, then restores the adapter and checks that the alarm clears. It checks for a default route or active TCP connections before changing the spare and schedules a separate restore task in case the test is interrupted. It also refuses to run while VirtualBox guests are active on the PC, so shut those down before starting this demo.

The launcher was verified on an existing Windows installation with Wi-Fi as the main link and `Ethernet 2` as the spare. These were the recorded results:

| Phase | Secondary `ifOperStatus` | Main link | Demo SNMP alarm |
| --- | --- | --- | --- |
| Baseline | `1` (up) | Up | Inactive |
| Secondary disabled | `2` (down) | Up | Outstanding |
| Recovered | `1` (up) | Up | Cleared |

Credentials, generated settings, and `test-results.json` are stored in `%LOCALAPPDATA%\NetXMS-SNMP-Demo`, outside the repository. Keep that folder and the launcher password private. If a run is interrupted, leave the recovery task in place or manually re-enable the spare in Windows before trying again. Keep the main link active throughout.

## Monitoring notes

- We use `sysUpTime.0` (`1.3.6.1.2.1.1.3.0`) to check that the SNMP agent responds. Each adapter's operational status comes from `ifOperStatus.<ifIndex>` (`1.3.6.1.2.1.2.2.1.8.<ifIndex>`).
- SNMP access is read-only and restricted to `127.0.0.1`. SNMPv2c is not encrypted; do not expose this setup on the network. The NetXMS metrics explicitly use port `161` because loopback is excluded from automatic SNMP capability discovery in this release.
- NetXMS generates the threshold events from its polling results. This demo does not use SNMP traps. The chart and indicators refresh separately, so allow time for them to update. Since the monitor runs on the same PC, it cannot report its own power loss in real time.
