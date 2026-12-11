"""Public collector journeys for attributed models and saved explanations.

All inputs are authored replay fixtures. These tests exercise the session,
parsers, queue, device artifact, manifest and read-only explanation together.
"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector import demo, demo_xr
from atlas_collector.engine import Collector
from atlas_collector.explain import explain_snapshot
from atlas_collector.models import derive_models
from atlas_collector.profiles import fingerprint
from atlas_collector.transport import ReplaySession


XE_COMMANDS = ['show version', 'terminal length 0', 'show ip arp', 'show mac-address',
               'show mac address-table', 'show lldp neighbors detail', 'show interfaces', 'show ip interface',
               'show cdp neighbors detail', 'show inventory', 'show interface switchport',
               'show vlan brief', 'show vrf detail', 'show ip route']
XR_COMMANDS = ['show version', 'terminal length 0', 'show lldp neighbors detail',
               'show cdp neighbors detail', 'show interface', 'show inventory all']


class DerivedCollectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.sessions = []

    def collector(self, *, xr=False, overrides=None):
        module = demo_xr if xr else demo
        config = replace(module.demo_config(), seeds=('192.0.2.1',), concurrency=1,
                         expand_neighbors=False, collect_vrf_routes=False)
        fixtures = module.fixtures()['192.0.2.1']
        fixtures.update(overrides or {})

        class Session(ReplaySession):
            was_closed = False

            async def close(self):
                await super().close()
                self.was_closed = True

        def factory(_):
            session = Session(fixtures, prompt=demo_xr.PROMPT if xr else 'ATLAS-LAB#',
                              settle_time=.005, command_timeout=1, idle_timeout=.5)
            self.sessions.append(session)
            return session

        collector = Collector(config, self.root, factory, mode='synthetic-replay')
        self.addCleanup(collector.close)
        return collector

    @staticmethod
    def feature(device, key):
        return next(f for f in device['derivations']['features'] if f['key'] == key)

    async def test_xe_model_runs_after_cleanup_preserves_identity_and_exact_source_bytes(self):
        collector = self.collector()
        observed_cleanup = []

        def after_close(*args, **kwargs):
            observed_cleanup.append(all(s.was_closed for s in self.sessions))
            return derive_models(*args, **kwargs)

        with patch('atlas_collector.models.derive_models', side_effect=after_close):
            report = await collector.run()
        device = report['devices'][0]
        model = self.feature(device, 'interface_model')
        self.assertEqual(observed_cleanup, [True])
        self.assertEqual(self.sessions[0].executed, XE_COMMANDS)
        self.assertEqual(device['derivations']['network_commands_added'], 0)
        self.assertEqual(report['snapshot']['status'], 'complete')
        self.assertEqual(model['status'], 'complete')
        rows = {row['interface']: row for row in model['rows']}
        access = rows['GigabitEthernet1/0/1']
        self.assertEqual(access['switchport']['observation']['access_vlan'], 10)
        self.assertEqual(access['interface_observation']['counters']['input_crc_errors'], 1)
        self.assertNotIn('admin_state', access['interface_observation'])
        self.assertEqual(rows['Vlan10']['switchport']['state'], 'unobserved')
        self.assertEqual(device['fingerprint']['model'], fingerprint(demo.VERSION).model)
        for key in ('interfaces', 'switchport'):
            source = access['sources'][key]
            raw = (self.root / source['raw_path']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), source['sha256'])
            self.assertEqual(len(raw), source['bytes'])
            self.assertEqual(source['snapshot_id'], report['snapshot']['id'])
            self.assertEqual(source['address'], '192.0.2.1')
        explanation = explain_snapshot(self.root)
        self.assertEqual(explanation['devices'][0]['derivations']['features'][0]['rows'], model['rows'])
        self.assertTrue(explanation['integrity']['ok'])
        self.assertEqual(explanation['integrity']['report_capture_references_verified'], len(XE_COMMANDS))
        self.assertIn('Derived interface model', (self.root / 'index.html').read_text())

    async def test_failed_optional_input_keeps_base_rows_with_explicit_missing_evidence(self):
        report = await self.collector(overrides={'show interface switchport': '% Authorization failed\n'}).run()
        device = report['devices'][0]
        model = self.feature(device, 'interface_model')
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(len(model['rows']), 3)
        self.assertEqual(model['dependencies'][1]['state'], 'unavailable')
        self.assertFalse(model['dependencies'][1]['recognized_empty'])
        self.assertTrue(all(row['switchport']['observation'] is None for row in model['rows']))
        self.assertIn('derived_interface_model_partial', device['reasons'])
        self.assertEqual(self.sessions[0].executed, XE_COMMANDS)

    async def test_required_parse_failure_blocks_model_but_keeps_other_evidence(self):
        report = await self.collector(overrides={'show interfaces': 'Unrecognized interface response\n'}).run()
        device = report['devices'][0]
        model = self.feature(device, 'interface_model')
        self.assertEqual(model['status'], 'blocked')
        self.assertEqual(model['rows'], [])
        self.assertTrue(device['facts']['switchport']['rows'])
        self.assertIn('derived_interface_model_blocked', device['reasons'])
        self.assertTrue(explain_snapshot(self.root)['integrity']['ok'])

    async def test_duplicate_optional_rows_withhold_enrichment_and_expose_both_sources(self):
        duplicate = 'Name: Gi1/0/1\nOperational Mode: trunk\nTrunking VLANs Enabled: NONE\n'
        report = await self.collector(overrides={'show interface switchport': demo.SWITCHPORT + '\n' + duplicate}).run()
        model = self.feature(report['devices'][0], 'interface_model')
        row = next(row for row in model['rows'] if row['interface'] == 'GigabitEthernet1/0/1')
        self.assertEqual(row['switchport']['state'], 'ambiguous')
        self.assertIsNone(row['switchport']['observation'])
        self.assertEqual(len(row['switchport']['candidate_sources']), 2)
        self.assertNotEqual(row['switchport']['candidate_sources'][0]['source_span'],
                            row['switchport']['candidate_sources'][1]['source_span'])
        self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_xr_corroboration_keeps_banner_fingerprint_and_original_commands(self):
        report = await self.collector(xr=True).run()
        device = report['devices'][0]
        result = self.feature(device, 'identity_refinement')
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['base_model'], 'ASR-9001')
        self.assertEqual(result['effective_model'], 'ASR-9001')
        self.assertEqual(result['basis'], 'corroborated')
        self.assertEqual(device['fingerprint']['model'], 'ASR-9001')
        self.assertEqual(self.sessions[0].executed, XR_COMMANDS)
        source = result['provenance'][0]
        self.assertEqual(source['line_rule'], 'lf')
        self.assertEqual(source['source_span'], {'start_line': 2, 'end_line': 3})
        self.assertTrue(explain_snapshot(self.root)['integrity']['ok'])

    async def test_xr_inventory_can_fill_derived_model_without_mutating_banner_identity(self):
        report = await self.collector(xr=True, overrides={
            'show version': 'Cisco IOS XR Software, Version 7.8.2\n'}).run()
        device = report['devices'][0]
        result = self.feature(device, 'identity_refinement')
        self.assertIsNone(device['fingerprint']['model'])
        self.assertEqual(result['effective_model'], 'ASR-9001')
        self.assertEqual(result['basis'], 'inventory')
        self.assertEqual(self.sessions[0].executed, XR_COMMANDS)

    async def test_xr_chassis_component_cannot_turn_into_effective_model(self):
        inventory = 'NAME: "Chassis", DESCR: "Chassis fan tray"\nPID: ASR-9001, VID: V01, SN: SYNTHETIC-FAN\n'
        report = await self.collector(xr=True, overrides={'show inventory all': inventory}).run()
        device = report['devices'][0]
        result = self.feature(device, 'identity_refinement')
        self.assertEqual(result['status'], 'partial')
        self.assertIsNone(result['effective_model'])
        self.assertEqual(len(result['candidates']), 1)
        self.assertIn('chassis_component_ambiguous', result['reasons'])
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertEqual(next(c for c in device['commands'] if c['key'] == 'inventory')['status'], 'success')

    async def test_unsupported_identity_stops_before_models_and_explains_saved_outcome(self):
        report = await self.collector(overrides={'show version': 'ExampleOS release 3.1\n'}).run()
        device = report['devices'][0]
        self.assertEqual(device['outcome'], 'unsupported')
        self.assertEqual(device['derivations']['status'], 'not_applicable')
        self.assertEqual(device['derivations']['features'], [])
        self.assertEqual(self.sessions[0].executed, ['show version'])
        self.assertEqual(explain_snapshot(self.root)['devices'][0]['derivations']['status'], 'not_applicable')


if __name__ == '__main__':
    unittest.main()
