"""Replay journeys for named-route scheduling, attribution and interruption."""
from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path, PureWindowsPath
import tempfile
import time
import unittest
from unittest.mock import patch

from atlas_collector.build_identity import capture_implementation_identity
from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError, CommandResult, Lease
from atlas_collector.demo import fixtures
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore, atomic_write
from atlas_collector.scope import Scope
from atlas_collector.transport import ReplayReply, ReplaySession
from atlas_collector.vrf_routes import plan_vrf_routes
from atlas_collector.vrfs import parse_vrfs


def vrf_inventory(*names):
    return ''.join(f'VRF {name} (VRF Id = {index}); default RD 64512:{index}\n'
                   for index, name in enumerate(names, 1))


def route(address='192.0.2.21'):
    return f'S 198.51.100.0/24 [1/7] via {address}, GigabitEthernet0/0\n'


def data_for(*names):
    data = fixtures()['192.0.2.1']
    data['show lldp neighbors detail'] = 'Total entries displayed: 0\n'
    data['show cdp neighbors detail'] = 'Total cdp entries displayed : 0\n'
    data['show vrf detail'] = vrf_inventory(*names)
    for index, name in enumerate(names, 21):
        data['show ip route vrf ' + name] = route(f'192.0.2.{index}')
    return data


class ContextCaptureTests(unittest.TestCase):
    def test_windows_paths_accept_same_inventory_attempt_and_reject_another_lease(self):
        # Execute the real evidence assembler with Windows path semantics on
        # every host. Only disk I/O and the already-validated attempt folder
        # are replaced, so this also catches native string separator mistakes.
        store = EvidenceStore.__new__(EvidenceStore)
        store.root = PureWindowsPath('C:/Atlas/output')
        lease = Lease('a' * 32, '192.0.2.1', 'b' * 32, 1, 0, time.time() + 10)
        body = vrf_inventory('BLUE')
        writes = []
        def folder_for(current):
            return store.root / 'artifacts' / current.snapshot_id / 'device' / f'{current.attempt}-{current.token}'
        with patch('atlas_collector.evidence.Path', PureWindowsPath), \
                patch.object(store, 'attempt_dir', side_effect=folder_for), \
                patch('atlas_collector.evidence.atomic_write', side_effect=lambda path, data: writes.append((path, data))):
            source = store.command(lease, 'vrfs', 0,
                CommandResult('show vrf detail', 'success', body.encode(), body))
            specs, _ = plan_vrf_routes(enabled=True, max_vrf_routes=16,
                inventory_status='success', inventory=parse_vrfs(body),
                inventory_attempt=source, inventory_attempt_index=0)
            spec, = specs
            result = CommandResult(spec.context.command, 'success', route().encode(), route())
            capture = store.command(lease, spec.key, 0, result,
                context=spec.context, inventory_source=spec.inventory_source)
            self.assertNotIn('\\', source['raw_path'])
            self.assertNotIn('\\', capture['raw_path'])
            self.assertEqual(capture['inventory_source'], asdict(spec.inventory_source))
            self.assertEqual(json.loads(writes[-1][1]), capture)
            self.assertEqual(writes[-1][0].name, spec.key + '-0.json')
            # Same snapshot/address/attempt; only the lease token differs.
            # This rejection therefore depends on directory identity fencing.
            with self.assertRaisesRegex(CollectionError, 'vrf_inventory_attempt_mismatch'):
                store.command(replace(lease, token='d' * 32), spec.key, 0, result,
                    context=spec.context, inventory_source=spec.inventory_source)

    def test_named_attempt_metadata_is_written_once_after_raw_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = EvidenceStore(Path(temporary))
            lease = Lease('a' * 32, '192.0.2.1', 'b' * 32, 1, 0, time.time() + 10)
            body = vrf_inventory('BLUE')
            source = store.command(lease, 'vrfs', 0,
                CommandResult('show vrf detail', 'success', body.encode(), body))
            specs, _ = plan_vrf_routes(enabled=True, max_vrf_routes=16,
                inventory_status='success', inventory=parse_vrfs(body),
                inventory_attempt=source, inventory_attempt_index=0)
            spec, = specs
            writes = []
            def record_write(path, data):
                writes.append(Path(path).name)
                atomic_write(path, data)
            result = CommandResult(spec.context.command, 'cancelled', b'partial bytes', 'partial bytes')
            with patch('atlas_collector.evidence.atomic_write', side_effect=record_write):
                capture = store.command(lease, spec.key, 0, result,
                    context=spec.context, inventory_source=spec.inventory_source)
            self.assertEqual(len(writes), 2)
            self.assertTrue(writes[0].endswith('.bin'))
            self.assertEqual(writes[1], spec.key + '-0.json')
            path = Path(temporary) / Path(capture['raw_path']).parent / writes[1]
            saved = json.loads(path.read_text())
            self.assertEqual(saved, capture)
            self.assertEqual(saved['context'], asdict(spec.context))
            self.assertEqual(saved['inventory_source'], asdict(spec.inventory_source))
            self.assertEqual(saved['command'], spec.context.command)
            self.assertEqual(saved['sha256'], hashlib.sha256(b'partial bytes').hexdigest())
            self.assertEqual(saved['status'], 'cancelled')

    def test_default_attempt_shape_has_no_new_metadata_when_not_supplied(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = EvidenceStore(Path(temporary))
            lease = Lease('a' * 32, '192.0.2.1', 'b' * 32, 1, 0, time.time() + 10)
            capture = store.command(lease, 'routes', 0, CommandResult('show ip route', 'success', b'x', 'x'))
            self.assertNotIn('context', capture)
            self.assertNotIn('inventory_source', capture)
            self.assertNotIn('requested_command', capture)

    def test_another_device_attempt_cannot_lend_inventory_provenance(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = EvidenceStore(Path(temporary))
            lease = Lease('a' * 32, '192.0.2.1', 'b' * 32, 1, 0, time.time() + 10)
            body = vrf_inventory('BLUE')
            source = store.command(lease, 'vrfs', 0, CommandResult('show vrf detail', 'success', body.encode(), body))
            specs, _ = plan_vrf_routes(enabled=True, max_vrf_routes=16,
                inventory_status='success', inventory=parse_vrfs(body), inventory_attempt=source, inventory_attempt_index=0)
            spec, = specs
            other = replace(lease, token='d' * 32, attempt=2)
            with self.assertRaisesRegex(CollectionError, 'vrf_inventory_attempt_mismatch'):
                store.command(other, spec.key, 0, CommandResult(spec.context.command, 'success', b'x', 'x'),
                    context=spec.context, inventory_source=spec.inventory_source)


class NamedVrfCollectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / 'run'
        self.sessions = []
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)),
            concurrency=1, expand_neighbors=False, collect_vrf_routes=True,
            lease_seconds=5, command_timeout=1, idle_timeout=.5)

    def factory(self, data=None, *, transform=None, observed=None, **limits):
        data = data_for('BLUE', 'GREEN') if data is None else data
        owner = self
        class Session(ReplaySession):
            async def execute(self, command):
                result = await super().execute(command)
                return transform(command, result) if transform else result
        def create(address):
            self.assertEqual(address, '192.0.2.1')
            session = Session(data, prompt='ATLAS-VRF#', settle_time=.005,
                              **{'command_timeout': 1, 'idle_timeout': .5, **limits})
            if observed:
                original_read = session.channel.read
                async def read(size=4096):
                    chunk = await original_read(size)
                    observed(chunk)
                    return chunk
                session.channel.read = read
            owner.sessions.append(session)
            return session
        return create

    def collector(self, data=None, *, config=None, factory=None):
        collector = Collector(config or self.config, self.output, factory or self.factory(data))
        self.addCleanup(collector.close)
        return collector

    def scripted_factory(self, *names, transform=None):
        # These two semantic journeys start at the DeviceSession boundary.
        # Real ReplaySession framing, deadlines and lease expiry remain covered
        # by the other journeys. Accept only complete authored text fixtures.
        data = data_for(*names)
        unsupported = "% Invalid input detected at '^' marker.\n"
        self.assertEqual(data.pop('show mac-address'), unsupported)
        replies = {'show mac-address': CommandResult('show mac-address',
            'unsupported', unsupported.encode(), unsupported, error='command_unsupported')}
        failure_header = (r'(?im)^\s*(?:%\s*)?(?:authorization failed|command authorization failed|'
                          r'permission denied|access denied|not authorized|invalid input|unknown command|'
                          r'unrecognized command|ambiguous command|incomplete command|syntax error)(?:\b|:)')
        for command, text in data.items():
            self.assertIsInstance(text, str, f'Scripted fixture must be complete text: {command}')
            self.assertNotRegex(text, failure_header,
                                f'Scripted success fixture contains a failure reply: {command}')
            replies[command] = CommandResult(command, 'success', text.encode(), text)
        owner = self
        class Session:
            def __init__(self):
                self.executed = []
                self.opened = False
            async def open(self):
                self.opened = True
            async def execute(self, command):
                owner.assertTrue(self.opened, 'Scripted session is not open')
                owner.assertIn(command, replies, f'Unexpected scripted command: {command}')
                self.executed.append(command)
                result = replies[command]
                return transform(command, result) if transform else result
            async def close(self):
                self.opened = False
        def create(address):
            self.assertEqual(address, '192.0.2.1')
            session = Session()
            self.sessions.append(session)
            return session
        return create

    def command(self, device, key):
        records = device.get('commands', [])
        matches = [record for record in records if record['key'] == key]
        self.assertEqual(len(matches), 1,
            f'Expected exactly one command {key!r}; state={device.get("state")!r}, '
            f'outcome={device.get("outcome")!r}, reasons={device.get("reasons")!r}, '
            f'commands={[(record.get("key"), record.get("status")) for record in records]!r}')
        return matches[0]

    def named_commands(self):
        return [command for session in self.sessions for command in session.executed
                if command.startswith('show ip route vrf ')]

    async def test_enabled_collection_keeps_prefixes_namespaces_and_attempt_sources_separate(self):
        collector = self.collector(data_for('BLUE', 'default'))
        report = await collector.run()
        device, = report['devices']
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(self.named_commands(), ['show ip route vrf BLUE', 'show ip route vrf default'])
        default = device['facts']['routes']
        self.assertEqual(default['context'], {'address_family': 'ipv4', 'routing_table': 'default',
                                              'vrf': None, 'command': 'show ip route'})
        self.assertTrue(all('inventory_source' not in row and 'command' not in row for row in default['rows']))
        source_attempt = self.command(device, 'vrfs')['attempts'][0]
        for index, name in enumerate(('BLUE', 'default'), 1):
            key = f'routes_vrf_{index:04d}'
            record = self.command(device, key)
            fact = device['facts'][key]
            row, = fact['rows']
            self.assertEqual((row['prefix'], row['routing_table'], row['vrf']), ('198.51.100.0/24', 'vrf', name))
            self.assertEqual(row['command'], 'show ip route vrf ' + name)
            self.assertEqual(record['context'], fact['context'])
            self.assertEqual(record['inventory_source'], row['inventory_source'])
            self.assertEqual(record['inventory_source'], fact['inventory_source'])
            self.assertEqual(record['inventory_source']['raw_path'], source_attempt['raw_path'])
            self.assertEqual(record['inventory_source']['row_index'], index - 1)
            attempt = record['attempts'][0]
            path = self.output / Path(attempt['raw_path']).parent / f'{key}-0.json'
            self.assertEqual(json.loads(path.read_text())['context'], record['context'])
            self.assertEqual(json.loads(path.read_text())['inventory_source'], record['inventory_source'])
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_disabled_default_never_sends_named_commands(self):
        report = await self.collector(config=replace(self.config, collect_vrf_routes=False)).run()
        device, = report['devices']
        self.assertEqual(self.named_commands(), [])
        self.assertEqual(device['facts']['vrf_route_plan']['status'], 'disabled')
        self.assertEqual(self.command(device, 'vrf_route_plan')['attempts'], [])
        self.assertFalse(any(key.startswith('routes_vrf_') for key in device['facts']))
        self.assertEqual(report['snapshot']['status'], 'complete')

    async def test_case_collisions_unsafe_names_and_budget_are_visible(self):
        data = data_for('BLUE', 'blue', 'x;$(inert)', 'ALL', 'ORANGE', 'GREEN')
        report = await self.collector(data, config=replace(self.config, max_vrf_routes=1)).run()
        device, = report['devices']
        plan = device['facts']['vrf_route_plan']
        self.assertEqual(self.named_commands(), ['show ip route vrf ORANGE'])
        self.assertEqual([candidate['reason'] for candidate in plan['candidate_outcomes']],
            ['ambiguous_vrf_name', 'ambiguous_vrf_name', 'unsafe_vrf_name', 'unsafe_vrf_name',
             'accepted_inventory_observation', 'vrf_route_budget_exceeded'])
        self.assertEqual((plan['planned_count'], plan['omitted_count']), (1, 5))
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_partial_inventory_withholds_all_expansion_without_hiding_default_routes(self):
        data = data_for('BLUE'); data['show vrf detail'] += 'Unrecognized inventory extension\n'
        report = await self.collector(data).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'vrfs')['status'], 'partial_parse')
        self.assertEqual(device['facts']['vrf_route_plan']['reason'], 'inventory_partial_parse')
        self.assertEqual(self.named_commands(), [])
        self.assertTrue(device['facts']['routes']['rows'])

    async def test_inventory_denial_blocks_expansion_and_never_falls_back(self):
        data = data_for('BLUE'); data['show vrf detail'] = '% Authorization failed.\n'
        report = await self.collector(data).run()
        device, = report['devices']
        self.assertEqual(device['facts']['vrf_route_plan']['reason'], 'inventory_denied')
        self.assertEqual(self.named_commands(), [])
        self.assertNotIn('show ip vrf detail', self.sessions[0].executed)

    async def test_inventory_fallback_uses_second_attempt_hash_and_source_span(self):
        data = data_for('BLUE')
        data['show ip vrf detail'] = data['show vrf detail']
        data['show vrf detail'] = "% Invalid input detected at '^' marker.\n"
        report = await self.collector(data).run()
        device, = report['devices']
        inventory = self.command(device, 'vrfs')
        source = self.command(device, 'routes_vrf_0001')['inventory_source']
        self.assertEqual(len(inventory['attempts']), 2)
        self.assertEqual(source['attempt_index'], 1)
        self.assertEqual(source['command'], 'show ip vrf detail')
        self.assertEqual(source['sha256'], inventory['attempts'][1]['sha256'])
        self.assertNotEqual(source['sha256'], inventory['attempts'][0]['sha256'])
        self.assertEqual((source['start_line'], source['end_line']), (1, 1))

    async def test_blank_inventory_never_becomes_complete_empty_collection(self):
        data = data_for('BLUE'); data['show vrf detail'] = ''
        report = await self.collector(data).run()
        device, = report['devices']
        self.assertEqual(device['facts']['vrf_route_plan']['status'], 'blocked')
        self.assertEqual(device['facts']['vrf_route_plan']['reason'], 'inventory_parse_unknown')
        self.assertEqual(self.named_commands(), [])
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_named_denial_has_no_fallback_but_later_context_can_collect(self):
        data = data_for('BLUE', 'GREEN'); data['show ip route vrf BLUE'] = '% Authorization failed.\n'
        report = await self.collector(data).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'routes_vrf_0001')['status'], 'denied')
        self.assertNotIn('routes_vrf_0001', device['facts'])
        self.assertEqual(self.command(device, 'routes_vrf_0002')['status'], 'success')
        self.assertEqual(self.named_commands(), ['show ip route vrf BLUE', 'show ip route vrf GREEN'])

    async def test_blank_named_response_is_unknown_and_cannot_claim_empty_table(self):
        data = data_for('BLUE', 'GREEN'); data['show ip route vrf BLUE'] = ''
        report = await self.collector(data).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'routes_vrf_0001')['status'], 'parse_unknown')
        self.assertNotIn('routes_vrf_0001', device['facts'])
        self.assertIn('routes_vrf_0002', device['facts'])
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_named_timeout_captures_context_and_skips_later_generated_commands(self):
        data = data_for('BLUE', 'GREEN')
        data['show ip route vrf BLUE'] = ReplayReply((b'partial-named-route',), append_prompt=False)
        collector = self.collector(factory=self.factory(data, command_timeout=.1, idle_timeout=.05))
        report = await collector.run()
        device, = report['devices']
        record = self.command(device, 'routes_vrf_0001')
        later = self.command(device, 'routes_vrf_0002')
        self.assertEqual(record['status'], 'timeout')
        self.assertEqual((later['status'], later['reason']), ('skipped', 'session_invalid'))
        self.assertEqual(later['context']['vrf'], 'GREEN')
        self.assertEqual(later['inventory_source']['row_index'], 1)
        capture = record['attempts'][0]
        self.assertIn(b'partial-named-route', (self.output / capture['raw_path']).read_bytes())
        self.assertEqual(capture['context'], record['context'])
        self.assertEqual(self.named_commands(), ['show ip route vrf BLUE'])
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_cancelled_named_attempt_retains_context_without_accepted_device(self):
        data = data_for('BLUE', 'GREEN')
        data['show ip route vrf BLUE'] = ReplayReply((b'cancel-named-evidence',), append_prompt=False)
        received = asyncio.Event()
        def observed(chunk):
            if b'cancel-named-evidence' in chunk:
                received.set()
        collector = self.collector(factory=self.factory(data, observed=observed, command_timeout=5, idle_timeout=4))
        running = asyncio.create_task(collector.run())
        try:
            # This bounds readiness of the entire replay journey. It is not
            # a cancellation-latency assertion; Windows file I/O can consume
            # more than two seconds before the named command is reached.
            await asyncio.wait_for(received.wait(), 15)
            await collector.cancel()
            report = await asyncio.wait_for(asyncio.shield(running), 15)
        finally:
            # A failed readiness assertion must not leave workers using the
            # evidence store after the fixture closes its database.
            if not running.done():
                await collector.cancel()
            await asyncio.wait_for(asyncio.gather(running, return_exceptions=True), 15)
        device, = report['devices']
        self.assertEqual(device['state'], 'cancelled')
        self.assertIsNone(device.get('artifact'))
        captures = list((self.output / 'artifacts').rglob('routes_vrf_0001-0.json'))
        self.assertEqual(len(captures), 1)
        capture = json.loads(captures[0].read_text())
        self.assertEqual(capture['status'], 'cancelled')
        self.assertEqual(capture['context']['vrf'], 'BLUE')
        self.assertEqual(capture['inventory_source']['row_index'], 0)
        self.assertIn(b'cancel-named-evidence', (self.output / capture['raw_path']).read_bytes())
        self.assertNotIn('show ip route vrf GREEN', self.named_commands())

    async def test_stale_completion_cannot_accept_named_facts_but_retains_attempt(self):
        clock = [100.0]
        def expire(command, result):
            if command == 'show ip route vrf BLUE':
                clock[0] += 100
            return result
        collector = self.collector(config=replace(self.config, max_attempts=1),
                                   factory=self.factory(data_for('BLUE'), transform=expire))
        collector.state.clock = lambda: clock[0]
        report = await collector.run()
        device, = report['devices']
        self.assertEqual(device['state'], 'failed')
        self.assertIsNone(device.get('artifact'))
        self.assertTrue(any(event['kind'] == 'stale_result_rejected' for event in report['events']))
        path, = (self.output / 'artifacts').rglob('routes_vrf_0001-0.json')
        capture = json.loads(path.read_text())
        self.assertEqual(capture['context']['vrf'], 'BLUE')
        self.assertEqual(capture['inventory_source']['device_attempt'], 1)

    async def test_whole_device_deadline_applies_to_generated_route_commands(self):
        data = data_for('BLUE', 'GREEN')
        data['show ip route vrf BLUE'] = ReplayReply((b'deadline-named-evidence',), append_prompt=False)
        collector = self.collector(config=replace(self.config, device_timeout=2),
            factory=self.factory(data, command_timeout=20, idle_timeout=10))
        report = await collector.run()
        device, = report['devices']
        self.assertEqual(device['outcome'], 'partial')
        self.assertIn('device_deadline', device['reasons'])
        self.assertEqual(self.named_commands(), ['show ip route vrf BLUE'])
        record = self.command(device, 'routes_vrf_0001')
        self.assertEqual(record['status'], 'cancelled')
        self.assertEqual(record['context']['vrf'], 'BLUE')
        capture = record['attempts'][0]
        self.assertIn(b'deadline-named-evidence', (self.output / capture['raw_path']).read_bytes())
        self.assertEqual(capture['inventory_source']['command_key'], 'vrfs')

    async def test_named_actual_command_mismatch_keeps_bytes_and_rejects_attribution(self):
        def mismatch(command, result):
            return replace(result, command='show ip route') if command == 'show ip route vrf BLUE' else result
        report = await self.collector(factory=self.factory(transform=mismatch)).run()
        device, = report['devices']
        record = self.command(device, 'routes_vrf_0001')
        self.assertEqual(record['status'], 'command_context_mismatch')
        self.assertEqual(record['attempts'][0]['command'], 'show ip route')
        self.assertEqual(record['attempts'][0]['requested_command'], 'show ip route vrf BLUE')
        self.assertEqual(record['attempts'][0]['context']['vrf'], 'BLUE')
        self.assertNotIn('routes_vrf_0001', device['facts'])
        self.assertIn('routes', device['facts'])
        self.assertEqual(self.command(device, 'routes_vrf_0002')['status'], 'skipped')

    async def test_default_actual_named_command_cannot_be_parsed_as_default(self):
        def mismatch(command, result):
            return replace(result, command='show ip route vrf BLUE') if command == 'show ip route' else result
        report = await self.collector(factory=self.factory(transform=mismatch)).run()
        device, = report['devices']
        record = self.command(device, 'routes')
        self.assertEqual(record['status'], 'command_context_mismatch')
        self.assertEqual(record['attempts'][0]['requested_command'], 'show ip route')
        self.assertEqual(record['attempts'][0]['command'], 'show ip route vrf BLUE')
        self.assertNotIn('routes', device['facts'])
        self.assertEqual(self.named_commands(), [])

    async def test_inventory_actual_command_mismatch_cannot_authorize_expansion(self):
        def mismatch(command, result):
            return replace(result, command='show ip vrf detail') if command == 'show vrf detail' else result
        report = await self.collector(factory=self.factory(transform=mismatch)).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'vrfs')['status'], 'command_context_mismatch')
        self.assertEqual(device['facts']['vrf_route_plan']['reason'], 'inventory_command_context_mismatch')
        self.assertEqual(self.named_commands(), [])
        self.assertNotIn('vrfs', device['facts'])

    async def test_identity_actual_command_mismatch_prevents_preparation_and_collection(self):
        def mismatch(command, result):
            return replace(result, command='show inventory') if command == 'show version' else result
        report = await self.collector(factory=self.factory(transform=mismatch)).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'identity')['status'], 'command_context_mismatch')
        self.assertEqual(self.sessions[0].executed, ['show version'])
        self.assertEqual(device['facts']['vrf_route_plan']['status'], 'blocked')
        self.assertIsNone(device['fingerprint']['os'])

    async def test_preparation_actual_command_mismatch_invalidates_session(self):
        def mismatch(command, result):
            return replace(result, command='show version') if command == 'terminal length 0' else result
        collector = self.collector(factory=self.scripted_factory('BLUE', 'GREEN', transform=mismatch))
        now = collector.state.clock()
        collector.state.clock = lambda: now
        report = await collector.run()
        device, = report['devices']
        task, = collector.state.tasks(report['snapshot']['id'])
        self.assertEqual(task['state'], 'partial', task)
        self.assertTrue(task['artifact'], task)
        self.assertEqual(self.command(device, 'identity')['status'], 'success')
        self.assertEqual(self.command(device, 'session_paging')['status'], 'command_context_mismatch')
        self.assertFalse(self.command(device, 'session_paging')['applied'])
        self.assertEqual(self.sessions[0].executed, ['show version', 'terminal length 0'])
        self.assertEqual(device['facts']['vrf_route_plan']['status'], 'blocked')

    async def test_any_observation_actual_command_mismatch_rejects_fact_and_stops_session(self):
        def mismatch(command, result):
            return replace(result, command='show ip route') if command == 'show ip arp' else result
        report = await self.collector(factory=self.factory(transform=mismatch)).run()
        device, = report['devices']
        self.assertEqual(self.command(device, 'arp')['status'], 'command_context_mismatch')
        self.assertNotIn('arp', device['facts'])
        self.assertEqual(self.sessions[0].executed, ['show version', 'terminal length 0', 'show ip arp'])

    async def test_vrf_ip_like_name_and_route_next_hops_never_expand_discovery(self):
        collector = self.collector(config=replace(self.config, expand_neighbors=True),
                                   factory=self.scripted_factory('192.0.2.25'))
        now = collector.state.clock()
        collector.state.clock = lambda: now
        report = await collector.run()
        device, = report['devices']
        task, = collector.state.tasks(report['snapshot']['id'])
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(task['state'], 'complete', task)
        self.assertTrue(task['artifact'], task)
        self.assertEqual(self.command(device, 'routes_vrf_0001')['status'], 'success')
        self.assertIn('neighbors', device, f'Accepted completed device is missing neighbors: {device}')
        self.assertEqual(device['neighbors'], [])
        self.assertEqual(len(self.sessions), 1)
        self.assertEqual(self.named_commands(), ['show ip route vrf 192.0.2.25'])

    async def test_completed_named_snapshot_resumes_without_new_commands(self):
        collector = self.collector()
        before = await collector.run()
        named_path, = (self.output / 'artifacts').rglob('routes_vrf_0001-0.json')
        original = named_path.read_bytes()
        def forbidden(address):
            self.fail('Completed named collection opened a second session')
        resumed = self.collector(factory=forbidden)
        after = await resumed.run()
        self.assertEqual(after['snapshot']['id'], before['snapshot']['id'])
        self.assertEqual(after['snapshot']['counts'], before['snapshot']['counts'])
        self.assertEqual(named_path.read_bytes(), original)

    async def test_implementation_change_after_named_capture_stops_before_acceptance(self):
        source = self.root / 'identity-source'; source.mkdir()
        (source / '__init__.py').write_text('VERSION = "authored-test"\n')
        source_file = source / 'parser.py'; source_file.write_text('CONTRACT = 1\n')
        def change(command, result):
            if command == 'show ip route vrf BLUE':
                source_file.write_text('CONTRACT = 2\n')
            return result
        with patch('atlas_collector.engine.capture_implementation_identity',
                   side_effect=lambda: capture_implementation_identity(source)):
            collector = self.collector(factory=self.factory(transform=change))
            with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                await collector.run()
        path, = (self.output / 'artifacts').rglob('routes_vrf_0001-0.json')
        capture = json.loads(path.read_text())
        self.assertEqual(capture['context']['vrf'], 'BLUE')
        self.assertEqual(capture['inventory_source']['command_key'], 'vrfs')
        self.assertFalse(list((self.output / 'artifacts').rglob('device-*.json')))
        self.assertFalse((self.output / 'report.json').exists())
        self.assertNotIn('show ip route vrf GREEN', self.named_commands())


if __name__ == '__main__':
    unittest.main()
