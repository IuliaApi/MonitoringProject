# Linux live validation screenshots

Captured during the local Debian 12.15 VirtualBox validation on November 30,
2026 (Toronto time), using NetXMS 7.0.5 and Net-SNMP 5.9.3.

| Screenshot | Observed result |
| --- | --- |
| [Baseline](02-baseline-up.png) | SNMP agent available, main and secondary interfaces up, no outstanding alarm. |
| [Secondary down](03-secondary-down-alarm.png) | Secondary status 2 and an outstanding threshold alarm; main status remains 1. |
| [Recovery](04-secondary-recovered.png) | Secondary returns to 1, alarm clears, and threshold raise/rearm events remain visible. |

These captures show the local Linux demo, not the remote webmon deployment or
the Windows demo. Credentials, machine-specific configuration, and raw test
results remain outside the repository. The three screenshots are also embedded
in the final PowerPoint under `slides/`.

The monitoring implementation is in [`linux/`](../../linux/). Scripts in
[`access/linux/`](../../access/linux/) instead connect a Linux client to the
remote demo box.
