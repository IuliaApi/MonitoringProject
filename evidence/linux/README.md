# Local VirtualBox validation screenshots

We took these screenshots during our Debian 12.15 VirtualBox test on November
30, 2026 (Toronto time). The demo used NetXMS 7.0.5 and Net-SNMP 5.9.3.

| Screenshot | Observed result |
| --- | --- |
| [Baseline](02-baseline-up.png) | SNMP agent available, main and secondary interfaces up, no outstanding alarm. |
| [Secondary down](03-secondary-down-alarm.png) | Secondary status 2 and an outstanding threshold alarm; main status remains 1. |
| [Recovery](04-secondary-recovered.png) | Secondary returns to 1, alarm clears, and threshold raise/rearm events remain visible. |

Together, the captures show the secondary interface going down and recovering
while the main link stays up. They come from our local Linux demo. The Windows
and remote webmon setups have their own documentation.

The [remote Debian evidence](../remote-debian/) shows the SSH connection and
the dashboard captures used in the
[final PowerPoint](../../slides/Availability-Monitoring-Windows-Linux.pptx).
Credentials, machine-specific configuration, and raw test results stay outside
the repository.

To run this demo, follow the [`linux/` guide](../../linux/). To connect a Linux
computer to the remote demo box, use [`access/linux/`](../../access/linux/).
