# Access to the demo box

Two commands: `setup` once, then `connect` whenever you want in.

- **Windows:** double-click `windows\setup.cmd`, then `windows\connect.cmd`
- **Linux:** `bash linux/setup.sh`, then `bash linux/connect.sh`

`setup` installs cloudflared if missing and puts the bundle's key at
`~/.ssh/webmon_key`, pinned host keys included — that key is already authorised,
so there is nothing to send back. Only when you run the scripts from a repo
clone (no key in the bundle) does it mint a key and print one line for you to
send.

`connect` opens the console in your browser and keeps a tunnel open; press
Ctrl+C when done.

Host-key fingerprint to eyeball: `SHA256:YMHd+GfGJYIE8L4TenI4KsZUic8dMR5Jk5xTe5HeMP0</br>`

Credentials for the console: `admin` / `demo123`.

If a local port is busy the scripts pick another one themselves — nothing to
configure.

## If a port fails to bind

`connect` retries on its own. Windows only: if you want the reservation gone
for good, in an admin prompt run `net stop winnat`, then
`netsh int ipv4 set dynamicport tcp start=49152 num=16384`, then
`net start winnat` — setting the range alone does not clear Hyper-V's existing
reservations.
