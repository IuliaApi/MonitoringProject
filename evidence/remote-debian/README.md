# Live Debian demo over SSH

The presentation uses the remote Debian 12 demo. The SSH connection goes
through Cloudflare, and the console opens through an SSH port forward to
Tomcat in the Debian Docker environment. NetXMS polls the local Net-SNMP
agent for agent reachability and interface status.

The captures are from December 1, 2026.

| Evidence | What it shows |
| --- | --- |
| [SSH connection](01-ssh-connection.png) | OpenSSH public-key authentication, Debian 12 reporting Docker, the three services active, and HTTP 200 from the NetXMS console. The image displays the relevant lines from the live OpenSSH check. |
| [NetXMS console](02-dashboard-access.png) | The Linux SNMP Interface Demo selected in the console opened through the tunnel. |
| [Baseline](03-baseline-up.png) | SNMP responds and both links are up. |
| [Spare WWAN link down](04-secondary-down-alarm.png) | The spare reports 2 and raises an alarm. The main Wi-Fi link stays at 1. |
| [Recovery](05-secondary-recovered.png) | The spare returns to 1 and NetXMS clears the alarm. |

Use the [access guide](../../access/) to open the live console. The
[PowerPoint](../../slides/Availability-Monitoring-Windows-Linux.pptx) shows the
dashboard phases on slides 11–13 and the SSH connection on slide 20. The
[VirtualBox captures](../linux/) document the earlier local validation.
