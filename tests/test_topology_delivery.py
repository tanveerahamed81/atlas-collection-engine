"""Independent publication, preview and exact cross-device evidence contracts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from atlas_collector.contracts import CollectionError
from atlas_collector.explain import compact_topology, explain_snapshot
from atlas_collector.inspector import build_html, compact_report


class TopologyPreviewTests(unittest.TestCase):
    def test_legacy_projection_stays_not_recorded(self):
        result = compact_topology(None)
        self.assertEqual(result['status'], 'not_recorded')
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'], [])
        self.assertNotIn('topology', compact_report({'devices': []}))

    def test_preview_preserves_full_counts_and_declares_every_trim(self):
        topology = {'status': 'partial', 'counts': {'neighbor_rows': 143, 'links': 102},
                    'rows': [{'sources': {'neighbor': {'sha256': 'a' * 64}}} for _ in range(143)],
                    'links': [{'observation_ids': list(range(120))} for _ in range(102)],
                    'devices': [{'address': '192.0.2.1'} for _ in range(117)],
                    'diagnostics': ['observed' for _ in range(105)]}
        report = {'devices': [], 'topology': topology}
        before = deepcopy(report)
        preview = compact_report(report)
        value = preview['topology']
        for key, total in [('rows', 143), ('links', 102), ('devices', 117), ('diagnostics', 105)]:
            self.assertEqual(len(value[key]), 100)
            self.assertEqual(value['preview_' + key + '_total'], total)
            self.assertEqual(value['preview_' + key + '_omitted'], total - 100)
        self.assertEqual(value['links'][0]['preview_observation_ids_omitted'], 20)
        self.assertEqual(len(value['links'][0]['observation_ids']), 100)
        self.assertEqual(value['counts'], topology['counts'])
        self.assertEqual(preview['ui_limits']['topology_entries_omitted'], 67)
        self.assertTrue(preview['ui_limits']['active'])
        value['rows'][0]['sources']['neighbor']['sha256'] = 'changed'
        self.assertEqual(report, before)

    def test_preview_limit_rejects_invalid_types_and_ranges(self):
        for invalid in (True, -1, 101, 1.5, '2'):
            with self.subTest(value=invalid), self.assertRaises(CollectionError):
                compact_topology({}, row_limit=invalid)
        self.assertEqual(compact_topology({'rows': [1]}, row_limit=0)['rows'], [])

    def test_relationship_text_is_inert_and_offline(self):
        payload = '</script><img src=x onerror=alert(1)>\u2028'
        page = build_html({'topology': {'rows': [{'reason': payload}]}})
        self.assertEqual(page.count('</script>'), 2)
        self.assertNotIn(payload, page)
        self.assertNotIn('.innerHTML', page)
        self.assertIn("connect-src 'none'", page)
        self.assertIn('aria-label="Neighbor relationships"', page)
        embedded = json.loads(re.search(
            r'<script id="atlas-report" type="application/json">(.*?)</script>', page, re.S).group(1))
        self.assertEqual(embedded['topology']['rows'][0]['reason'], payload)

    def run_helpers(self, checks):
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        result = subprocess.run(['node', '-e', common + block + checks], capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; relationship navigation check skipped')
    def test_source_navigation_selects_exact_peer_and_refuses_duplicate_devices(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const s={command_key:'interfaces',attempt_index:0,command:'show interfaces',raw_path:'artifacts/test.bin',sha256:'a'.repeat(64),bytes:7,snapshot_id:'b'.repeat(32),address:'192.0.2.2',device_attempt:1};
const a={key:s.command_key,ordinal:0,command:s.command,raw_path:s.raw_path,sha256:s.sha256,bytes:7,snapshot_id:s.snapshot_id,address:s.address,attempt:1,status:'success'};
const peer={address:s.address,snapshot_id:s.snapshot_id,attempt:1,commands:[{key:'interfaces',status:'success',attempts:[a]}]};
const values=[{address:'192.0.2.1'},peer];
assert.deepEqual(topologySourceTarget(values,s),{deviceIndex:1,commandIndex:0,attemptIndex:0});
assert.equal(topologySourceTarget([...values,peer],s),null);
for(const mutation of [{address:'192.0.2.1'},{device_attempt:2},{snapshot_id:'c'.repeat(32)},{sha256:'c'.repeat(64)},{bytes:8},{attempt_index:1}])assert.equal(topologySourceTarget(values,{...s,...mutation}),null);
assert.equal(topologySourceTarget(values,null),null);
assert.equal(topologySourceTarget([{...peer,commands:[peer.commands[0],peer.commands[0]]}],s),null);
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; relationship display check skipped')
    def test_display_keeps_directions_distinct_from_observation_count(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const cells=topologyLinkCells({endpoints:[{address:'192.0.2.1',interface:'Gi1/0/1'},{address:'192.0.2.2',interface:'Gi1/0/1'}],direction_count:1,evidence:'one_sided',observation_ids:['lldp','cdp']});
assert.equal(cells[2],'one_sided');assert.equal(cells[3],'1');assert.equal(cells[4],'2');
const unresolved=topologyRowCells({protocol:'cdp',local:{address:'192.0.2.1',interface:'Gi1/0/1'},remote:{address:null,interface:'Gi1/0/2'},state:'unresolved',reason:'peer_not_collected',advertised_addresses:['192.0.2.99']});
assert.ok(unresolved[2].startsWith('Not observed'));assert.equal(unresolved[3],'unresolved');assert.equal(unresolved[4],'peer_not_collected');assert.equal(unresolved[5],'192.0.2.99');
''')


class TopologyPublicationTests(unittest.IsolatedAsyncioTestCase):
    async def collect(self, root, platform):
        from atlas_collector.engine import Collector
        if platform == 'iosxe':
            from atlas_collector.demo import demo_config, session_factory
            config = demo_config(collect_vrf_routes=True)
        else:
            from atlas_collector.demo_xr import demo_config, session_factory
            config = demo_config()
        opened = []
        def factory(address):
            opened.append(address)
            return session_factory(address)
        collector = Collector(config, root, factory, mode='synthetic-replay-' + platform)
        try:
            report = await collector.run()
        finally:
            collector.close()
        return config, report, opened

    async def test_xe_projection_is_sealed_explained_and_resumes_without_connections(self):
        from atlas_collector.engine import Collector
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            config, report, opened = await self.collect(root, 'iosxe')
            self.assertEqual(len(opened), 3)
            captures = sum(len(c.get('attempts', [])) for d in report['devices'] for c in d.get('commands', []))
            self.assertEqual(captures, 33)
            self.assertEqual(report['topology']['schema'], 'atlas-neighbor-projection-v1')
            self.assertEqual(report['topology']['network_commands_added'], 0)
            self.assertFalse(report['topology']['physical_link_certified'])
            self.assertEqual(report['topology']['counts']['links'], 1)
            self.assertEqual(report['topology']['counts']['resolved_rows'], 4)
            self.assertEqual(report['topology']['links'][0]['evidence'], 'reciprocal')
            self.assertEqual(report['topology']['links'][0]['direction_count'], 2)
            self.assertEqual(report['snapshot']['status'], 'partial')
            self.assertEqual(json.loads((root / 'report.json').read_text())['topology'], report['topology'])
            before = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in root.rglob('*') if p.is_file()}
            explained = explain_snapshot(root)
            self.assertEqual(explained['topology']['counts'], report['topology']['counts'])
            self.assertEqual(explained['scope']['network_connections_opened'], 0)
            self.assertFalse(explained['scope']['parsers_rerun'])
            self.assertEqual(before, {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in root.rglob('*') if p.is_file()})
            def forbidden(address):
                self.fail('Saved topology must not authorize a new connection: ' + address)
            collector = Collector(config, root, forbidden, mode='synthetic-replay-iosxe')
            try:
                resumed = await collector.run()
            finally:
                collector.close()
            self.assertEqual(resumed['topology'], report['topology'])
            self.assertEqual(before['report.json'], hashlib.sha256((root / 'report.json').read_bytes()).hexdigest())

    async def test_xr_projection_adds_no_commands_and_keeps_recorded_family(self):
        with tempfile.TemporaryDirectory() as directory:
            _, report, opened = await self.collect(Path(directory).resolve(), 'iosxr')
            self.assertEqual(len(opened), 3)
            self.assertEqual(sum(len(c.get('attempts', [])) for d in report['devices']
                                 for c in d.get('commands', [])), 13)
            self.assertEqual(report['topology']['network_commands_added'], 0)
            self.assertFalse(report['topology']['physical_link_certified'])
            self.assertEqual(report['topology']['counts']['links'], 1)
            self.assertEqual(report['topology']['counts']['resolved_rows'], 4)
            self.assertEqual(report['topology']['links'][0]['evidence'], 'reciprocal')
            self.assertTrue(any(d.get('platform') == 'iosxr' for d in report['topology']['devices']))


if __name__ == '__main__':
    unittest.main()
