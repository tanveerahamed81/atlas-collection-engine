"""Public collection journeys with replay and an isolated real SSH server.

Expected outcomes come from declared demo scenarios and collection invariants.
Every network socket in this file is bound to 127.0.0.1. Synthetic secrets and
fixtures are generated solely for the test; no customer target is contacted.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import unittest

from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError
from atlas_collector.demo import ARP, MAC, VERSION, INTERFACES, IP_INTERFACES, INVENTORY, SWITCHPORT, VLANS, VRFS, ROUTES, cdp, demo_config, fixtures, lldp
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore
from atlas_collector.scope import Scope
from atlas_collector.transport import ReplayReply, ReplaySession, SSHSession


class InspectorReport(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reading = False
        self.pieces = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script' and dict(attrs).get('id') == 'atlas-report':
            self.reading = True

    def handle_data(self, data):
        if self.reading:
            self.pieces.append(data)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.reading = False

    @property
    def report(self):
        return json.loads(''.join(self.pieces))


def one_device_config(**overrides):
    return replace(demo_config(), seeds=('192.0.2.1',), concurrency=1,
                   expand_neighbors=False, **overrides)


class ReplayIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / 'run'
        self.sessions = {}

    def factory(self, data=None, **limits):
        data = fixtures() if data is None else data
        def create(address):
            session = ReplaySession(data[address], prompt='ATLAS-LAB#', settle_time=.005, **limits)
            self.sessions.setdefault(address, []).append(session)
            return session
        return create

    def collector(self, cfg=None, factory=None):
        result = Collector(cfg or demo_config(), self.output, factory or self.factory(), mode='replay')
        self.addCleanup(result.close)
        return result

    @staticmethod
    def device(report, address='192.0.2.1'):
        return next(v for v in report['devices'] if v['address'] == address)

    @staticmethod
    def command(device, key):
        return next(v for v in device['commands'] if v['key'] == key)

    async def test_demo_discovers_two_supported_devices_and_one_unknown(self):
        collector = self.collector()
        report = await asyncio.wait_for(collector.run(), 5)
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(report['snapshot']['counts']['complete'], 2)
        self.assertEqual(report['snapshot']['counts']['unsupported'], 1)
        self.assertEqual(set(self.sessions), {'192.0.2.1', '192.0.2.2', '192.0.2.3'})
        unknown = self.device(report, '192.0.2.3')
        self.assertEqual(unknown['outcome'], 'unsupported')
        self.assertEqual(self.sessions['192.0.2.3'][0].executed, ['show version'])
        for address in ('192.0.2.1', '192.0.2.2'):
            self.assertEqual(self.device(report, address)['outcome'], 'complete')
        self.assertEqual(self.device(report, '192.0.2.2')['depth'], 1)
        origins = self.device(report, '192.0.2.2')['origins']
        self.assertTrue(any(o['source'] == '192.0.2.1' and o['protocol'] == 'lldp' for o in origins))
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_neighbor_cycle_is_deduplicated_without_recollecting_seed(self):
        report = await self.collector().run()
        self.assertEqual(len(report['devices']), 3)
        self.assertTrue(all(len(sessions) == 1 for sessions in self.sessions.values()))
        duplicates = [e for e in report['events'] if e['kind'] == 'candidate_duplicate']
        self.assertTrue(any(e['address'] == '192.0.2.1' for e in duplicates))
        self.assertTrue(all(v['state'] not in ('queued', 'leased') for v in report['devices']))

    async def test_lldp_and_cdp_keep_both_origins_with_one_connection(self):
        report = await self.collector().run()
        remote = self.device(report, '192.0.2.2')
        protocols = {origin['protocol'] for origin in remote['origins'] if origin['source'] == '192.0.2.1'}
        self.assertEqual(protocols, {'lldp', 'cdp'})
        self.assertEqual(len(self.sessions['192.0.2.2']), 1)
        row = self.device(report)['facts']['interfaces']['rows'][0]
        self.assertEqual(row['output_drops'], {'value': 7, 'unit': 'unknown'})
        self.assertEqual(row['counters']['input_crc_errors'], 1)
        self.assertTrue(self.device(report)['facts']['cdp']['rows'])

    async def test_cdp_only_neighbor_can_expand_with_provenance(self):
        data = fixtures()
        data['192.0.2.1']['show lldp neighbors detail'] = 'Total entries displayed: 0\n'
        cfg = replace(demo_config(), seeds=('192.0.2.1',))
        report = await self.collector(cfg, self.factory(data)).run()
        self.assertEqual(set(self.sessions), {'192.0.2.1', '192.0.2.2'})
        origins = self.device(report, '192.0.2.2')['origins']
        self.assertTrue(any(origin['protocol'] == 'cdp' and origin['source'] == '192.0.2.1' for origin in origins))

    async def test_cdp_addresses_cannot_bypass_scope(self):
        data = fixtures()
        data['192.0.2.1']['show lldp neighbors detail'] = 'Total entries displayed: 0\n'
        data['192.0.2.1']['show cdp neighbors detail'] = cdp('198.51.100.8')
        cfg = replace(demo_config(), seeds=('192.0.2.1',))
        report = await self.collector(cfg, self.factory(data)).run()
        self.assertEqual(set(self.sessions), {'192.0.2.1'})
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertTrue(any(event['address'] == '198.51.100.8' and event['kind'] == 'candidate_rejected'
                            for event in report['events']))

    async def test_incomplete_interface_does_not_make_other_collectors_disappear(self):
        data = fixtures()
        data['192.0.2.1']['show interfaces'] = INTERFACES + 'Malformed interface is up, line protocol\n'
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'interfaces')['status'], 'partial_parse')
        self.assertEqual(self.command(device, 'cdp')['status'], 'success')
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(len(device['facts']['interfaces']['rows']), 3)

    async def test_inventory_keeps_unknown_serial_and_its_raw_evidence(self):
        collector = self.collector(one_device_config())
        report = await collector.run()
        device = self.device(report)
        rows = device['facts']['inventory']['rows']
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['product_id'], 'C9300-24T')
        self.assertEqual(rows[0]['serial_number'], 'SYNTHETIC-CHASSIS-01')
        self.assertIsNone(rows[2]['serial_number'])
        self.assertEqual(self.command(device, 'inventory')['status'], 'success')
        prep = self.command(device, 'session_paging')
        self.assertEqual(prep['phase'], 'session_preparation')
        self.assertTrue(prep['applied'])
        self.assertNotIn('session_paging', device['facts'])
        attempt = self.command(device, 'inventory')['attempts'][0]
        self.assertIn(b'SYNTHETIC-CHASSIS-01', (self.output / attempt['raw_path']).read_bytes())
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_blank_inventory_is_unknown_without_erasing_collected_facts(self):
        data = fixtures()
        data['192.0.2.1']['show inventory'] = ''
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'inventory')['status'], 'parse_unknown')
        self.assertIn('inventory_parse_unknown', device['reasons'])
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(len(device['facts']['arp']['rows']), 2)
        self.assertTrue(device['facts']['interfaces']['rows'])

    async def test_incomplete_inventory_sibling_preserves_accepted_rows_with_partial_outcome(self):
        data = fixtures()
        data['192.0.2.1']['show inventory'] += '\nNAME: "Incomplete module", DESCR: "No identity line"\n'
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'inventory')['status'], 'partial_parse')
        self.assertEqual(len(device['facts']['inventory']['rows']), 3)
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_switchport_and_vlan_rows_keep_separate_source_evidence(self):
        collector = self.collector(one_device_config())
        report = await collector.run()
        device = self.device(report)
        ports = device['facts']['switchport']['rows']
        vlans = device['facts']['vlans']['rows']
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(len(ports), 2)
        self.assertEqual((ports[0]['access_vlan'], ports[0]['native_vlan'], ports[0]['voice_vlan']),
                         (10, 1, 20))
        self.assertEqual(ports[0]['trunk_allowed_vlans']['state'], 'all')
        self.assertEqual(ports[1]['trunk_allowed_vlans']['ids'], [1, 10, 20, 30])
        self.assertTrue(ports[1]['trunk_allowed_vlans']['complete'])
        self.assertNotIn('administrative_mode', ports[0])
        self.assertEqual([row['vlan_id'] for row in vlans], [1, 10, 20, 30])
        self.assertTrue(all(row['status_normalized'] == 'active' for row in vlans))
        self.assertTrue(all('ports' not in row for row in vlans))
        for key, marker in (('switchport', b'Trunking VLANs Enabled:'), ('vlans', b'VLAN Name')):
            record = self.command(device, key)
            self.assertEqual(record['status'], 'success')
            attempt = record['attempts'][0]
            raw = (self.output / attempt['raw_path']).read_bytes()
            self.assertIn(marker, raw)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), attempt['sha256'])
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_vlan_unsupported_command_uses_only_the_declared_fallback(self):
        data = fixtures()
        data['192.0.2.1']['show vlan brief'] = "% Invalid input detected at '^' marker.\n"
        data['192.0.2.1']['show vlan-switch brief'] = VLANS
        report = await self.collector(one_device_config(), self.factory(data)).run()
        command = self.command(self.device(report), 'vlans')
        self.assertEqual([item['command'] for item in command['attempts']],
                         ['show vlan brief', 'show vlan-switch brief'])
        self.assertEqual([item['status'] for item in command['attempts']], ['unsupported', 'success'])
        self.assertEqual(command['status'], 'success')
        self.assertEqual(command['parse_diagnostics']['attempt_index'], 1)
        self.assertEqual(len(self.device(report)['facts']['vlans']['rows']), 4)

    async def test_vlan_denied_does_not_try_the_fallback(self):
        data = fixtures()
        data['192.0.2.1']['show vlan brief'] = '% Authorization failed.\n'
        data['192.0.2.1']['show vlan-switch brief'] = VLANS
        report = await self.collector(one_device_config(), self.factory(data)).run()
        command = self.command(self.device(report), 'vlans')
        self.assertEqual(command['status'], 'denied')
        self.assertEqual(len(command['attempts']), 1)
        self.assertNotIn('show vlan-switch brief', self.sessions['192.0.2.1'][0].executed)
        self.assertEqual(self.command(self.device(report), 'switchport')['status'], 'success')
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_blank_vlan_output_is_unknown_without_fallback(self):
        data = fixtures()
        data['192.0.2.1']['show vlan brief'] = ''
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'vlans')['status'], 'parse_unknown')
        self.assertNotIn('show vlan-switch brief', self.sessions['192.0.2.1'][0].executed)
        self.assertEqual(len(device['facts']['switchport']['rows']), 2)
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_rejected_vlan_keeps_parser_reason_without_admitting_facts(self):
        data = fixtures()
        data['192.0.2.1']['show vlan brief'] = (
            'VLAN Name                             Status    Ports\n'
            '---- -------------------------------- --------- -------------------------------\n'
            f'{4095:<5}{"RESERVED":<33}{"active":<10}\n')
        collector = self.collector(one_device_config(), self.factory(data))
        report = await collector.run()
        device = self.device(report)
        command = self.command(device, 'vlans')
        self.assertEqual(command['status'], 'parse_unknown')
        self.assertNotIn('vlans', device['facts'])
        diagnostic = command['parse_diagnostics']
        self.assertFalse(diagnostic['recognized'])
        self.assertEqual(diagnostic['parser'], 'vlans')
        self.assertEqual(diagnostic['attempt_index'], 0)
        self.assertGreater(diagnostic['unparsed_count'], 0)
        self.assertTrue(any('1..4094' in line for line in diagnostic['unparsed_lines']))
        self.assertNotIn('show vlan-switch brief', self.sessions['192.0.2.1'][0].executed)
        raw = (self.output / command['attempts'][0]['raw_path']).read_bytes()
        self.assertIn(b'4095', raw)
        stored = json.loads((self.output / 'report.json').read_text())
        self.assertEqual(self.command(self.device(stored), 'vlans')['parse_diagnostics'], diagnostic)
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_incomplete_allowed_vlan_list_stays_unknown_and_partial(self):
        data = fixtures()
        data['192.0.2.1']['show interface switchport'] = SWITCHPORT.replace('1,10,20,30', '1,10,20,')
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'switchport')['status'], 'partial_parse')
        trunk = device['facts']['switchport']['rows'][1]['trunk_allowed_vlans']
        self.assertIsNone(trunk['ids'])
        self.assertFalse(trunk['complete'])
        self.assertEqual(self.command(device, 'vlans')['status'], 'success')
        self.assertEqual(len(device['facts']['vlans']['rows']), 4)
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_unsupported_primary_command_uses_ordered_fallback(self):
        report = await self.collector(one_device_config()).run()
        mac = self.command(self.device(report), 'mac')
        self.assertEqual([v['command'] for v in mac['attempts']],
                         ['show mac-address', 'show mac address-table'])
        self.assertEqual([v['status'] for v in mac['attempts']], ['unsupported', 'success'])
        self.assertEqual(mac['status'], 'success')
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(len(self.device(report)['facts']['mac']['rows']), 2)

    async def test_route_and_vrf_observations_keep_context_and_independent_raw_evidence(self):
        collector = self.collector(one_device_config())
        report = await collector.run()
        device = self.device(report)
        routes = device['facts']['routes']['rows']
        vrfs = device['facts']['vrfs']['rows']
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(len(routes), 5)
        self.assertTrue(all(row['address_family'] == 'ipv4' and row['routing_table'] == 'default'
                            and row['vrf'] is None for row in routes))
        multipath = next(row for row in routes if row['prefix'] == '198.51.100.0/24')
        self.assertEqual([hop['address'] for hop in multipath['next_hops']], ['192.0.2.2', '192.0.2.3'])
        self.assertTrue(all(hop['administrative_distance'] == 110 and hop['metric'] == 20
                            for hop in multipath['next_hops']))
        self.assertEqual([row['name'] for row in vrfs], ['BLUE', 'GREEN'])
        families = {af['family']: af for af in vrfs[0]['address_families']}
        self.assertEqual(families['ipv4']['export_targets']['values'], ['RT:64512:111'])
        self.assertEqual(families['ipv6']['import_targets']['values'], ['RT:64512:610'])
        self.assertEqual(families['ipv6']['export_targets']['state'], 'unobserved')
        self.assertIsNone(families['ipv6']['export_targets']['values'])
        for key, marker in (('routes', b'198.51.100.0/24'), ('vrfs', b'VRF BLUE')):
            command = self.command(device, key)
            self.assertEqual(command['status'], 'success')
            self.assertEqual(command['parse_diagnostics']['attempt_index'], 0)
            attempt = command['attempts'][0]
            raw = (self.output / attempt['raw_path']).read_bytes()
            self.assertIn(marker, raw)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), attempt['sha256'])
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_vrf_fallback_is_ordered_and_diagnostics_belong_to_successful_attempt(self):
        data = fixtures()
        data['192.0.2.1']['show vrf detail'] = "% Invalid input detected at '^' marker.\n"
        data['192.0.2.1']['show ip vrf detail'] = VRFS
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        command = self.command(device, 'vrfs')
        self.assertEqual([attempt['command'] for attempt in command['attempts']],
                         ['show vrf detail', 'show ip vrf detail'])
        self.assertEqual([attempt['status'] for attempt in command['attempts']], ['unsupported', 'success'])
        self.assertEqual(command['parse_diagnostics']['attempt_index'], 1)
        self.assertEqual(len(device['facts']['vrfs']['rows']), 2)
        self.assertEqual(self.command(device, 'routes')['status'], 'success')

    async def test_vrf_denial_never_tries_an_alternative(self):
        data = fixtures()
        data['192.0.2.1']['show vrf detail'] = '% Authorization failed.\n'
        data['192.0.2.1']['show ip vrf detail'] = VRFS
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'vrfs')['status'], 'denied')
        self.assertNotIn('show ip vrf detail', self.sessions['192.0.2.1'][0].executed)
        self.assertNotIn('vrfs', device['facts'])
        self.assertEqual(self.command(device, 'routes')['status'], 'success')
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_blank_vrf_output_remains_unknown_without_fallback(self):
        data = fixtures()
        data['192.0.2.1']['show vrf detail'] = ''
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'vrfs')['status'], 'parse_unknown')
        self.assertNotIn('vrfs', device['facts'])
        self.assertNotIn('show ip vrf detail', self.sessions['192.0.2.1'][0].executed)
        self.assertEqual(len(device['facts']['routes']['rows']), 5)

    async def test_named_route_table_fences_subsequent_rows_in_default_command(self):
        data = fixtures()
        data['192.0.2.1']['show ip route'] = (
            'C 192.0.2.0/24 is directly connected, GigabitEthernet0/0\n'
            'Routing Table: BLUE\n'
            'S 203.0.113.0/24 [1/0] via 192.0.2.254\n'
            'Routing Table: default\n'
            'S 198.51.100.0/24 [1/0] via 192.0.2.253\n')
        collector = self.collector(one_device_config(), self.factory(data))
        report = await collector.run()
        device = self.device(report)
        rows = device['facts']['routes']['rows']
        self.assertEqual([row['prefix'] for row in rows], ['192.0.2.0/24'])
        command = self.command(device, 'routes')
        self.assertEqual(command['status'], 'partial_parse')
        self.assertGreater(command['parse_diagnostics']['unparsed_count'], 0)
        self.assertEqual(command['parse_diagnostics']['attempt_index'], 0)
        raw = (self.output / command['attempts'][0]['raw_path']).read_bytes()
        self.assertIn(b'Routing Table: BLUE', raw)
        self.assertIn(b'198.51.100.0/24', raw)
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_route_next_hops_and_vrf_names_do_not_expand_discovery_or_commands(self):
        data = fixtures()
        data['192.0.2.1']['show lldp neighbors detail'] = 'Total entries displayed: 0\n'
        data['192.0.2.1']['show cdp neighbors detail'] = 'Total cdp entries displayed : 0\n'
        data['192.0.2.1']['show ip route'] = ROUTES.replace('192.0.2.4', '192.0.2.254')
        data['192.0.2.1']['show vrf detail'] = VRFS.replace('VRF BLUE', 'VRF 192.0.2.253')
        cfg = replace(demo_config(), seeds=('192.0.2.1',), concurrency=1)
        report = await self.collector(cfg, self.factory(data)).run()
        self.assertEqual([device['address'] for device in report['devices']], ['192.0.2.1'])
        self.assertEqual(set(self.sessions), {'192.0.2.1'})
        self.assertEqual(report['snapshot']['status'], 'complete')
        executed = self.sessions['192.0.2.1'][0].executed
        self.assertIn('show ip route', executed)
        self.assertFalse(any(command.startswith('show ip route vrf') for command in executed))
        self.assertFalse(any('192.0.2.25' in command for command in executed))
        self.assertEqual(self.device(report)['neighbors'], [])

    async def test_blank_routes_do_not_claim_an_empty_default_rib(self):
        data = fixtures()
        data['192.0.2.1']['show ip route'] = ''
        report = await self.collector(one_device_config(), self.factory(data)).run()
        device = self.device(report)
        self.assertEqual(self.command(device, 'routes')['status'], 'parse_unknown')
        self.assertNotIn('routes', device['facts'])
        self.assertEqual(len(device['facts']['vrfs']['rows']), 2)
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_denied_primary_command_does_not_try_an_alternative(self):
        data = fixtures()
        data['192.0.2.1']['show mac-address'] = '% Authorization failed.'
        report = await self.collector(one_device_config(), self.factory(data)).run()
        mac = self.command(self.device(report), 'mac')
        self.assertEqual(mac['status'], 'denied')
        self.assertEqual(len(mac['attempts']), 1)
        self.assertNotIn('show mac address-table', self.sessions['192.0.2.1'][0].executed)
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertNotIn('mac', self.device(report)['facts'])

    async def test_timeout_persists_partial_bytes_and_skips_following_commands(self):
        data = fixtures()
        data['192.0.2.1']['show mac-address'] = ReplayReply((b'partial MAC table bytes',), append_prompt=False)
        cfg = one_device_config(command_timeout=.2, idle_timeout=.05)
        collector = self.collector(cfg, self.factory(data, command_timeout=.2, idle_timeout=.05))
        report = await collector.run()
        device = self.device(report)
        mac = self.command(device, 'mac')
        self.assertEqual(mac['status'], 'timeout')
        self.assertEqual(self.command(device, 'lldp')['status'], 'skipped')
        self.assertEqual(self.sessions['192.0.2.1'][0].executed,
                         ['show version', 'terminal length 0', 'show ip arp', 'show mac-address'])
        record = mac['attempts'][0]
        raw = (self.output / record['raw_path']).read_bytes()
        self.assertIn(b'partial MAC table bytes', raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), record['sha256'])
        self.assertEqual(device['outcome'], 'partial')
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_cancellation_fences_completion_but_retains_partial_command(self):
        data = fixtures()
        data['192.0.2.1']['show ip arp'] = ReplayReply((b'cancel-partial-evidence',), append_prompt=False)
        received = asyncio.Event()
        base = self.factory(data, command_timeout=5, idle_timeout=4)
        def factory(address):
            session = base(address)
            original_read = session.channel.read
            async def observed_read(size=4096):
                chunk = await original_read(size)
                if b'cancel-partial-evidence' in chunk:
                    received.set()
                return chunk
            session.channel.read = observed_read
            return session
        collector = self.collector(one_device_config(), factory)
        running = asyncio.create_task(collector.run())
        await asyncio.wait_for(received.wait(), 2)
        await collector.cancel()
        report = await asyncio.wait_for(running, 2)
        self.assertEqual(report['snapshot']['status'], 'cancelled')
        self.assertEqual(report['snapshot']['counts']['complete'], 0)
        self.assertEqual(report['snapshot']['counts']['cancelled'], 1)
        self.assertEqual(self.device(report)['state'], 'cancelled')
        self.assertIsNone(self.device(report).get('artifact'))
        captures = list((self.output / 'artifacts').rglob('*.bin'))
        self.assertTrue(any(b'cancel-partial-evidence' in path.read_bytes() for path in captures))
        self.assertNotIn('show mac-address', self.sessions['192.0.2.1'][0].executed)
        self.assertTrue(collector.evidence.verify()['ok'])

    async def test_completed_resume_does_not_open_another_session(self):
        cfg = one_device_config()
        original = self.collector(cfg)
        before = await original.run()
        first_artifact = original.state.tasks(original.snapshot_id)[0]['artifact']
        old_bytes = (self.output / first_artifact).read_bytes()
        def forbidden(address):
            self.fail('completed snapshot unexpectedly opened a device session')
        resumed = self.collector(cfg, forbidden)
        after = await resumed.run()
        self.assertEqual(after['snapshot']['id'], before['snapshot']['id'])
        self.assertEqual(after['snapshot']['counts'], before['snapshot']['counts'])
        self.assertEqual(after['snapshot']['status'], 'complete')
        self.assertEqual((self.output / first_artifact).read_bytes(), old_bytes)
        self.assertTrue(resumed.evidence.verify()['ok'])

    async def test_raw_tamper_detected_and_resume_does_not_reseal_it(self):
        cfg = one_device_config()
        collector = self.collector(cfg)
        report = await collector.run()
        attempt = self.command(self.device(report), 'identity')['attempts'][0]
        raw_path = self.output / attempt['raw_path']
        raw_path.write_bytes(raw_path.read_bytes() + b'forged')
        verification = collector.evidence.verify()
        self.assertFalse(verification['ok'])
        self.assertTrue(any(f['path'] == attempt['raw_path'] for f in verification['failures']))
        manifest_before = (self.output / 'manifest.json').read_bytes()
        with self.assertRaises(CollectionError):
            # A persisted intent makes evidence validation part of read-only
            # constructor preflight, ahead of the former run-time check.
            self.collector(cfg, lambda address: self.fail('tampered resume opened a session'))
        self.assertEqual((self.output / 'manifest.json').read_bytes(), manifest_before)

    async def test_report_and_offline_inspector_represent_the_same_result(self):
        report = await self.collector().run()
        stored = json.loads((self.output / 'report.json').read_text())
        self.assertEqual(stored['snapshot'], report['snapshot'])
        parser = InspectorReport()
        parser.feed((self.output / 'index.html').read_text())
        embedded = parser.report
        self.assertEqual(embedded['snapshot']['status'], 'partial')
        self.assertEqual(embedded['snapshot']['counts'], report['snapshot']['counts'])
        self.assertEqual({v['address'] for v in embedded['devices']},
                         {v['address'] for v in report['devices']})


@unittest.skipUnless(importlib.util.find_spec('asyncssh'), 'optional AsyncSSH dependency not installed')
class SSHCollectorIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import asyncssh
        self.asyncssh = asyncssh
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / 'run'
        self.key = asyncssh.generate_private_key('ssh-ed25519')
        self.commands = []
        self.sessions = []
        self.auth_requests = 0
        self.processes = []
        owner = self
        class Server(asyncssh.SSHServer):
            def begin_auth(self, username): return True
            def password_auth_supported(self): return True
            def validate_password(self, username, password):
                owner.auth_requests += 1
                return username == 'collector' and password == 'synthetic-only'

        replies = {'show version': VERSION, 'terminal length 0': '', 'show ip arp': ARP,
                   'show mac-address': "% Invalid input detected at '^' marker.",
                   'show mac address-table': MAC,
                   'show lldp neighbors detail': 'Total entries displayed: 0\n',
                   'show interfaces': INTERFACES,
                   'show ip interface': IP_INTERFACES,
                   'show cdp neighbors detail': 'Total cdp entries displayed : 0\n',
                   'show inventory': INVENTORY,
                   'show interface switchport': SWITCHPORT, 'show vlan brief': VLANS,
                   'show vrf detail': VRFS, 'show ip route': ROUTES}
        async def process(shell):
            owner.processes.append(shell)
            shell.stdout.write(b'Isolated synthetic collector integration server\r\nLAB#')
            try:
                while True:
                    line = await shell.stdin.readline()
                    if not line:
                        break
                    command = line.strip().decode()
                    owner.commands.append(command)
                    body = replies.get(command, '% Invalid input detected.')
                    shell.stdout.write(command.encode() + b'\r\n' + body.replace('\n', '\r\n').encode() + b'\r\nLAB#')
            except (asyncssh.Error, asyncio.CancelledError):
                pass
            finally:
                shell.close()
        self.server = await asyncssh.create_server(Server, '127.0.0.1', 0,
            server_host_keys=[self.key], process_factory=process, encoding=None, line_editor=False)
        self.port = self.server.get_port()
        self.hosts = Path(self.temp.name) / 'known_hosts'
        self.hosts.write_bytes(f'[127.0.0.1]:{self.port} '.encode() + self.key.export_public_key())
        self.addAsyncCleanup(self.stop)

    async def stop(self):
        for process in self.processes:
            process.close()
        for session in self.sessions:
            await session.close()
        self.server.close()
        await self.server.wait_closed()

    def config(self, **kwargs):
        return Config(seeds=('127.0.0.1',), scope=Scope(('127.0.0.1/32',)),
                      concurrency=1, expand_neighbors=False, port=self.port,
                      username='collector', known_hosts=str(self.hosts), **kwargs)

    def factory(self, *, password='synthetic-only', port=None, connect_timeout=1):
        def create(address):
            result = SSHSession(address, 'collector', self.hosts, password=password,
                                port=self.port if port is None else port, settle_time=.005,
                                connect_timeout=connect_timeout, command_timeout=1, idle_timeout=.5)
            self.sessions.append(result)
            return result
        return create

    def collector(self, cfg=None, factory=None):
        result = Collector(cfg or self.config(), self.output, factory or self.factory(), mode='ssh')
        self.addCleanup(result.close)
        return result

    async def test_real_ssh_collection_through_sealed_evidence_and_inspector(self):
        collector = self.collector()
        report = await asyncio.wait_for(collector.run(), 5)
        self.assertEqual(report['mode'], 'ssh')
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(report['snapshot']['counts']['complete'], 1)
        self.assertEqual(self.commands, ['show version', 'terminal length 0', 'show ip arp', 'show mac-address',
                                         'show mac address-table', 'show lldp neighbors detail',
                                         'show interfaces', 'show ip interface', 'show cdp neighbors detail', 'show inventory',
                                         'show interface switchport', 'show vlan brief',
                                         'show vrf detail', 'show ip route'])
        device = report['devices'][0]
        self.assertEqual(device['fingerprint']['os'], 'iosxe')
        self.assertEqual(device['fingerprint']['model'], 'C9300-24T')
        self.assertEqual(len(device['facts']['arp']['rows']), 2)
        self.assertEqual(len(device['facts']['inventory']['rows']), 3)
        self.assertIsNone(device['facts']['inventory']['rows'][2]['serial_number'])
        self.assertEqual(len(device['facts']['switchport']['rows']), 2)
        self.assertEqual(len(device['facts']['vlans']['rows']), 4)
        self.assertEqual(next(c for c in device['commands'] if c['key'] == 'session_paging')['phase'],
                         'session_preparation')
        self.assertEqual(len(device['facts']['mac']['rows']), 2)
        manifest = json.loads((self.output / 'manifest.json').read_text())
        paths = {v['path'] for v in manifest['files']}
        for command in device['commands']:
            for attempt in command['attempts']:
                raw = (self.output / attempt['raw_path']).read_bytes()
                self.assertIn(attempt['raw_path'], paths)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), attempt['sha256'])
                self.assertIn(attempt['command'].encode(), raw)
                self.assertNotIn(b'synthetic-only', raw)
        self.assertTrue(collector.evidence.verify()['ok'])
        parser = InspectorReport()
        parser.feed((self.output / 'index.html').read_text())
        self.assertEqual(parser.report['snapshot']['status'], 'complete')
        self.assertEqual(parser.report['mode'], 'ssh')

    async def test_authentication_failure_is_not_retried(self):
        collector = self.collector(self.config(max_attempts=3), self.factory(password='incorrect'))
        report = await asyncio.wait_for(collector.run(), 5)
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(report['snapshot']['counts']['failed'], 1)
        self.assertEqual(report['devices'][0]['attempt'], 1)
        self.assertEqual(report['devices'][0]['error'], 'authentication_failed')
        self.assertEqual(len(self.sessions), 1)
        self.assertEqual(self.commands, [])

    async def test_refused_connection_retries_only_to_configured_bound(self):
        # A bound, non-listening loopback socket reserves the port while refusing
        # TCP connections. No remote host or unroutable address is involved.
        reservation = socket.socket()
        reservation.bind(('127.0.0.1', 0))
        self.addCleanup(reservation.close)
        port = reservation.getsockname()[1]
        # Windows can deliver the local refusal after the former 1s budget.
        # Keep the exact refusal classification while giving the OS the normal
        # 10s connect budget. Two attempts plus 1s backoff remain bounded.
        collector = self.collector(self.config(max_attempts=2, connect_timeout=10),
                                   self.factory(port=port, connect_timeout=10))
        report = await asyncio.wait_for(collector.run(), 25)
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(report['snapshot']['counts']['failed'], 1)
        self.assertEqual(report['devices'][0]['attempt'], 2)
        self.assertEqual(len(self.sessions), 2)
        self.assertEqual(self.commands, [])
        retries = [e for e in report['events'] if e['kind'] == 'device_retry']
        self.assertEqual(len(retries), 1)
        self.assertEqual(report['devices'][0]['error'], 'connection_failed')


if __name__ == '__main__':
    unittest.main()
