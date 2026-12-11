"""End-to-end delivery of attributed local addresses, without network expansion."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from atlas_collector import demo
from atlas_collector.contracts import CollectionError, CommandSpec
from atlas_collector.engine import Collector
from atlas_collector.explain import compact_derivations, explain_snapshot
from atlas_collector.inspector import build_html, compact_report
from atlas_collector.profiles import order_plan
from atlas_collector.transport import ReplaySession


class LocalAddressDisplayTests(unittest.TestCase):
    def test_local_parser_is_bound_to_the_reviewed_literal(self):
        for command in ('show interfaces', 'show ip interface brief', 'show ip interface Vlan10'):
            with self.subTest(command=command), self.assertRaises(CollectionError) as error:
                order_plan((CommandSpec('ip_interfaces', (command,), ('identity',), 'ip_interfaces'),))
            self.assertEqual(error.exception.reason, 'ip_interfaces_command_parser_mismatch')

    def test_legacy_models_are_not_reconstructed_by_the_explanation_preview(self):
        legacy = {'schema_version': 1, 'features': [{'key': 'interface_model', 'rows': []}]}
        self.assertEqual([f['key'] for f in compact_derivations(legacy)['features']], ['interface_model'])
        self.assertEqual(compact_derivations(None)['status'], 'not_recorded')

    def test_address_values_and_source_references_survive_bounded_copy_without_mutation(self):
        model = {'features': [{'key': 'local_addresses', 'rows': [
            {'interface': f'Vlan{i}', 'addresses': [{'address': '192.0.2.1', 'prefix_length': 32,
             'source': {'sha256': 'a' * 64}}]} for i in range(120)]}]}
        report = {'devices': [{'derivations': model}]}
        original = deepcopy(report)
        preview = compact_report(report)
        feature = preview['devices'][0]['derivations']['features'][0]
        self.assertEqual(feature['preview_rows_omitted'], 20)
        self.assertEqual(len(feature['rows']), 100)
        feature['rows'][0]['addresses'][0]['source']['sha256'] = 'changed'
        self.assertEqual(report, original)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; local-address display checks skipped')
    def test_contexts_borrowed_references_and_address_preview_are_distinct(self):
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
            if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        checks = r'''
const assert=require('node:assert/strict');
assert.equal(localContextText({state:'unknown',name:null}),'Unknown (not default)');
assert.equal(localContextText({state:'observed',name:'BLUE'}),'BLUE');
assert.equal(localContextText({state:'conflicting',name:null}),'Conflicting (withheld)');
const record={interface:'Tunnel0',status:'complete',routing_context:{state:'observed',name:'BLUE'},tunnel_context:{state:'observed',name:'UNDERLAY'},unnumbered:{state:'observed',borrowed_address:'192.0.2.1'},addresses:[]};
const cells=localAddressRecordCells(record);
assert.equal(cells[2],'BLUE');assert.equal(cells[3],'UNDERLAY');assert.equal(cells[5],'192.0.2.1 · borrowed reference');
assert.equal(localAddressRecordCells({...record,unnumbered:{state:'conflicting'}})[5],'Conflicting reference (withheld)');
assert.deepEqual(localAddressPreview([record]),{entries:[],total:0,omitted:0});
const many=[{...record,addresses:Array.from({length:125},(_,i)=>({address:'192.0.2.1',prefix_length:32,role:'primary',network:'192.0.2.1/32',source:{row_index:i},eligible_for_correlation:false}))}];
const before=JSON.stringify(many),preview=localAddressPreview(many);
assert.equal(preview.total,125);assert.equal(preview.entries.length,100);assert.equal(preview.omitted,25);
assert.equal(preview.entries[99].address.source.row_index,99);
assert.equal(localAddressCells(preview.entries[0])[6],'Observation only');
assert.equal(JSON.stringify(many),before);
'''
        result = subprocess.run(['node', '-e', common + block + checks], capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_nested_addresses_share_one_preview_budget_and_keep_all_omissions(self):
        rows = [{'interface': f'Vlan{i}', 'addresses': [
            {'address': '192.0.2.1', 'source': {'row_index': j}} for j in range(80)]} for i in range(2)]
        model = {'features': [{'key': 'local_addresses', 'rows': rows}]}
        before = deepcopy(model)
        result = compact_derivations(model)['features'][0]
        self.assertEqual([len(row['addresses']) for row in result['rows']], [80, 20])
        self.assertEqual(result['preview_addresses_total'], 160)
        self.assertEqual(result['preview_addresses_omitted'], 60)
        self.assertEqual(result['rows'][1]['preview_addresses_omitted'], 60)
        self.assertEqual(result['rows'][1]['addresses'][-1]['source']['row_index'], 19)
        self.assertEqual(compact_derivations(model, row_limit=0)['features'][0]['preview_addresses_omitted'], 160)
        self.assertEqual(model, before)


class LocalAddressPublicationTests(unittest.IsolatedAsyncioTestCase):
    async def collect(self, root, override=None):
        config = replace(demo.demo_config(), seeds=('192.0.2.1',), concurrency=1,
                         expand_neighbors=False, collect_vrf_routes=False)
        data = demo.fixtures()['192.0.2.1']
        if override is not None:
            data['show ip interface'] = override
        sessions = []

        def factory(_):
            session = ReplaySession(data, settle_time=.005, command_timeout=1, idle_timeout=.5)
            sessions.append(session)
            return session

        collector = Collector(config, root, factory, mode='synthetic-replay')
        try:
            return config, await collector.run(), sessions
        finally:
            collector.close()

    @staticmethod
    def feature(device):
        return next(f for f in device['derivations']['features'] if f['key'] == 'local_addresses')

    async def test_numbered_addresses_are_sealed_attributed_and_explained_without_recollection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, report, sessions = await self.collect(root)
            device = report['devices'][0]
            feature = self.feature(device)
            self.assertEqual(feature['status'], 'complete')
            self.assertEqual(report['snapshot']['status'], 'complete')
            self.assertEqual(sessions[0].executed.count('show ip interface'), 1)
            self.assertEqual(feature['network_commands_added'], 0)
            self.assertEqual(len(report['devices']), 1)
            self.assertEqual(report['topology']['policy'], 'atlas_exact_collection_address_and_port_v1')
            addresses = [a for r in feature['rows'] for a in r['addresses']]
            self.assertTrue(addresses)
            for address in addresses:
                self.assertFalse(address['eligible_for_correlation'])
                source = address['source']
                self.assertEqual(source['command'], 'show ip interface')
                self.assertEqual(source['line_rule'], 'lf')
                raw = (root / source['raw_path']).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), source['sha256'])
                self.assertEqual(len(raw), source['bytes'])
                record = next(c for c in device['commands'] if c['key'] == 'ip_interfaces')
                lines = record['attempts'][source['attempt_index']]['text'].split('\n')
                span = source['source_span']
                excerpt = '\n'.join(lines[span['start_line'] - 1:span['end_line']])
                self.assertIn(address['address'], excerpt)
            saved = {name: (root / name).read_bytes() for name in ('report.json', 'manifest.json', 'index.html')}
            explained = explain_snapshot(root)
            self.assertEqual(self.feature(explained['devices'][0])['rows'], feature['rows'])
            self.assertFalse(explained['scope']['parsers_rerun'])
            self.assertIn('Local IPv4 address observations', saved['index.html'].decode())
            self.assertEqual(saved, {name: (root / name).read_bytes() for name in saved})

            def forbidden(address):
                self.fail('Finalized observation must not authorize collection: ' + address)

            collector = Collector(config, root, forbidden, mode='synthetic-replay')
            try:
                resumed = await collector.run()
            finally:
                collector.close()
            self.assertEqual(self.feature(resumed['devices'][0]), feature)
            self.assertEqual(saved, {name: (root / name).read_bytes() for name in saved})

    async def test_unsupported_ip_command_does_not_replace_other_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            _, report, _ = await self.collect(Path(directory), "% Invalid input detected at '^' marker.\n")
            device = report['devices'][0]
            self.assertEqual(device['outcome'], 'partial')
            self.assertEqual(self.feature(device)['status'], 'blocked')
            self.assertEqual(self.feature(device)['rows'], [])
            self.assertTrue(device['facts']['interfaces']['rows'])
            self.assertNotIn('ip_interfaces', device['facts'])


if __name__ == '__main__':
    unittest.main()
