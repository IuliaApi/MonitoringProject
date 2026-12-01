# Access to the demo box

Use these scripts to connect to the existing remote demo. Run `setup` once on
your computer, then use `connect` whenever you need the console. From this folder:

- **Windows:** double-click `windows\setup.cmd`, then `windows\connect.cmd`
- **Linux:** `bash linux/setup.sh`, then `bash linux/connect.sh`

`setup` installs cloudflared if needed and configures the SSH key and pinned
host keys. If you received an access bundle, its key is copied to
`~/.ssh/webmon_key` and is already authorised. If you cloned the repository
without a key, setup creates one and prints the public key for you to send to
the person managing the demo. Share only that public key.

`connect` opens the console in your browser. Keep the terminal open while you
use it, then press Ctrl+C to close the tunnel when you finish.

After signing in, select **Dashboards → Linux SNMP Interface Demo** in the
left sidebar. The console's initial view may be blank until you select the
dashboard. It shows the live SNMP indicators, interface history, and alarms.
See the [live Debian evidence](../evidence/remote-debian/) for the SSH
connection and dashboard captures.

If the browser does not open, use the console URL printed by `connect` while
its terminal is still running.

Expected host-key fingerprint: `SHA256:YMHd+GfGJYIE8L4TenI4KsZUic8dMR5Jk5xTe5HeMP0`

Credentials for the console: `admin` / `demo123`.

The scripts choose another local port if one is busy, so you usually do not
need to set a port yourself.

The `linux/` and `windows/` folders here are for connecting from those operating
systems. To install the monitoring stack itself, use the top-level
[`linux/`](../linux/) or [`windows/`](../windows/) guide.

## If a port fails to bind

`connect` retries automatically. On Windows, persistent binding problems can
come from WinNAT or Hyper-V port reservations. If that is the cause, the following
commands reset the dynamic port range and restart WinNAT. Run them in an
administrator terminal when it is safe to interrupt networking for containers
or virtual machines:

```powershell
net stop winnat
netsh int ipv4 set dynamicport tcp start=49152 num=16384
net start winnat
```

Changing the range alone does not clear existing Hyper-V reservations.
