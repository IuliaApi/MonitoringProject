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

## Run the project

Choose the guide for what you want to do:

- [Windows setup and demo](windows/): install and run the monitoring stack on a
  Windows 11 PC.
- [Linux setup and demo](linux/): install and run it on a clean Linux host. We
  validated Debian 12.15 in VirtualBox; Ubuntu 24.04 still needs a live test.
- [Connect to the remote demo](access/): use the access scripts to open the
  existing demo console through an SSH tunnel.

The `linux/` folder contains the monitoring implementation. The separate
`access/linux/` folder contains connection scripts for someone using a Linux
computer.

Our original plan used Docker on a Debian VPS to monitor a separate laptop.
The native demos described above became our reproducible setup. The initial
plan is still available in [`docs/plan/`](docs/plan/).

## Results and presentation

The Windows guide records a successful up, down, and recovery test. Our local
Debian test also passed: the secondary interface changed from `1` (up) to `2`
(down) and back to `1`, its alarm raised and cleared, and the main link stayed up.

The [VirtualBox screenshots](evidence/linux/) show all three phases of our
local Debian test. The [final PowerPoint](slides/Availability-Monitoring-Windows-Linux.pptx)
explains both implementations and shows the same phases from the remote
Debian demo accessed over SSH.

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
