"""Independent behavioral tests for collection boundaries.

All transcripts and addresses are synthetic. These tests execute only the new
implementation; no recovered vendor code or real network is used.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError, CommandResult, CommandSpec, Fingerprint, Lease
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore, atomic_write, digest, safe_path
from atlas_collector.parsers import parse_arp, parse_mac, parse_lldp, neighbors_from_lldp
from atlas_collector.demo import INTERFACES, IP_INTERFACES, INVENTORY, SWITCHPORT, VLANS, VRFS, ROUTES
from atlas_collector.profiles import fingerprint, order_plan, resolve_plan
from atlas_collector.scope import Scope, canonical_address
from atlas_collector.state import StateStore

# Artificial specimens, not device captures.
VERSION = 'Cisco IOS XE Software, Version 17.12.4\nCisco C9200L processor with memory\n'
ARP = 'Protocol  Address  Age (min)  Hardware Addr  Type  Interface\nInternet  192.0.2.80  2  0011.2233.4455  ARPA  Gi1/0/1\n'
MAC = 'Mac Address Table\nVlan Mac Address Type Ports\n10 0011.2233.4455 DYNAMIC Gi1/0/1\n'
LLDP_EMPTY = 'Total entries displayed: 0\n'
SID, TOKEN = '1' * 32, '2' * 32


def result(command, text='', status='success'):
    return CommandResult(command, status, text.encode(), text)


class ScopeConfigTests(unittest.TestCase):
    def test_exclusion_wins_and_mapped_ip_cannot_bypass_it(self):
        scope = Scope(('192.0.2.0/24', '2001:db8::/32'), ('192.0.2.9/32',))
        self.assertEqual(scope.decision('::ffff:192.0.2.9'), 'excluded')
        self.assertEqual(scope.decision('2001:db8::1'), 'allowed')
        self.assertEqual(scope.decision('203.0.113.1'), 'outside_scope')

    def test_canonicalization_and_non_ip_rejection(self):
        self.assertEqual(canonical_address('2001:0db8:0:0:0:0:0:1'), '2001:db8::1')
        for value in ('example.invalid', 'fe80::1%eth0', '192.0.2.1;id', None):
            with self.subTest(value=value), self.assertRaises(CollectionError):
                canonical_address(value)

    def test_no_implicit_scope_and_depth_bounds(self):
        with self.assertRaises(CollectionError):
            Scope(())
        scope = Scope(('0.0.0.0/0', '::/0'), max_depth=2)
        for address in ('0.0.0.0', '224.0.0.1', 'fe80::1'):
            self.assertEqual(scope.decision(address), 'unusable_address')
        self.assertEqual(scope.decision('192.0.2.1', 3), 'depth_limit')

    def test_numeric_bounds_reject_bool_nan_and_infinity(self):
        base = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)))
        for values in ({'concurrency': True}, {'max_attempts': 6}, {'lease_seconds': float('nan')},
                       {'command_timeout': float('inf')}, {'max_bytes': -1}, {'expand_neighbors': 1}):
            with self.subTest(values=values), self.assertRaises(CollectionError):
                replace(base, **values)

    def test_malformed_json_shapes_return_operational_error(self):
        cases = [
            {'seeds': None, 'scope': {'include': ['192.0.2.0/24']}},
            {'seeds': ['192.0.2.1'], 'scope': {}},
            {'seeds': ['192.0.2.1'], 'scope': {'include': ['192.0.2.0/24']}, 'client_keys': 17},
            {'seeds': ['192.0.2.1'], 'scope': {'include': ['192.0.2.0/24']}, 'known_hosts': 17},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            for obj in cases:
                path.write_text(json.dumps(obj))
                with self.subTest(obj=obj), self.assertRaises(CollectionError):
                    Config.load(path)

    def test_unknown_fields_and_out_of_scope_seed_fail_before_work(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            path.write_text(json.dumps({'seeds': ['192.0.2.1'], 'scope': {'include': ['192.0.2.0/24']}, 'password': 'never-persist-me'}))
            with self.assertRaisesRegex(CollectionError, 'unknown_config_fields'):
                Config.load(path)
        with self.assertRaisesRegex(CollectionError, 'seed_outside_scope'):
            Config(('203.0.113.1',), Scope(('192.0.2.0/24',)))


class StateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'state.sqlite3'
        self.clock = [100.0]
        self.state = StateStore(self.path, clock=lambda: self.clock[0])
        self.addCleanup(self.state.close)
        self.sid = self.state.create_snapshot('config-a', 'replay')
        self.scope = Scope(('192.0.2.0/24',), max_devices=100, max_depth=3)

    def claim(self, **kwargs):
        return self.state.claim(self.sid, lease_seconds=10, max_attempts=kwargs.get('max_attempts', 2))

    @staticmethod
    def neighbor(address):
        return {'address': address, 'protocol': 'lldp', 'command_key': 'lldp'}

    def test_atomic_claims_across_independent_connections(self):
        for n in range(1, 61):
            self.state.enqueue(self.sid, f'192.0.2.{n}', self.scope)
        def worker(_):
            store = StateStore(self.path, clock=lambda: self.clock[0])
            try:
                addresses = []
                while lease := store.claim(self.sid, lease_seconds=60, max_attempts=2):
                    addresses.append(lease.address)
                return addresses
            finally:
                store.close()
        with ThreadPoolExecutor(max_workers=6) as executor:
            addresses = [address for batch in executor.map(worker, range(6)) for address in batch]
        self.assertEqual(len(addresses), 60)
        self.assertEqual(len(set(addresses)), 60)

    def test_expired_and_replaced_lease_cannot_publish(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope)
        old = self.claim()
        self.clock[0] = 110.0
        self.assertFalse(self.state.finish(old, 'complete', 'late', [], self.scope))
        fresh = self.claim()
        self.assertEqual(fresh.attempt, 2)
        self.assertFalse(self.state.finish(old, 'complete', 'stale', [], self.scope))
        self.assertTrue(self.state.finish(fresh, 'complete', 'accepted', [], self.scope))
        self.assertEqual(self.state.tasks(self.sid)[0]['artifact'], 'accepted')

    def test_attempt_limit_and_backoff(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope)
        first = self.claim()
        self.state.fail(first, 'temporary', retryable=True, max_attempts=2, backoff_seconds=2)
        self.assertIsNone(self.claim())
        self.clock[0] = 102.0
        second = self.claim()
        self.assertEqual(second.attempt, 2)
        self.state.fail(second, 'temporary', retryable=True, max_attempts=2)
        self.clock[0] = 200.0
        self.assertIsNone(self.claim())
        self.assertEqual(self.state.finalize(self.sid), 'partial')

    def test_heartbeat_expiry_and_cancel_fence(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope)
        lease = self.claim()
        self.clock[0] = 105.0
        self.assertTrue(self.state.heartbeat(lease, 10))
        self.clock[0] = 111.0
        self.assertIsNone(self.claim())
        self.state.cancel(self.sid)
        self.assertFalse(self.state.heartbeat(lease, 10))
        self.assertFalse(self.state.finish(lease, 'complete', 'late', [], self.scope))
        self.assertEqual(self.state.finalize(self.sid), 'cancelled')

    def test_device_budget_deduplication_and_scope(self):
        scope = Scope(('192.0.2.0/24',), ('192.0.2.9/32',), max_devices=2)
        self.assertEqual(self.state.enqueue(self.sid, '192.0.2.1', scope), 'enqueued')
        self.assertEqual(self.state.enqueue(self.sid, '::ffff:192.0.2.1', scope), 'duplicate')
        lease = self.claim()
        self.state.finish(lease, 'complete', 'accepted', [self.neighbor(v) for v in
                          ('192.0.2.2', '192.0.2.3', '192.0.2.9', '203.0.113.1')], scope)
        self.assertEqual(len(self.state.tasks(self.sid)), 2)
        reasons = {event['detail'].get('reason') for event in self.state.events(self.sid)}
        self.assertTrue({'device_limit', 'excluded', 'outside_scope'} <= reasons)
        self.assertEqual(self.state.finalize(self.sid), 'running')

    def test_shorter_path_updates_queued_depth(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=3)
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=1)
        self.assertEqual(self.claim().depth, 1)

    def test_shorter_path_while_leased_uses_authoritative_depth(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=3)
        lease = self.claim()
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=1)
        self.state.finish(lease, 'complete', 'accepted', [self.neighbor('192.0.2.2')], self.scope)
        child = next(row for row in self.state.tasks(self.sid) if row['address'] == '192.0.2.2')
        self.assertEqual(child['depth'], 2)

    def test_shorter_path_reexpands_completed_observations(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=3)
        lease = self.claim()
        self.state.finish(lease, 'complete', 'accepted', [self.neighbor('192.0.2.2')], self.scope)
        self.assertEqual(len(self.state.tasks(self.sid)), 1)
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=1)
        child = next(row for row in self.state.tasks(self.sid) if row['address'] == '192.0.2.2')
        self.assertEqual(child['depth'], 2)
        self.assertEqual(self.state.tasks(self.sid)[0]['attempt'], 1)

    def test_depth_improvement_cycle_terminates(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=2)
        a = self.claim()
        self.state.finish(a, 'complete', 'a', [self.neighbor('192.0.2.2')], self.scope)
        b = self.claim()
        self.state.finish(b, 'complete', 'b', [self.neighbor('192.0.2.1')], self.scope)
        self.state.enqueue(self.sid, '192.0.2.1', self.scope, depth=0)
        depths = {row['address']: row['depth'] for row in self.state.tasks(self.sid)}
        self.assertEqual(depths, {'192.0.2.1': 0, '192.0.2.2': 1})

    def test_failed_neighbor_transaction_does_not_publish_device(self):
        self.state.enqueue(self.sid, '192.0.2.1', self.scope)
        lease = self.claim()
        with self.assertRaises(KeyError):
            self.state.finish(lease, 'complete', 'artifact', [{'address': '192.0.2.2'}], self.scope)
        task = self.state.tasks(self.sid)[0]
        self.assertEqual(task['state'], 'leased')
        self.assertIsNone(task['artifact'])

    def test_empty_snapshot_and_unsupported_are_not_complete(self):
        self.assertEqual(self.state.finalize(self.sid), 'partial')
        sid = self.state.create_snapshot('other', 'replay')
        self.state.enqueue(sid, '192.0.2.1', self.scope)
        lease = self.state.claim(sid, lease_seconds=10, max_attempts=1)
        self.state.finish(lease, 'unsupported', 'record', [], self.scope)
        self.assertEqual(self.state.finalize(sid), 'partial')

    def test_resume_requires_exact_configuration_and_mode(self):
        reopened = StateStore(self.path)
        try:
            self.assertEqual(reopened.create_snapshot('config-a', 'replay', self.sid), self.sid)
            for digest_value, mode in [('config-b', 'replay'), ('config-a', 'ssh')]:
                with self.assertRaisesRegex(CollectionError, 'resume_config_mismatch'):
                    reopened.create_snapshot(digest_value, mode, self.sid)
        finally:
            reopened.close()


class ProfileParserTests(unittest.TestCase):
    def test_identity_and_iosd_overlap(self):
        self.assertEqual(fingerprint(VERSION).os, 'iosxe')
        self.assertEqual(fingerprint(VERSION + 'Cisco IOS Software, Version 15.2\n').os, 'iosxe')
        self.assertEqual(fingerprint('NXOS: version 9.3(8)').confidence, 'unknown')
        self.assertEqual(fingerprint('Welcome to a Linux server').confidence, 'unknown')

    def test_conflicting_family_markers_are_ambiguous(self):
        ident = fingerprint(VERSION + 'Cisco IOS XR Software, Version 7.8.1\n')
        self.assertEqual(ident.confidence, 'ambiguous')
        with self.assertRaises(CollectionError):
            resolve_plan(ident)

    def test_malformed_version_does_not_qualify(self):
        for value in ('17.not-a-version', '17.', '17.12junk'):
            with self.subTest(value=value), self.assertRaises(CollectionError):
                resolve_plan(Fingerprint('cisco', 'iosxe', value))

    def test_unqualified_families_and_releases_fail_closed(self):
        for ident in (Fingerprint('cisco', 'iosxr', '6.8.1'), Fingerprint('cisco', 'iosxe', '18.1.1'), Fingerprint()):
            with self.subTest(ident=ident), self.assertRaises(CollectionError):
                resolve_plan(ident)

    def test_dag_order_deduplicated_dependencies_and_cycle_rejection(self):
        a = CommandSpec('a', ('show a',), ('identity',))
        b = CommandSpec('b', ('show b',), ('a',))
        c = CommandSpec('c', ('show c',), ('a',))
        self.assertEqual([spec.key for spec in order_plan((c, b, a))], ['a', 'c', 'b'])
        for specs, reason in [((a, a), 'duplicate_command_key'),
                              ((replace(a, requires=('missing',)),), 'missing_dependency'),
                              ((replace(a, requires=('b',)), b), 'dependency_cycle')]:
            with self.subTest(reason=reason), self.assertRaisesRegex(CollectionError, reason):
                order_plan(specs)

    def test_unsafe_command_text_rejected_before_execution(self):
        for command in ('configure terminal', 'show version\nreload', 'show x;reload', 'show x | include y'):
            with self.subTest(command=command), self.assertRaises(CollectionError):
                order_plan((CommandSpec('a', (command,)),))

    def test_unknown_and_empty_tables_are_different(self):
        self.assertFalse(parse_arp('unrecognized diagnostic text')['recognized'])
        self.assertFalse(parse_mac('unrecognized diagnostic text')['recognized'])
        self.assertTrue(parse_arp(ARP.splitlines()[0])['recognized'])
        self.assertEqual(parse_lldp(LLDP_EMPTY)['rows'], [])
        self.assertTrue(parse_lldp(LLDP_EMPTY)['recognized'])

    def test_decorative_separator_is_not_empty_mac_table(self):
        self.assertFalse(parse_mac('-------------------\n')['recognized'])

    def test_declared_lldp_rows_cannot_disappear_as_successful_empty(self):
        parsed = parse_lldp('Total entries displayed: 7\n')
        self.assertTrue(not parsed['recognized'] or parsed['unparsed_count'] > 0)

    def test_declared_mac_rows_cannot_disappear_as_successful_empty(self):
        parsed = parse_mac('Total Mac Addresses for this criterion: 7\n')
        self.assertTrue(not parsed['recognized'] or parsed['unparsed_count'] > 0)

    def test_management_fragment_is_not_complete_empty_lldp(self):
        parsed = parse_lldp('Management Addresses:\n IP: 192.0.2.2\n')
        self.assertTrue(not parsed['recognized'] or parsed['unparsed_count'] > 0)

    def test_partial_rows_and_canonical_values_are_preserved(self):
        parsed = parse_arp(ARP + 'Internet 999.999.1.1 1 0011.2233.4455 ARPA Gi1/0/2\n')
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['unparsed_count'], 1)
        self.assertEqual(parsed['rows'][0]['mac'], '00:11:22:33:44:55')
        self.assertEqual(parsed['rows'][0]['interface'], 'GigabitEthernet1/0/1')

    def test_lldp_expansion_uses_management_fields_only_and_deduplicates(self):
        text = ('Local Intf: Gi1/0/1\nPort id: Gi1/0/2\nSystem Description: incidental 203.0.113.1\n'
                'Management Addresses:\nIP: 192.0.2.2\nIPv6: ::ffff:192.0.2.2\n')
        neighbors = neighbors_from_lldp(parse_lldp(text))
        self.assertEqual([n.address for n in neighbors], ['192.0.2.2'])


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = EvidenceStore(self.root)
        self.lease = Lease(SID, '192.0.2.1', TOKEN, 1, 0, 100.0)

    def test_exact_bytes_and_hash_survive_and_tamper_is_detected(self):
        raw = b'\x00\xff\r\nsynthetic\x1b[0m\xe2\x82\xac'
        rec = self.store.command(self.lease, 'identity', 0, CommandResult('show version', 'success', raw, 'derived'))
        self.assertEqual((self.root / rec['raw_path']).read_bytes(), raw)
        self.assertEqual(rec['sha256'], digest(raw))
        self.store.seal({'snapshot': {'id': SID, 'status': 'partial'}, 'mode': 'replay'})
        self.assertTrue(self.store.verify()['ok'])
        (self.root / rec['raw_path']).write_bytes(b'changed')
        self.assertFalse(self.store.verify()['ok'])

    def test_immutable_attempt_files_and_extra_artifact_detection(self):
        rec = self.store.command(self.lease, 'identity', 0, result('show version', VERSION))
        with self.assertRaises(CollectionError):
            self.store.command(self.lease, 'identity', 0, result('show version', VERSION))
        self.store.seal({'snapshot': {'id': SID, 'status': 'partial'}, 'mode': 'replay'})
        (self.root / 'artifacts' / 'extra.bin').write_bytes(b'extra')
        self.assertFalse(self.store.verify()['ok'])
        self.assertEqual((self.root / rec['raw_path']).read_text(), VERSION)

    def test_unsafe_paths_and_symlinks_are_refused(self):
        for relative in ('../escape', '/absolute'):
            with self.subTest(relative=relative), self.assertRaises(CollectionError):
                safe_path(self.root, relative)
        other = self.root / 'outside'; other.mkdir()
        try:
            (self.root / 'link').symlink_to(other, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('host cannot create symlinks')
        with self.assertRaises(CollectionError):
            safe_path(self.root, 'link/file')

    def test_device_identity_and_content_hash_are_checked(self):
        rec = self.store.command(self.lease, 'identity', 0, result('show version', VERSION))
        rel = self.store.device(self.lease, {'outcome': 'complete', 'commands': [{'attempts': [rec]}]})
        with self.assertRaisesRegex(CollectionError, 'artifact_identity_mismatch'):
            self.store.read_device(rel, snapshot_id=SID, address='192.0.2.2')
        path = self.root / rel; path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaisesRegex(CollectionError, 'device_hash_mismatch'):
            self.store.read_device(rel, snapshot_id=SID, address='192.0.2.1')

    def test_no_overwrite_race_in_non_link_atomic_fallback(self):
        if os.name != 'posix':
            self.skipTest('models POSIX rename replacement semantics')
        destination = self.root / 'immutable.bin'
        rename = os.rename
        def race(source, target):
            Path(target).write_bytes(b'incumbent')
            return rename(source, target)
        with patch('atlas_collector.evidence.os.link', side_effect=OSError('links unavailable')):
            with patch('atlas_collector.evidence.os.rename', side_effect=race):
                with self.assertRaises((CollectionError, OSError)):
                    atomic_write(destination, b'new')
        if destination.exists():
            self.assertEqual(destination.read_bytes(), b'incumbent')


class FakeSession:
    def __init__(self, *, overrides=None, opened=None, closed=None):
        self.commands = []
        self.overrides = overrides or {}
        self.opened_hook, self.closed_hook = opened, closed
        self.closed = False

    async def open(self):
        if self.opened_hook:
            self.opened_hook()

    async def execute(self, command):
        self.commands.append(command)
        await asyncio.sleep(0)
        if command in self.overrides:
            item = self.overrides[command]
            if isinstance(item, BaseException):
                raise item
            return item
        values = {'show version': VERSION, 'terminal length 0': '', 'show ip arp': ARP,
                  'show mac address-table': MAC, 'show lldp neighbors detail': LLDP_EMPTY,
                  'show interfaces': INTERFACES,
                  'show ip interface': IP_INTERFACES,
                  'show cdp neighbors detail': 'Total cdp entries displayed : 0\n',
                  'show inventory': INVENTORY,
                  'show interface switchport': SWITCHPORT, 'show vlan brief': VLANS,
                  'show vrf detail': VRFS, 'show ip route': ROUTES}
        return result(command, values.get(command, ''), 'success' if command in values else 'unsupported')

    async def close(self):
        self.closed = True
        if self.closed_hook:
            self.closed_hook()


class EngineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / 'run'
        # These tests exercise orchestration, not wall-clock lease expiry. Use
        # the production lease: hosted durable writes can block the event loop
        # longer than 0.3 seconds. StateTests cover expiry with an injected clock.
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',), max_devices=10), concurrency=2,
                             max_attempts=2)

    def collector(self, factory, **kwargs):
        collector = Collector(kwargs.pop('config', self.config), self.output, factory, **kwargs)
        self.addCleanup(collector.close)
        return collector

    async def test_end_to_end_fallback_evidence_and_completion(self):
        session = FakeSession()
        collector = self.collector(lambda _: session)
        report = await collector.run()
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(session.commands, ['show version', 'terminal length 0', 'show ip arp', 'show mac-address',
                                            'show mac address-table', 'show lldp neighbors detail',
                                            'show interfaces', 'show ip interface', 'show cdp neighbors detail', 'show inventory',
                                            'show interface switchport', 'show vlan brief',
                                            'show vrf detail', 'show ip route'])
        mac = next(c for c in report['devices'][0]['commands'] if c['key'] == 'mac')
        self.assertEqual([a['status'] for a in mac['attempts']], ['unsupported', 'success'])
        self.assertTrue(collector.evidence.verify()['ok'])
        self.assertTrue(session.closed)

    async def test_timeout_prevents_fallback_and_later_commands(self):
        session = FakeSession(overrides={'show mac-address': result('show mac-address', 'partial', 'timeout')})
        report = await self.collector(lambda _: session).run()
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertNotIn('show mac address-table', session.commands)
        self.assertNotIn('show lldp neighbors detail', session.commands)
        self.assertIn('mac_timeout', report['devices'][0]['reasons'])

    async def test_denied_does_not_fallback_and_failure_is_visible(self):
        session = FakeSession(overrides={'show mac-address': result('show mac-address', 'Denied', 'denied')})
        report = await self.collector(lambda _: session).run()
        self.assertNotIn('show mac address-table', session.commands)
        self.assertEqual(report['devices'][0]['outcome'], 'partial')

    async def test_unknown_parser_response_does_not_become_success(self):
        session = FakeSession(overrides={'show ip arp': result('show ip arp', 'unexpected response')})
        report = await self.collector(lambda _: session).run()
        self.assertIn('arp_parse_unknown', report['devices'][0]['reasons'])
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_unrecognized_device_stops_after_probe(self):
        session = FakeSession(overrides={'show version': result('show version', 'Unknown operating system')})
        report = await self.collector(lambda _: session).run()
        self.assertEqual(session.commands, ['show version'])
        self.assertEqual(report['devices'][0]['outcome'], 'unsupported')
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_failed_dependency_blocks_consumer(self):
        plan = (CommandSpec('a', ('show a',), ('identity',)), CommandSpec('b', ('show b',), ('a',)))
        session = FakeSession(overrides={'show a': result('show a', '', 'denied')})
        with patch('atlas_collector.engine.resolve_plan', return_value=plan):
            report = await self.collector(lambda _: session).run()
        self.assertNotIn('show b', session.commands)
        consumer = next(c for c in report['devices'][0]['commands'] if c['key'] == 'b')
        self.assertEqual(consumer['reason'], 'dependency_failed')
        self.assertEqual(consumer['status'], 'skipped')

    async def test_invalid_dependency_plan_issues_no_feature_commands(self):
        plan = (CommandSpec('a', ('show a',), ('b',)), CommandSpec('b', ('show b',), ('a',)))
        session = FakeSession()
        with patch('atlas_collector.engine.resolve_plan', return_value=plan):
            report = await self.collector(lambda _: session).run()
        self.assertEqual(session.commands, ['show version'])
        self.assertIn('dependency_cycle', report['devices'][0]['reasons'])

    async def test_cancellation_closes_transport_and_cannot_commit_success(self):
        entered = asyncio.Event()
        class WaitingSession(FakeSession):
            async def execute(self, command):
                entered.set()
                await asyncio.Event().wait()
        session = WaitingSession()
        collector = self.collector(lambda _: session)
        task = asyncio.create_task(collector.run())
        await asyncio.wait_for(entered.wait(), 1)
        await collector.cancel()
        report = await asyncio.wait_for(task, 1)
        self.assertEqual(report['snapshot']['status'], 'cancelled')
        self.assertTrue(session.closed)
        self.assertEqual(report['snapshot']['counts']['complete'], 0)

    async def test_local_capture_failure_is_not_success_and_error_is_sanitized(self):
        collector = self.collector(lambda _: FakeSession())
        with patch.object(collector.evidence, 'command', side_effect=OSError('sensitive-local-message')):
            report = await collector.run()
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(report['devices'][0]['state'], 'failed')
        self.assertNotIn('sensitive-local-message', json.dumps(report))

    async def test_unexpected_worker_failure_does_not_wait_for_long_lease(self):
        class BrokenAdapter(FakeSession):
            async def open(self):
                raise RuntimeError('private-internal-detail')
        collector = self.collector(lambda _: BrokenAdapter(), config=replace(self.config, lease_seconds=60))
        try:
            # Allow hosted filesystem scheduling jitter, while still failing
            # well before the explicit 60-second lease could expire.
            report = await asyncio.wait_for(collector.run(), 5)
        except CollectionError as exc:
            self.assertEqual(exc.reason, 'worker_internal_failure')
        else:
            self.assertEqual(report['snapshot']['status'], 'partial',
                             'internal worker failure stalled until external test cancellation')
            self.assertNotIn('private-internal-detail', json.dumps(report))

    async def test_nonretryable_authentication_failure_does_not_rotate(self):
        sessions = []
        class BadAuth(FakeSession):
            async def open(self):
                raise CollectionError('authentication_failed', retryable=False)
        def factory(_):
            session = BadAuth(); sessions.append(session); return session
        report = await self.collector(factory).run()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(report['devices'][0]['attempt'], 1)
        self.assertTrue(sessions[0].closed)

    async def test_completed_run_resumes_without_network_work(self):
        collector = self.collector(lambda _: FakeSession())
        first = await collector.run()
        collector.session_factory = lambda _: self.fail('completed run opened a session')
        second = await collector.run()
        self.assertEqual(first['snapshot']['id'], second['snapshot']['id'])
        self.assertEqual(second['snapshot']['counts']['complete'], 1)

    async def test_concurrent_connections_respect_budget(self):
        active, peak = [0], [0]
        def opened():
            active[0] += 1; peak[0] = max(peak[0], active[0])
        def closed():
            active[0] -= 1
        config = replace(self.config, seeds=tuple(f'192.0.2.{n}' for n in range(1, 7)), concurrency=3)
        report = await self.collector(lambda _: FakeSession(opened=opened, closed=closed), config=config).run()
        self.assertLessEqual(peak[0], 3)
        self.assertGreater(peak[0], 1)
        self.assertEqual(active[0], 0)
        self.assertEqual(report['snapshot']['counts']['complete'], 6)

    async def test_neighbor_expansion_is_recursive_bounded_and_scoped(self):
        lldp = ('Local Intf: Gi1/0/1\nPort id: Gi1/0/2\nManagement Addresses:\nIP: 192.0.2.2\n'
                'IP: 203.0.113.1\n')
        addresses = []
        def factory(address):
            addresses.append(address)
            return FakeSession(overrides={'show lldp neighbors detail': result('show lldp neighbors detail', lldp)})
        report = await self.collector(factory).run()
        self.assertCountEqual(addresses, ['192.0.2.1', '192.0.2.2'])
        self.assertEqual(len(report['devices']), 2)
        self.assertTrue(any(event['detail'].get('reason') == 'outside_scope' for event in report['events']))


if __name__ == '__main__':
    unittest.main()
