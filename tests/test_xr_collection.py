"""IOS XR profile attribution, timestamp policy, and complete collection journeys.

All transcripts and keys are original synthetic data. The optional SSH test
connects only to an ephemeral loopback emulator; it is not a hardware test.
"""
from __future__ import annotations

import asyncio
import base64
from contextlib import redirect_stdout
from dataclasses import replace
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

from atlas_collector.cli import main
from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError, Fingerprint
from atlas_collector import demo, demo_xr
from atlas_collector.engine import Collector
from atlas_collector.evidence import digest
from atlas_collector.preparation import preparation_response, resolve_preparation
from atlas_collector.profiles import fingerprint, order_plan, resolve_plan
from atlas_collector.scope import Scope
from atlas_collector.transport import ReplayReply, ReplaySession, SSHSession
from atlas_collector.xr_support import paging_timestamp, parse_timestamp_line, parse_xr_inventory


XR = Fingerprint('cisco', 'iosxr', '7.8.2')
COMMANDS = ['show version', 'terminal length 0', 'show lldp neighbors detail',
            'show cdp neighbors detail', 'show interface', 'show inventory all']


class XRProfileAndHeaderTests(unittest.TestCase):
    def test_exact_xr_commands_and_version_policy_are_separate_from_xe(self):
        for version in ('7.0.1', '7.8.2', '7.11.1', '7.9.2.03', '7.8.2-build1'):
            plan = order_plan(resolve_plan(replace(XR, version=version)))
            self.assertEqual([p.alternatives for p in plan], [(c,) for c in COMMANDS[2:]])
            self.assertEqual([p.parser for p in plan], ['xr_lldp', 'xr_cdp', 'xr_interfaces', 'xr_inventory'])
            self.assertEqual([p.command for p in resolve_preparation(replace(XR, version=version))],
                             ['terminal length 0'])
        xe = resolve_plan(Fingerprint('cisco', 'iosxe', '17.12.4'))
        self.assertIn(('show interfaces',), [p.alternatives for p in xe])
        self.assertFalse(any(p.parser.startswith('xr_') for p in xe if p.parser))

    def test_unknown_ambiguous_and_out_of_policy_identity_cannot_collect_xr(self):
        for version in ('6.8.2', '8.1.1', '17.8.2', '7.8', '7.8.2junk', '7.8.2;',
                        '7.8.2\nreload', '７.8.2', '', None):
            with self.subTest(version=version), self.assertRaises(CollectionError):
                resolve_plan(replace(XR, version=version))
        with self.assertRaises(CollectionError):
            resolve_plan(fingerprint(demo.VERSION + demo_xr.VERSION))

    def test_xr_parser_cannot_be_rebound_to_another_command(self):
        for spec in resolve_plan(XR):
            with self.subTest(parser=spec.parser), self.assertRaisesRegex(
                    CollectionError, 'xr_command_parser_mismatch'):
                order_plan((replace(spec, alternatives=('show ip route',)),))
            with self.assertRaisesRegex(CollectionError, 'xr_command_parser_mismatch'):
                order_plan((replace(spec, alternatives=spec.alternatives + ('show version',)),))

    def test_conflicting_same_family_banners_are_ambiguous_in_either_order(self):
        for version in ('6.5.3', '8.1.1', '7.9.2'):
            other = 'Cisco IOS XR Software, Version ' + version + '\n'
            for body in (demo_xr.VERSION + other, other + demo_xr.VERSION):
                with self.subTest(version=version, body=body):
                    identity = fingerprint(body)
                    self.assertEqual(identity.confidence, 'ambiguous')
                    with self.assertRaises(CollectionError):
                        resolve_plan(identity)
        self.assertEqual(fingerprint(demo_xr.VERSION * 2).version, '7.8.2')

    def test_timestamp_is_an_observed_label_and_retains_its_original_line(self):
        for value in (demo_xr.TIMESTAMP, 'Thu Jul 26 06:37:56.311 IST',
                      'Sun Feb 29 23:59:59.999 CEST', ' Fri Dec  1 00:00:00.000 UTC\r'):
            with self.subTest(value=value):
                observed = parse_timestamp_line(value, 8)
                self.assertFalse(observed['clock_verified'])
                self.assertEqual(observed['source_span'], {'start_line': 8, 'end_line': 8})
        observed = paging_timestamp('\n \t\r\n' + demo_xr.TIMESTAMP + '\r\n')
        self.assertEqual(observed['source_span']['start_line'], 3)

    def test_timestamp_range_control_and_surplus_text_are_rejected(self):
        invalid = ('', ' ', 'Fri Dec 32 03:00:00.000 UTC', 'Fri Apr 31 03:00:00.000 UTC',
                   'Fri Dec 11 24:00:00.000 UTC', 'Fri Dec 11 03:60:00.000 UTC',
                   'Fri Dec 11 03:00:60.000 UTC', 'Fri Dec 11 03:00:00 UTC',
                   'Fri Dec 11 03:00:00.000 UTC+3', '\x00' + demo_xr.TIMESTAMP,
                   demo_xr.TIMESTAMP + '\x7f', demo_xr.TIMESTAMP + '\r\r',
                   demo_xr.TIMESTAMP + '\nDenied', demo_xr.TIMESTAMP + '\n' + demo_xr.TIMESTAMP,
                   'x' * 513, '\u2028' + demo_xr.TIMESTAMP)
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(paging_timestamp(value))

    def test_preparation_acknowledgement_depends_on_the_platform(self):
        xe = Fingerprint('cisco', 'iosxe', '17.12.4')
        self.assertTrue(preparation_response(XR, demo_xr.TIMESTAMP)['accepted'])
        self.assertFalse(preparation_response(XR, '')['accepted'])
        self.assertTrue(preparation_response(xe, '')['accepted'])
        self.assertFalse(preparation_response(xe, demo_xr.TIMESTAMP)['accepted'])

    def test_inventory_header_preserves_exact_body_line_numbers(self):
        result = parse_xr_inventory(demo_xr.INVENTORY)
        self.assertEqual(len(result['rows']), 3)
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['headers'][0]['source_span']['start_line'], 1)
        self.assertEqual(result['rows'][0]['source_span']['start_line'], 2)
        self.assertIsNone(result['rows'][2]['serial_number'])

    def test_late_repeated_and_control_headers_cannot_disappear(self):
        component = 'NAME: "R", DESCR: "synthetic"\nPID: SYN, VID: , SN: TEST\n'
        for body in (component + demo_xr.TIMESTAMP,
                     demo_xr.TIMESTAMP + '\n' + demo_xr.TIMESTAMP + '\n' + component,
                     '\x1c\n' + component, ' ' * 4097 + '\n' + component):
            with self.subTest(body=body):
                result = parse_xr_inventory(body)
                self.assertGreater(result['unparsed_count'], 0)
        self.assertEqual(parse_xr_inventory('\x1c\n' + demo_xr.TIMESTAMP + '\n' + component)['headers'], [])

    def test_inventory_does_not_claim_empty_success_and_bounds_payload(self):
        for body in ('', demo_xr.TIMESTAMP, 'x' * 2_000_001, '\n' * 50_000):
            with self.subTest(length=len(body)):
                self.assertFalse(parse_xr_inventory(body)['recognized'])
        component = 'NAME: "R", DESCR: "synthetic"\nPID: SYN, VID: , SN: TEST\n'
        result = parse_xr_inventory(component * 4097)
        self.assertEqual(len(result['rows']), 4096)
        self.assertEqual(result['rows_omitted'], 1)
        self.assertGreater(result['unparsed_count'], 0)
        self.assertLessEqual(len(result['unparsed_lines']), 100)


class XRCollectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.counter = 0
        self.sessions = {}
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)),
                             expand_neighbors=False, concurrency=1, lease_seconds=5,
                             command_timeout=1, idle_timeout=.5)

    def collector(self, overrides=None, *, config=None, data=None, transform=None, output=None,
                  mode='synthetic-replay-iosxr', per_command_limits=None, **limits):
        self.counter += 1
        fixtures = data or demo_xr.fixtures()
        fixtures['192.0.2.1'].update(overrides or {})
        owner = self
        class Session(ReplaySession):
            async def execute(self, command):
                previous = self.command_timeout, self.idle_timeout
                if command in (per_command_limits or {}):
                    self.command_timeout, self.idle_timeout = per_command_limits[command]
                try:
                    result = await super().execute(command)
                    return transform(command, result) if transform else result
                finally:
                    self.command_timeout, self.idle_timeout = previous
        def factory(address):
            session = Session(fixtures[address], prompt=demo_xr.PROMPT, settle_time=.005,
                              **{'command_timeout': 1, 'idle_timeout': .5, **limits})
            owner.sessions[address] = session
            return session
        obj = Collector(config or self.config, output or self.root / str(self.counter), factory, mode=mode)
        self.addCleanup(obj.close)
        return obj

    @staticmethod
    def command(device, key):
        return next(c for c in device['commands'] if c['key'] == key)

    async def test_full_xr_profile_records_exact_commands_facts_and_hashes(self):
        collector = self.collector()
        report = await collector.run()
        device, = report['devices']
        self.assertEqual(device['outcome'], 'complete', device['reasons'])
        self.assertEqual(self.sessions['192.0.2.1'].executed, COMMANDS)
        self.assertEqual(set(device['facts']), {'lldp', 'cdp', 'interfaces', 'inventory', 'vrf_route_plan'})
        self.assertEqual(len(device['facts']['interfaces']['rows']), 3)
        self.assertEqual(len(device['facts']['inventory']['rows']), 3)
        prep = self.command(device, 'session_paging')
        self.assertTrue(prep['acknowledgement']['accepted'])
        self.assertFalse(prep['acknowledgement']['timestamp']['clock_verified'])
        for command in device['commands']:
            for attempt in command['attempts']:
                raw = (collector.output / attempt['raw_path']).read_bytes()
                self.assertEqual(raw, base64.b64decode(attempt['raw_b64']))
                self.assertEqual(digest(raw), attempt['sha256'])
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_xr_neighbor_discovery_deduplicates_protocols_and_cycles(self):
        collector = self.collector(config=demo_xr.demo_config())
        report = await collector.run()
        self.assertEqual(set(self.sessions), {'192.0.2.1', '192.0.2.2', '192.0.2.3'})
        self.assertEqual({k: v for k, v in report['snapshot']['counts'].items() if v},
                         {'complete': 2, 'unsupported': 1})
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(self.sessions['192.0.2.3'].executed, ['show version'])
        for device in report['devices']:
            if device['outcome'] == 'complete':
                self.assertEqual({n['protocol'] for n in device['neighbors']}, {'lldp', 'cdp'})
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_mixed_xe_and_xr_snapshot_keeps_platform_plans_separate(self):
        data = {'192.0.2.1': demo.fixtures()['192.0.2.1'],
                '192.0.2.2': demo_xr.fixtures()['192.0.2.2']}
        config = replace(self.config, expand_neighbors=True)
        report = await self.collector(config=config, data=data, mode='synthetic-mixed-test').run()
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual({d['fingerprint']['os'] for d in report['devices']}, {'iosxe', 'iosxr'})
        self.assertIn('show interfaces', self.sessions['192.0.2.1'].executed)
        self.assertNotIn('show interface', self.sessions['192.0.2.1'].executed)
        self.assertEqual(self.sessions['192.0.2.2'].executed, COMMANDS)

    async def test_vrf_opt_in_is_explicitly_blocked_on_xr_before_observations(self):
        report = await self.collector(config=replace(self.config, collect_vrf_routes=True)).run()
        device, = report['devices']
        plan = device['facts']['vrf_route_plan']
        self.assertEqual((plan['status'], plan['reason'], plan['planned_count']),
                         ('blocked', 'platform_not_supported', 0))
        self.assertFalse(plan['platform_supported'])
        self.assertEqual(self.command(device, 'vrf_route_plan')['requires'], ['identity'])
        self.assertEqual(device['outcome'], 'partial')
        self.assertEqual(self.sessions['192.0.2.1'].executed, COMMANDS)
        self.assertIn('interfaces', device['facts'])

    async def test_bad_setup_retains_response_and_continues_with_visible_partial(self):
        for body in ('', demo_xr.TIMESTAMP + '\nSYNTHETIC setup failed\n',
                     demo_xr.TIMESTAMP + '\n' + demo_xr.TIMESTAMP):
            with self.subTest(body=body):
                report = await self.collector({'terminal length 0': body}).run()
                device, = report['devices']
                prep = self.command(device, 'session_paging')
                self.assertEqual(prep['status'], 'preparation_unexpected_output')
                self.assertEqual(prep['continuation'], 'bounded_pager')
                self.assertFalse(prep['applied'])
                self.assertEqual(prep['attempts'][0]['text'], body.strip())
                self.assertEqual(device['outcome'], 'partial')
                self.assertIn('inventory', device['facts'])

    async def test_denial_and_unsupported_output_do_not_trigger_an_xe_fallback(self):
        for body, outcome in (('% Authorization failed.\n', 'denied'),
                              ("% Invalid input detected at '^' marker.\n", 'unsupported')):
            with self.subTest(outcome=outcome):
                report = await self.collector({'show lldp neighbors detail': body}).run()
                device, = report['devices']
                self.assertEqual(self.command(device, 'lldp')['status'], outcome)
                self.assertNotIn('lldp', device['facts'])
                self.assertIn('inventory', device['facts'])
                self.assertEqual(self.sessions['192.0.2.1'].executed, COMMANDS)

    async def test_command_mismatch_at_each_stage_retains_raw_and_stops_session(self):
        for requested, key, length in (('show version', 'identity', 1),
                                        ('terminal length 0', 'session_paging', 2),
                                        ('show lldp neighbors detail', 'lldp', 3)):
            with self.subTest(requested=requested):
                transform = lambda command, result: replace(result, command='show ip route') if command == requested else result
                collector = self.collector(transform=transform)
                report = await collector.run()
                device, = report['devices']
                record = self.command(device, key)
                self.assertEqual(record['status'], 'command_context_mismatch')
                self.assertEqual(record['attempts'][0]['requested_command'], requested)
                self.assertEqual(record['attempts'][0]['command'], 'show ip route')
                self.assertTrue((collector.output / record['attempts'][0]['raw_path']).is_file())
                self.assertEqual(len(self.sessions['192.0.2.1'].executed), length)
                self.assertNotIn('lldp', device['facts'])

    async def test_timeout_or_disconnect_withholds_later_observations(self):
        for reply, status in ((ReplayReply(('partial XR output',), append_prompt=False), 'timeout'),
                              (ReplayReply(('partial XR output',), append_prompt=False, eof=True), 'disconnected')):
            with self.subTest(status=status):
                # The fault deadline belongs to LLDP; healthy identity and
                # setup retain the helper's normal timing budgets.
                report = await self.collector({'show lldp neighbors detail': reply},
                    per_command_limits={'show lldp neighbors detail': (.1, .02)}).run()
                device, = report['devices']
                self.assertEqual(self.command(device, 'session_paging')['status'], 'success')
                self.assertEqual(self.command(device, 'lldp')['status'], status)
                self.assertEqual(self.command(device, 'inventory')['status'], 'skipped')
                self.assertEqual(self.sessions['192.0.2.1'].executed, COMMANDS[:3])

    async def test_completed_resume_opens_no_session_and_rejects_other_scenario(self):
        collector = self.collector()
        await collector.run()
        output = collector.output
        collector.close()
        def unexpected(_):
            raise AssertionError('Completed snapshot must not reconnect')
        resumed = Collector(self.config, output, unexpected, mode='synthetic-replay-iosxr')
        self.addCleanup(resumed.close)
        self.assertEqual((await resumed.run())['snapshot']['status'], 'complete')
        with self.assertRaises(CollectionError):
            Collector(self.config, output, unexpected, mode='synthetic-replay-iosxe')

    async def test_xr_prompt_lookalike_inside_body_does_not_end_capture(self):
        body = demo_xr.TIMESTAMP + '\nRP/0/RP0/CPU0:OTHER#\n' + demo_xr.INTERFACES.split('\n', 1)[1]
        report = await self.collector({'show interface': body}).run()
        device, = report['devices']
        record = self.command(device, 'interfaces')
        self.assertEqual(record['attempts'][0]['status'], 'success')
        self.assertIn('MgmtEth0/RSP0/CPU0/0', record['attempts'][0]['text'])
        self.assertEqual(record['status'], 'partial_parse')
        self.assertEqual(len(device['facts']['interfaces']['rows']), 3)


class XRCLITests(unittest.TestCase):
    def test_xr_demo_runs_real_pipeline_verifies_and_exports_inspector(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as stream:
            code = main(['demo', '--platform', 'iosxr', '--output', directory])
            self.assertEqual(code, 2)
            counts = json.loads(stream.getvalue())['counts']
            self.assertEqual({k: v for k, v in counts.items() if v}, {'complete': 2, 'unsupported': 1})
            self.assertEqual(main(['verify', '--output', directory]), 0)
            output = Path(directory)
            self.assertEqual(json.loads((output / 'run.json').read_text())['mode'], 'synthetic-replay-iosxr')
            self.assertIn('ATLAS-XR', (output / 'index.html').read_text())


@unittest.skipUnless(importlib.util.find_spec('asyncssh'), 'optional AsyncSSH dependency not installed')
class XRLoopbackSSHTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_xr_profile_over_real_trusted_ssh_to_loopback_emulator(self):
        import asyncssh
        with tempfile.TemporaryDirectory() as directory:
            root, seen, active = Path(directory), [], []
            key = asyncssh.generate_private_key('ssh-ed25519')
            fixtures = demo_xr.fixtures()['192.0.2.1']
            class Server(asyncssh.SSHServer):
                def begin_auth(self, username): return True
                def password_auth_supported(self): return True
                def validate_password(self, username, password):
                    return username == 'collector' and password == 'synthetic-only'
            async def handle(process):
                active.append(process)
                process.stdout.write(b'Synthetic XR loopback emulator\r\n' + demo_xr.PROMPT.encode())
                try:
                    while True:
                        line = await process.stdin.readline()
                        if not line:
                            break
                        command = line.strip().decode()
                        seen.append(command)
                        body = fixtures.get(command, "% Invalid input detected at '^' marker.\n")
                        process.stdout.write(line.rstrip(b'\r\n') + b'\r\n' +
                                             body.replace('\n', '\r\n').encode() + b'\r\n' + demo_xr.PROMPT.encode())
                except (asyncssh.Error, asyncio.CancelledError):
                    pass
                finally:
                    process.close()
            server = await asyncssh.create_server(Server, '127.0.0.1', 0,
                server_host_keys=[key], process_factory=handle, encoding=None, line_editor=False)
            port = server.get_port()
            hosts = root / 'known_hosts'
            hosts.write_bytes(f'[127.0.0.1]:{port} '.encode() + key.export_public_key())
            config = Config(('127.0.0.1',), Scope(('127.0.0.1/32',)), expand_neighbors=False,
                            concurrency=1, lease_seconds=5, command_timeout=2, idle_timeout=1)
            collector = Collector(config, root / 'run', lambda address:
                SSHSession(address, 'collector', hosts, password='synthetic-only', port=port,
                           settle_time=.005, command_timeout=2, idle_timeout=1), mode='loopback-xr-ssh')
            try:
                report = await collector.run()
                self.assertEqual(report['snapshot']['status'], 'complete', report['devices'])
                self.assertEqual(seen, COMMANDS)
                self.assertTrue(collector.evidence.verify()['ok'])
                self.assertNotIn('synthetic-only', json.dumps(report))
            finally:
                collector.close()
                for process in active:
                    process.close()
                server.close()
                await server.wait_closed()
