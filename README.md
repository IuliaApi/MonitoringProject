# Availability Monitoring

420-521-VA | Fall 2026

Our project uses NetXMS and SNMP to monitor a computer and its network interfaces
on Windows and Linux. We wanted to show that a computer can stay reachable even
when one of its links fails.

For the demo, we disable a dedicated secondary interface while keeping the main
connection active. The dashboard shows the status change, raises an alarm, and
clears it after the interface comes back up. NetXMS checks the SNMP values every
10 seconds, so the display takes a little time to catch up with each change.

## Team

- Iulia Apintilioaie — 2391115
- Sam Wilson — 2216511
- Matthew Pietracupa — 2389418

## Live demo over SSH

The presentation uses the team's remote Debian 12 demo, which runs in a Docker
environment. The [access scripts](access/) open an SSH tunnel to the live
NetXMS console. After signing in, select **Dashboards → Linux SNMP Interface
Demo**. The [live captures](evidence/remote-debian/) show the SSH connection,
the dashboard, and the complete interface failure and recovery.

## Local installation

- [Windows setup and demo](windows/) runs the monitoring stack on a Windows 11 PC.
- [Linux setup and demo](linux/) covers a clean Linux installation. The earlier
  local validation used Debian 12.15 in VirtualBox. Ubuntu 24.04 still needs a
  live test.

The `linux/` folder contains the monitoring implementation. The separate
`access/linux/` folder contains connection scripts for someone using a Linux
computer.

Our original plan used Docker on a Debian VPS to monitor a separate laptop.
The implemented demos poll SNMP on the same system as NetXMS. The initial
plan is still available in [`docs/plan/`](docs/plan/).

## Results and presentation

The Windows guide records a successful up, down, and recovery test. Our local
Debian test also passed: the secondary interface changed from `1` (up) to `2`
(down) and back to `1`, its alarm raised and cleared, and the main link stayed up.

The remote Debian run showed the same sequence on its spare WWAN interface
while the main Wi-Fi link stayed up. The
[final PowerPoint](slides/Availability-Monitoring-Windows-Linux.pptx) uses the
remote demo captures. The [VirtualBox screenshots](evidence/linux/) document
the earlier local validation.

## Repository layout

- [`windows/`](windows/) — Windows installation, dashboard setup, and demo scripts
- [`linux/`](linux/) — Linux installation, dashboard setup, demo scripts, and tests
- [`access/`](access/) — connection scripts for the remote demo
- [`config/`](config/) — example configuration
- [`docs/plan/`](docs/plan/) — original project plan
- [`evidence/`](evidence/) — selected screenshots
- [`slides/`](slides/) — presentation files
- [`src/`](src/) — note pointing to the platform-specific scripts

Keep credentials, machine-specific settings, databases, and raw test results
outside the repository. The platform guides explain where each demo stores them.

## License

This project uses the [MIT license](LICENSE).
