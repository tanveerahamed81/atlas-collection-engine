"""Publish and reopen contradictory synthetic routes without recollection."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from atlas_collector.demo import demo_config, fixtures
from atlas_collector.engine import Collector
from atlas_collector.explain import explain_snapshot
from atlas_collector.transport import ReplaySession


class RouteGroupDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_conflicting_routes_survive_seal_verify_explain_and_resume(self):
        cases = [('show ip route', 'routes', False),
                 ('show ip route vrf BLUE', 'routes_vrf_0001', True)]
        for command, key, named in cases:
            with self.subTest(command=command), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                config = replace(demo_config(), seeds=('192.0.2.1',), concurrency=1,
                                 expand_neighbors=False, collect_vrf_routes=named)
                data = fixtures()['192.0.2.1']
                lines = [f'O 198.51.100.0/24 [110/{metric}] via 192.0.2.1, Gi0/1'
                         for metric in (20, 20, 30)]
                data[command] = '\n'.join(lines) + '\n'
                sessions = []

                def factory(_):
                    session = ReplaySession(data, settle_time=.005, command_timeout=1, idle_timeout=.5)
                    sessions.append(session)
                    return session

                collector = Collector(config, root, factory, mode='synthetic-replay')
                try:
                    report = await collector.run()
                finally:
                    collector.close()
                self.assertEqual(len(sessions), 1)
                self.assertEqual(sessions[0].executed.count(command), 1)
                self.assertEqual(report['snapshot']['status'], 'partial')
                device = report['devices'][0]
                self.assertEqual(device['outcome'], 'partial')
                rows = device['facts'][key]['rows']
                self.assertEqual([r['next_hops'][0]['metric'] for r in rows], [20, 20, 30])
                self.assertTrue(all(r.get('conflicting_observation') for r in rows))
                self.assertEqual([r['vrf'] for r in rows], ['BLUE' if named else None] * 3)
                record = next(c for c in device['commands'] if c['key'] == key)
                attempt = record['attempts'][0]
                self.assertEqual(attempt['command'], command)
                raw = (root / attempt['raw_path']).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), attempt['sha256'])
                self.assertTrue(all(line.encode() in raw for line in lines))
                saved = {name: (root / name).read_bytes() for name in ('report.json', 'manifest.json', 'index.html')}
                self.assertEqual(json.loads(saved['report.json'])['devices'][0]['facts'][key], device['facts'][key])
                explained = explain_snapshot(root)
                self.assertFalse(explained['scope']['parsers_rerun'])

                def forbidden(address):
                    self.fail('A sealed route conflict must not trigger recollection: ' + address)

                collector = Collector(config, root, forbidden, mode='synthetic-replay')
                try:
                    resumed = await collector.run()
                finally:
                    collector.close()
                self.assertEqual(resumed['devices'][0]['facts'][key], device['facts'][key])
                self.assertEqual(saved, {name: (root / name).read_bytes() for name in saved})


if __name__ == '__main__':
    unittest.main()
