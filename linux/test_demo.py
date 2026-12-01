"""Offline regression checks. No privileges, network changes, or services required."""
import contextlib
import copy
import datetime as dt
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import demo


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.main = dict(ifindex=2, ifname='eth0', address='00:11:22:33:44:55', operstate='UP')
        self.secondary = dict(ifindex=3, ifname='eth1', address='00:11:22:33:44:66', operstate='UP',
                              flags=['UP', 'LOWER_UP'], addr_info=[], physical=True)

    @patch.object(demo, 'command', return_value='[]')
    def test_clean_spare_allowed(self, cmd):
        demo.guard(self.main, self.secondary)

    @patch.object(demo, 'command', return_value='[]')
    def test_unknown_spare_requires_carrier(self, cmd):
        wwan = self.secondary | {'operstate': 'UNKNOWN'}
        demo.guard(self.main, wwan)
        with self.assertRaisesRegex(RuntimeError, 'carrier'):
            demo.guard(self.main, wwan | {'flags': ['UP']})

    @patch.object(demo, 'command', return_value='[]')
    def test_main_loopback_down_and_bridged_refused(self, cmd):
        for change in ({'ifindex': 2}, {'ifname': 'lo'}, {'operstate': 'DOWN'},
                       {'master': 'br0'}, {'physical': False}, {'linkinfo': {'info_kind': 'veth'}}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                demo.guard(self.main, self.secondary | change)

    @patch.object(demo, 'command')
    def test_ipv4_ipv6_policy_default_routes_refused(self, cmd):
        for family in ('-4', '-6'):
            cmd.side_effect = lambda *args: json.dumps([{'dev': 'eth1', 'dst': 'default', 'table': 100}]) if family in args else '[]'
            with self.subTest(family=family), self.assertRaises(RuntimeError):
                demo.guard(self.main, self.secondary)

    @patch.object(demo, 'command', return_value='[{"dst":"default","nexthops":[{"dev":"eth1"}]}]')
    def test_multipath_default_refused(self, cmd):
        with self.assertRaises(RuntimeError):
            demo.guard(self.main, self.secondary)

    @patch.object(demo, 'command', return_value='[]')
    def test_numbered_secondary_refused(self, cmd):
        with self.assertRaises(RuntimeError):
            demo.guard(self.main, self.secondary | {'addr_info': [{'local': '192.0.2.1', 'scope': 'global'}]})

    @patch.object(demo, 'command')
    def test_link_local_tcp_refused(self, cmd):
        cmd.side_effect = ['[]', '[]', '0 0 [fe80::1%eth1]:22 [fe80::2%eth1]:12345']
        with self.assertRaises(RuntimeError):
            demo.guard(self.main, self.secondary | {'addr_info': [{'local': 'fe80::1', 'scope': 'link'}]})

    @patch.object(demo, 'links')
    @patch.object(demo, 'discover')
    @patch.object(demo, 'snmp_value', return_value='1')
    def test_replaced_adapter_refused(self, snmp_value, discover, links):
        discover.return_value = {'eth0': 2, 'eth1': 3}
        links.return_value = [self.main, self.secondary | {'address': '00:00:00:00:00:00'}]
        config = {'main': demo.identity(self.main, 2), 'demo': demo.identity(self.secondary, 3)}
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            demo.validate(config)


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.after = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        self.config = dict(uptimeDciId=1, mainDciId=2, demoDciId=3, demoDescription='Demo eth1')
        self.values = [dict(id=i, timestamp=self.after.isoformat(), errorCount=0,
                            value='1', hasActiveThreshold=False) for i in (1, 2, 3)]

    def ready(self, expected='1', alarms=None):
        return demo.phase_ready(self.values, alarms or [], self.config, expected, self.after)

    def test_baseline_and_recovery_require_no_active_alarm(self):
        self.assertTrue(self.ready())
        self.assertFalse(self.ready(alarms=[{'state': 0, 'message': 'Demo eth1 failed'}]))
        self.assertTrue(self.ready(alarms=[{'state': 2, 'message': 'Demo eth1 failed'}]))

    def test_down_requires_threshold_and_outstanding_alarm(self):
        self.values[2].update(value='2', hasActiveThreshold=True)
        self.assertFalse(self.ready('2'))
        self.assertTrue(self.ready('2', [{'state': 0, 'message': 'Demo eth1 failed'}]))

    def test_stale_failed_and_missing_values_refused(self):
        for change in ({'timestamp': (self.after - dt.timedelta(seconds=1)).isoformat()},
                       {'errorCount': 1}, {'timestamp': None}):
            original = copy.deepcopy(self.values)
            self.values[0].update(change)
            self.assertFalse(self.ready())
            self.values = original
        self.values.pop()
        self.assertFalse(self.ready())

    def test_main_down_refused(self):
        self.values[1]['value'] = '2'
        self.assertFalse(self.ready())


class RecoveryTests(unittest.TestCase):
    def test_recovery_helper_refuses_replacement(self):
        spec = importlib.util.spec_from_file_location('restore', Path(__file__).with_name('restore-interface.py'))
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        with patch.object(helper.subprocess, 'check_output', return_value='[{"ifindex": 3, "ifname": "eth1", "address": "new"}]'), \
             patch.object(helper.subprocess, 'run') as run:
            with self.assertRaises(RuntimeError):
                helper.restore('eth1', '3', 'old')
            run.assert_not_called()

    def test_failure_after_down_restores_and_records_failure(self):
        config = dict(main={'ifname': 'eth0'}, demo={'ifname': 'eth1', 'ifindex': 3, 'address': 'mac'})
        api = contextlib.nullcontext(object())
        fake_fcntl = types.SimpleNamespace(flock=lambda *a: None, LOCK_EX=1, LOCK_NB=2)
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            (state / 'monitor.json').write_text(json.dumps(config))
            with patch.dict(sys.modules, fcntl=fake_fcntl), patch.object(demo, 'STATE', state), \
                 patch.object(demo, 'validate'), patch.object(demo, 'API', return_value=api), \
                 patch.object(demo, 'links', return_value=[dict(ifindex=3, ifname='eth1', address='mac',
                                                               operstate='UNKNOWN', flags=['UP', 'LOWER_UP'])]), \
                 patch.object(demo, 'wait_phase', side_effect=[None, RuntimeError('No fresh down samples')]), \
                 patch.object(demo, 'command', side_effect=lambda *args: '' if 'list-units' in args else '/usr/sbin/ip') as cmd:
                with self.assertRaisesRegex(RuntimeError, 'fresh down'):
                    demo.run_demo(20)
            calls = [c.args for c in cmd.call_args_list]
            down = next(i for i, args in enumerate(calls) if args[-1] == 'down')
            recovery = next(i for i, args in enumerate(calls) if 'restore-interface.py' in ' '.join(args) and args[0] == '/usr/bin/python3')
            self.assertLess(down, recovery)
            self.assertTrue(any(args[0] == 'systemd-run' for args in calls[:down]))
            self.assertTrue(any(args[:2] == ('systemctl', 'stop') for args in calls[recovery + 1:]))
            results = json.loads((state / 'test-results.json').read_text())
            self.assertFalse(results['passed'])
            self.assertTrue(results['adapterRestored'])


if __name__ == '__main__':
    unittest.main()
