"""Public-entry and delivery integrity regressions."""
import asyncio
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import time
import unittest

from atlas_collector.cli import main
from atlas_collector.contracts import CollectionError, Lease
from atlas_collector.demo import demo_config, fixtures, session_factory
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore
from atlas_collector.transport import ReplaySession, ReplayReply


class DeliveryTests(unittest.TestCase):
    def test_live_flag_required_before_config_or_network(self):
        error = io.StringIO()
        with redirect_stderr(error):
            self.assertEqual(main(['collect', '--config', 'does-not-exist', '--output', 'unused']), 1)
        self.assertIn('live_flag_required', error.getvalue())

    def test_real_cli_demo_and_verify(self):
        with tempfile.TemporaryDirectory() as output, redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(['demo', '--output', output]), 2)
            result = json.loads(stream.getvalue())
            self.assertEqual(result['counts']['complete'], 2)
            self.assertEqual(result['counts']['unsupported'], 1)
            self.assertEqual(main(['verify', '--output', output]), 0)
            self.assertTrue((Path(output) / 'index.html').is_file())
            report = json.loads((Path(output) / 'report.json').read_text())
            device = next(d for d in report['devices'] if d['address'] == '192.0.2.1')
            self.assertTrue(device['facts']['vrf_route_plan']['enabled'])
            self.assertEqual(device['facts']['vrf_route_plan']['planned_count'], 2)
            tables = [device['facts'][key] for key in ('routes', 'routes_vrf_0001', 'routes_vrf_0002')]
            self.assertEqual([table['context']['vrf'] for table in tables], [None, 'BLUE', 'GREEN'])
            shared = [next(r for r in table['rows'] if r['prefix'] == '198.51.100.0/24') for table in tables]
            self.assertEqual([row['next_hops'][0]['metric'] for row in shared], [20, 20, 0])
            self.assertEqual(tables[1]['context_provenance']['observed_context']['vrf'], 'BLUE')

    def test_authoritative_evidence_identity_cannot_be_overridden(self):
        with tempfile.TemporaryDirectory() as output:
            evidence = EvidenceStore(Path(output))
            lease = Lease('1' * 32, '192.0.2.1', '2' * 32, 1, 0, 100)
            relative = evidence.device(lease, {'snapshot_id': 'evil', 'address': '203.0.113.1', 'commands': []})
            record = evidence.read_device(relative, snapshot_id=lease.snapshot_id, address=lease.address)
            self.assertEqual(record['snapshot_id'], lease.snapshot_id)
            self.assertEqual(record['address'], lease.address)


class AsyncDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_device_deadline_retains_partial_and_stops_plan(self):
        with tempfile.TemporaryDirectory() as output:
            # This tests the whole-device deadline, including durable identity
            # writes. Give hosted filesystems time to reach the partial ARP
            # response; command/idle deadlines remain much later.
            config = replace(demo_config(), seeds=('192.0.2.1',), concurrency=1, device_timeout=2)
            fixture = fixtures()['192.0.2.1']
            fixture['show ip arp'] = ReplayReply((b'partial arp evidence',), append_prompt=False)
            session = ReplaySession(fixture, command_timeout=20, idle_timeout=10)
            collector = Collector(config, Path(output), lambda _: session)
            start = time.monotonic()
            try:
                report = await collector.run()
                self.assertLess(time.monotonic() - start, 5)
                self.assertEqual(session.executed, ['show version', 'terminal length 0', 'show ip arp'])
                self.assertEqual(report['devices'][0]['outcome'], 'partial')
                self.assertIn('device_deadline', report['devices'][0]['reasons'])
                self.assertIn(b'partial arp evidence', b''.join(p.read_bytes() for p in Path(output).rglob('*.bin')))
            finally:
                collector.close()

    async def test_resume_checks_frozen_manifest_before_resealing(self):
        with tempfile.TemporaryDirectory() as output:
            collector = Collector(demo_config(), Path(output), session_factory)
            await collector.run()
            collector.close()
            original_manifest = (Path(output) / 'manifest.json').read_bytes()
            report_path = Path(output) / 'report.json'
            report_path.write_text('{}')
            # Seal intent now rejects this conflict in read-only construction,
            # before a queue writer or device session can be opened.
            with self.assertRaisesRegex(CollectionError, 'seal_publication_conflict'):
                Collector(demo_config(), Path(output), session_factory)
            self.assertEqual((Path(output) / 'manifest.json').read_bytes(), original_manifest)
            self.assertEqual(report_path.read_text(), '{}')
