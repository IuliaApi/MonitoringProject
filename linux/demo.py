#!/usr/bin/env python3
"""Native Linux NetXMS 7.0 SNMP demo; Python standard library only."""
import argparse
import contextlib
import datetime as dt
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import tempfile
import time
import urllib.request
import uuid

STATE = Path('/var/lib/netxms-snmp-demo')
def _api_port():
    """WebAPI port: NXMC_PORT, else the Port in the installed netxmsd.conf.

    The installer hardcodes 8000; hosts that already use it (or containers on
    the host network) need the configured port instead of a constant.
    """
    if os.environ.get('NXMC_PORT'):
        return os.environ['NXMC_PORT']
    try:
        lines = (STATE / 'netxmsd.conf').read_text().splitlines()
    except OSError:
        return '8000'
    section = None
    for line in lines:
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1]
        elif section == 'WEBAPI' and line.startswith('Port') and '=' in line:
            return line.split('=', 1)[1].strip()
    return '8000'


BASE = 'http://127.0.0.1:' + _api_port() + '/v1'

STATUS = '1.3.6.1.2.1.2.2.1.8'
NAME = '1.3.6.1.2.1.31.1.1.1.1'
UPTIME = '1.3.6.1.2.1.1.3.0'


def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE).strip()


def save(name, value):
    target = STATE / name
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(target)


def now():
    return dt.datetime.now(dt.timezone.utc)


def timestamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))


@contextlib.contextmanager
def snmp_config():
    # Avoid putting the community in process arguments or repository files.
    with tempfile.TemporaryDirectory(prefix='snmp-', dir=STATE) as directory:
        community = json.loads((STATE / 'credentials.json').read_text())['community']
        Path(directory, 'snmp.conf').write_text('defCommunity ' + community + '\n')
        yield dict(os.environ, SNMPCONFPATH=directory, MIBS='')


def snmp(tool, oid):
    with snmp_config() as env:
        return subprocess.check_output(
            [tool, '-v2c', '-t', '2', '-r', '0', '-On', '-Oq', '-Ot', '127.0.0.1', oid],
            env=env, text=True, stderr=subprocess.PIPE).strip()


def snmp_value(oid):
    fields = shlex.split(snmp('snmpget', oid))
    if len(fields) != 2 or fields[0].lstrip('.') != oid:
        raise RuntimeError('Unexpected SNMP response for ' + oid)
    return fields[1]


def links():
    result = json.loads(command('ip', '-j', '-d', 'address', 'show'))
    for link in result:
        link['physical'] = Path('/sys/class/net', link['ifname'], 'device').exists()
    return result


def discover():
    # Discover actual SNMP indices; do not assume kernel and SNMP indices match.
    result = {}
    for line in snmp('snmpwalk', NAME).splitlines():
        fields = shlex.split(line)
        if len(fields) == 2 and fields[0].lstrip('.').startswith(NAME + '.'):
            result[fields[1]] = int(fields[0].rsplit('.', 1)[1])
    if not result:
        raise RuntimeError('No IF-MIB ifName table returned by local SNMP agent.')
    return result


def identity(link, index):
    return {key: link[key] for key in ('ifname', 'ifindex', 'address')} | {'snmpIndex': index}


def guard(main, demo):
    if main['ifindex'] == demo['ifindex'] or main['ifname'] == 'lo' or demo['ifname'] == 'lo':
        raise RuntimeError('Select distinct main and secondary interfaces, excluding loopback.')
    # WWAN adapters report operstate UNKNOWN while the link is up; carrier is
    # the reliable signal there, so accept UNKNOWN only when carrier is 1.
    demo_carrier = Path('/sys/class/net', demo['ifname'], 'carrier').read_text().strip()
    if main.get('operstate') != 'UP' or demo.get('operstate') not in ('UP', 'UNKNOWN') or demo_carrier != '1':
        raise RuntimeError('Both interfaces must have carrier and be operationally UP.')
    if not demo.get('physical') or demo.get('master') or demo.get('linkinfo', {}).get('info_kind'):
        raise RuntimeError('Use a dedicated Ethernet adapter (physical or VM-emulated), outside bridges, bonds, and VLANs.')
    for family in ('-4', '-6'):
        routes = json.loads(command('ip', '-j', family, 'route', 'show', 'table', 'all'))
        if any(r.get('dst', 'default') in ('default', '0.0.0.0/0', '::/0')
               and (r.get('dev') == demo['ifname'] or any(h.get('dev') == demo['ifname'] for h in r.get('nexthops', [])))
               for r in routes):
            raise RuntimeError('Refusing an interface with a default route (including policy tables).')
    # This conservative demo uses an unnumbered spare cable/adapter. Link-local is OK.
    if any(a.get('scope') == 'global' for a in demo.get('addr_info', [])):
        raise RuntimeError('Secondary has an IP address with global scope; use an unused adapter.')
    local = {a['local'] for a in demo.get('addr_info', [])}
    connections = command('ss', '-Htn', 'state', 'established')
    for line in connections.splitlines():
        for endpoint in line.split():
            host = endpoint.rsplit(':', 1)[0].strip('[]').split('%', 1)[0]
            if host in local:
                raise RuntimeError('Secondary has an established TCP connection.')


class API:
    def __enter__(self):
        self.token = None
        credentials = json.loads((STATE / 'credentials.json').read_text())
        login = self.call('POST', '/login', {k: credentials[k] for k in ('username', 'password')})
        self.token = login['token']
        if login.get('changePassword'):
            self.call('PUT', f"/users/{login['userId']}", {'flags': {'changePassword': False}})
        return self

    def __exit__(self, *exc):
        try:
            self.call('POST', '/logout', {})
        except Exception:
            pass

    def call(self, method, path, body=None):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        request = urllib.request.Request(BASE + path,
            data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
        # Bypass environment HTTP proxies for local credentials and API calls.
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10) as response:
            data = response.read()
        return json.loads(data) if data else None


def provision(api, main, demo):
    roots = api.call('GET', '/objects')
    infrastructure = next(r for r in roots if r['class'] == 'ServiceRoot')
    dashboards = next(r for r in roots if r['class'] == 'DashboardRoot')
    nodes = api.call('GET', f"/objects?parent={infrastructure['id']}")
    node = None
    for candidate in nodes:
        if candidate['class'] == 'Node':
            detail = api.call('GET', f"/objects/{candidate['id']}")
            if detail.get('capabilities', {}).get('isLocalMgmt') and detail.get('ipAddress', {}).get('address') == '127.0.0.1':
                node = detail
                break
    if node is None:
        raise RuntimeError('Loopback management node not ready. Check netxms-demo and retry.')
    node_id = node['id']
    community = json.loads((STATE / 'credentials.json').read_text())['community']
    api.call('PATCH', f'/objects/{node_id}/snmp',
        {'version': '2c', 'port': 161, 'authName': community, 'settingsLocked': True})
    path = f'/objects/{node_id}/data-collection/configuration'
    existing = api.call('GET', path)

    def metric(tag, oid, description, uptime=False):
        definition = dict(type='item', name=oid, description=description, origin='snmp',
            status='active', dataType='uint32' if uptime else 'int32', snmpPort=161,
            pollingScheduleType='custom', pollingInterval='10', retentionType='custom',
            retentionTime='7', systemTag='linux-snmp-demo.' + tag,
            thresholds=[dict(function='error' if uptime else 'last',
                condition='greaterOrEqual' if uptime else 'notEqual', value='1', sampleCount=1,
                activationEvent='SYS_THRESHOLD_REACHED', deactivationEvent='SYS_THRESHOLD_REARMED')])
        current = next((d for d in existing if d.get('systemTag') == definition['systemTag']), None)
        if current:
            if len(current.get('thresholds', [])) == 1:
                definition['thresholds'][0]['id'] = current['thresholds'][0]['id']
            api.call('PATCH', f"{path}/{current['id']}", definition)
            return current['id']
        return api.call('POST', path, definition)['id']

    description = f"Demo {demo['ifname']} operational status (1=up, 2=down)"
    uptime_id = metric('uptime', UPTIME, 'Linux SNMP agent uptime (hundredths of a second)', True)
    main_id = metric('main', f"{STATUS}.{main['snmpIndex']}", f"Main {main['ifname']} operational status (1=up, 2=down)")
    demo_id = metric('secondary', f"{STATUS}.{demo['snmpIndex']}", description)
    name = 'Linux SNMP Interface Demo'
    children = api.call('GET', f"/objects?parent={dashboards['id']}")
    dashboard = next((d for d in children if d['class'] == 'Dashboard' and d['name'] == name), None)
    if dashboard is None:
        dashboard = api.call('POST', '/objects', {'class': 'Dashboard', 'name': name, 'parentId': dashboards['id']})
    layout = {'horizontalSpan': 2, 'heightHint': 230, 'grabVerticalSpace': True}
    indicators = [dict(type=1, objectId=node_id, dciId=i, label=label) for i, label in
                  ((uptime_id, 'Host SNMP availability'), (main_id, main['ifname'] + ' main'), (demo_id, demo['ifname'] + ' demo'))]
    content = dict(numColumns=2, scrollable=False, elements=[
        dict(type=6, layout=dict(horizontalSpan=2, heightHint=90, grabVerticalSpace=False),
             data=dict(title='Live status: green = available/up', numColumns=3, labelType=1,
                       shape=2, fullColorRange=False, elements=indicators)),
        dict(type=1, layout=layout, data=dict(title='ifOperStatus: 1=UP, 2=DOWN; polls every 10 seconds',
             refreshRate=10, timeUnits=0, timeRange=5, showLegend=True, extendedLegend=True,
             autoScale=False, minYScaleValue=0, maxYScaleValue=3, modifyYBase=True, showGrid=True,
             lineWidth=2, yAxisLabel='ifOperStatus', dciList=[
                 dict(nodeId=node_id, dciId=main_id, type=1, name=main['ifname']),
                 dict(nodeId=node_id, dciId=demo_id, type=1, name=demo['ifname'])])),
        dict(type=11, layout=layout, data=dict(title='Interface alarms', objectId=node_id, severityFilter=30, stateFilter=255)),
        dict(type=24, layout=layout, data=dict(title='Recent polling events', objectId=node_id,
             maxEvents=100, timeRangeMinutes=60, eventCodes='17,18'))])
    api.call('PUT', f"/objects/{dashboard['id']}/dashboard", content)
    save('monitor.json', dict(nodeId=node_id, uptimeDciId=uptime_id, mainDciId=main_id,
         demoDciId=demo_id, demoDescription=description, main=main, demo=demo))


def phase_ready(values, alarms, config, expected, after):
    ids = [config[k] for k in ('uptimeDciId', 'mainDciId', 'demoDciId')]
    fresh = {v['id']: v for v in values if v['id'] in ids and v.get('timestamp')
             and v.get('errorCount') == 0 and timestamp(v['timestamp']) >= after}
    active = [a for a in alarms if a['state'] in (0, 1) and config['demoDescription'] in a['message']]
    alarm = expected == '2'
    return (len(fresh) == 3 and str(fresh[config['mainDciId']]['value']) == '1'
            and str(fresh[config['demoDciId']]['value']) == expected
            and fresh[config['demoDciId']].get('hasActiveThreshold') == alarm
            and bool(active) == alarm)


def wait_phase(api, config, name, expected, after, results):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        main = next(x for x in links() if x['ifname'] == config['main']['ifname'])
        if main.get('operstate') != 'UP':
            raise RuntimeError('Main interface lost carrier.')
        values = api.call('GET', f"/objects/{config['nodeId']}/data-collection/current-values")['values']
        alarms = api.call('GET', f"/alarms?rootObject={config['nodeId']}")
        if phase_ready(values, alarms, config, expected, after):
            wanted = [config[k] for k in ('uptimeDciId', 'mainDciId', 'demoDciId')]
            results['phases'].append(dict(name=name, observedAt=now().isoformat(),
                values=[v for v in values if v['id'] in wanted],
                activeDemoAlarm=expected == '2'))
            print(f'{name}: secondary={expected}, main=1, SNMP responding; alarm={expected == "2"}', flush=True)
            return
        time.sleep(1)
    raise RuntimeError('Timed out waiting for fresh samples and alarm state: ' + name)


def validate(config):
    current = {link['ifname']: link for link in links()}
    indices = discover()
    for role in ('main', 'demo'):
        saved = config[role]
        link = current.get(saved['ifname'])
        if link is None or identity(link, indices.get(saved['ifname'])) != saved:
            raise RuntimeError('Interface identity changed; rerun configure.')
        if snmp_value(f"{STATUS}.{saved['snmpIndex']}") != '1':
            raise RuntimeError('Both SNMP interface states must be 1 (up).')
    guard(current[config['main']['ifname']], current[config['demo']['ifname']])


def run_demo(hold):
    import fcntl
    with (STATE / 'demo.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if command('systemctl', 'list-units', '--type=timer', '--state=active',
                   '--no-legend', '--plain', 'netxms-demo-restore-*'):
            raise RuntimeError('A previous recovery timer is pending; inspect it and restore the adapter before rerunning.')
        config = json.loads((STATE / 'monitor.json').read_text())
        validate(config)
        demo = config['demo']
        ip = command('which', 'ip')
        restore = ('/usr/bin/python3', '/usr/local/libexec/netxms-snmp-demo/restore-interface.py',
                   demo['ifname'], str(demo['ifindex']), demo['address'])
        unit = 'netxms-demo-restore-' + uuid.uuid4().hex
        result = dict(started=now().isoformat(), passed=False, phases=[])
        scheduled = False
        changed = False
        with API() as api:
            try:
                wait_phase(api, config, 'baseline-up', '1', now(), result)
                validate(config)
                command('systemd-run', '--unit=' + unit, '--on-active=240s', '--timer-property=AccuracySec=1s',
                        *restore)
                scheduled = True
                # Kernel name, index, MAC and SNMP index verified immediately before mutation.
                validate(config)
                after = now()
                changed = True
                command(ip, 'link', 'set', 'dev', demo['ifname'], 'down')
                wait_phase(api, config, 'interface-down', '2', after, result)
                for _ in range(hold):
                    main_link = next(x for x in links() if x['ifname'] == config['main']['ifname'])
                    if main_link.get('operstate') != 'UP':
                        raise RuntimeError('Main interface lost carrier during hold.')
                    time.sleep(1)
                after = now()
                command(*restore)
                changed = False
                wait_phase(api, config, 'interface-recovered', '1', after, result)
                result['passed'] = True
                print('PASS: SNMP 1 -> 2 -> 1, alarm raised and cleared, main stayed up.')
            except BaseException as exc:
                result['error'] = type(exc).__name__ + ': ' + str(exc)
                raise
            finally:
                try:
                    if changed:
                        command(*restore)
                    current = next((x for x in links() if x['ifindex'] == demo['ifindex']), {})
                    restored = current.get('operstate') == 'UP' and current.get('address') == demo['address']
                    result['adapterRestored'] = restored
                    if scheduled and restored:
                        command('systemctl', 'stop', unit + '.timer')
                finally:
                    result['finished'] = now().isoformat()
                    save('test-results.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('discover')
    configure = sub.add_parser('configure')
    configure.add_argument('--main', required=True)
    configure.add_argument('--secondary', required=True)
    run = sub.add_parser('run')
    run.add_argument('--hold', type=int, choices=range(20, 91), default=45, metavar='20..90')
    sub.add_parser('credentials')
    args = parser.parse_args()
    if os.name != 'posix' or os.geteuid() != 0:
        parser.error('Run on Linux with sudo.')
    os.umask(0o077)
    if args.action == 'discover':
        indices = discover()
        for link in links():
            print(f"{link['ifname']:16} kernel={link['ifindex']} SNMP={indices.get(link['ifname'], '?')} state={link.get('operstate')}")
    elif args.action == 'credentials':
        c = json.loads((STATE / 'credentials.json').read_text())
        print(f"Console: http://127.0.0.1:4788/nxmc/\nUsername: {c['username']}\nPassword: {c['password']}\nKeep these details private.")
    elif args.action == 'configure':
        current = {link['ifname']: link for link in links()}
        main_link, demo_link = current[args.main], current[args.secondary]
        guard(main_link, demo_link)
        indices = discover()
        for link in (main_link, demo_link):
            if snmp_value(f"{STATUS}.{indices[link['ifname']]}") != '1':
                raise RuntimeError('Both SNMP interface states must be 1 (up).')
        with API() as api:
            provision(api, identity(main_link, indices[args.main]), identity(demo_link, indices[args.secondary]))
        print('Configured. Open Dashboards > Linux SNMP Interface Demo in the console.')
    else:
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        run_demo(args.hold)


if __name__ == '__main__':
    main()
