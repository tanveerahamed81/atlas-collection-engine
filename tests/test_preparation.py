"""Session setup behavior through the collector and real terminal framing.

Expected command/empty-response behavior comes from SRC-PREP01/02. Partial
outcomes with bounded pager continuation are explicit Atlas policy. All network
addresses and transcripts below are synthetic; no device connection is made.
"""
from __future__ import annotations

import asyncio
import base64
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError, CommandSpec, Fingerprint, SessionPreparationSpec
from atlas_collector.engine import Collector
from atlas_collector.evidence import digest
from atlas_collector.preparation import resolve_preparation, validate_preparation
from atlas_collector.profiles import order_plan
from atlas_collector.scope import Scope
from atlas_collector.transport import ReplayReply, ReplaySession


PAGING = 'terminal length 0'
VERSION = 'Cisco IOS XE Software, Version 17.12.4\nCisco C9200L processor with memory\n'
ARP_HEADER = 'Protocol  Address  Age (min)  Hardware Addr  Type  Interface\n'
ARP_ROW = 'Internet  192.0.2.80  2  0011.2233.4455  ARPA  Gi1/0/1\n'
# Keep these tests independent of growth in the observation feature registry.
# Qualification, preparation, terminal framing, evidence and acceptance remain real.
OBSERVATIONS = (
    CommandSpec('arp', ('show ip arp',), ('identity',), 'arp'),
    CommandSpec('later', ('show later',), ('identity',)),
)


class PreparationContractTests(unittest.TestCase):
    def test_only_existing_qualified_iosxe_versions_receive_preparation(self):
        for version in ('16.12.10', '17.12.4'):
            with self.subTest(version=version):
                specs = resolve_preparation(Fingerprint('cisco', 'iosxe', version))
                self.assertEqual([(s.key, s.command) for s in specs], [('session_paging', PAGING)])
        for identity in (Fingerprint(), Fingerprint('cisco', 'iosxr', '17.12.4'),
                         Fingerprint('cisco', 'nxos', '17.12.4'),
                         Fingerprint('cisco', 'iosxe', '18.1.1'),
                         Fingerprint('cisco', 'iosxe', '17.any'),
                         Fingerprint('other', 'iosxe', '17.12.4')):
            with self.subTest(identity=identity), self.assertRaises(CollectionError):
                resolve_preparation(identity)

    def test_exact_allowlist_does_not_weaken_observation_command_gate(self):
        spec = SessionPreparationSpec('session_paging', PAGING)
        self.assertEqual(validate_preparation((spec,)), (spec,))
        for command in ('terminal length 1', 'terminal width 0', 'enable',
                        'terminal length 0;show version', 'terminal length 0\nreload',
                        'terminal length 0 ', 'TERMINAL LENGTH 0'):
            with self.subTest(command=command), self.assertRaisesRegex(CollectionError, 'unsafe_preparation_command'):
                validate_preparation((replace(spec, command=command),))
        with self.assertRaisesRegex(CollectionError, 'unsafe_preparation_command'):
            validate_preparation((replace(spec, key='arbitrary'),))
        for key, command in (('unknown', None), (None, None), ([], PAGING),
                             ('session_paging', []), ('', ''), ('session_paging', '')):
            with self.subTest(key=key, command=command), self.assertRaisesRegex(CollectionError, 'unsafe_preparation_command'):
                validate_preparation((SessionPreparationSpec(key, command),))
        with self.assertRaisesRegex(CollectionError, 'duplicate_command_key'):
            validate_preparation((spec, spec))
        with self.assertRaisesRegex(CollectionError, 'duplicate_command_key'):
            validate_preparation((spec,), reserved=('identity', 'session_paging'))
        with self.assertRaisesRegex(CollectionError, 'invalid_preparation_spec'):
            validate_preparation((CommandSpec('session_paging', (PAGING,)),))
        with self.assertRaisesRegex(CollectionError, 'unsafe_profile_command'):
            order_plan((CommandSpec('session_paging', (PAGING,)),))


class PreparationIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.case = 0
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)), concurrency=1,
                             expand_neighbors=False, command_timeout=.5, idle_timeout=.1,
                             connect_timeout=.5)

    def fixtures(self, overrides=None):
        fixtures = {'show version': VERSION, PAGING: ReplayReply(()),
                    'show ip arp': ARP_HEADER + ARP_ROW, 'show later': 'synthetic observation\n'}
        fixtures.update(overrides or {})
        return fixtures

    def session(self, overrides=None, config=None):
        config = config or self.config
        return ReplaySession(self.fixtures(overrides), settle_time=.005,
                             command_timeout=config.command_timeout, idle_timeout=config.idle_timeout,
                             connect_timeout=config.connect_timeout, max_bytes=config.max_bytes,
                             max_pages=config.max_pages)

    def collector(self, session, config=None):
        self.case += 1
        collector = Collector(config or self.config, self.root / f'run-{self.case}', lambda _: session)
        self.addCleanup(collector.close)
        return collector

    async def run_case(self, overrides=None, *, config=None, plan=OBSERVATIONS, preparation=None):
        session = self.session(overrides, config)
        collector = self.collector(session, config)
        with ExitStack() as stack:
            if plan is not None:
                stack.enter_context(patch('atlas_collector.engine.resolve_plan', return_value=plan))
            if preparation is not None:
                stack.enter_context(patch('atlas_collector.engine.resolve_preparation', return_value=preparation))
            report = await collector.run()
        return collector, session, report

    @staticmethod
    def prep(report):
        return next(c for c in report['devices'][0]['commands'] if c['key'] == 'session_paging')

    async def test_empty_and_whitespace_setup_succeeds_without_observation_parser(self):
        for body in (ReplayReply(()), ' \t\r\n \r\n'):
            with self.subTest(body=body):
                collector, session, report = await self.run_case({PAGING: body})
                self.assertEqual(session.executed, ['show version', PAGING, 'show ip arp', 'show later'])
                # This deliberately restricted fixture has no interface input.
                # Setup succeeds; the new required model dependency is blocked.
                self.assertEqual(report['snapshot']['status'], 'partial')
                self.assertIn('derived_interface_model_blocked', report['devices'][0]['reasons'])
                model = next(f for f in report['devices'][0]['derivations']['features']
                             if f['key'] == 'interface_model')
                self.assertEqual(model['dependencies'][0]['state'], 'unavailable')
                prep = self.prep(report)
                self.assertEqual((prep['phase'], prep['status'], prep['applied'], prep['continuation']),
                                 ('session_preparation', 'success', True, 'observations'))
                self.assertTrue(prep['bounded_pager'])
                self.assertEqual(prep['attempts'][0]['text'].strip(), '')
                self.assertEqual(set(report['devices'][0]['facts']), {'arp', 'vrf_route_plan'})
                plan = report['devices'][0]['facts']['vrf_route_plan']
                self.assertEqual(plan['status'], 'disabled')
                self.assertEqual(plan['planned_count'], 0)
                self.assertNotIn('parse_unknown', json.dumps(prep))
                attempt = prep['attempts'][0]
                raw = (collector.output / attempt['raw_path']).read_bytes()
                self.assertEqual(raw, base64.b64decode(attempt['raw_b64']))
                self.assertEqual(digest(raw), attempt['sha256'])
                self.assertEqual(raw[:len(PAGING) + 2], PAGING.encode() + b'\r\n')
                self.assertTrue(raw.endswith(b'\r\nATLAS#'))
                self.assertTrue(collector.evidence.verify()['ok'])
                self.assertTrue(session.channel._closed)

    async def test_unqualified_identity_never_sends_session_settings(self):
        for version in ('unknown device', 'Cisco IOS XR Software, Version 6.7.2',
                        'Cisco Nexus\nNXOS: version 9.3(8)',
                        'Cisco IOS XE Software, Version 18.1.1'):
            with self.subTest(version=version):
                _, session, report = await self.run_case({'show version': version}, plan=None)
                self.assertEqual(session.executed, ['show version'])
                self.assertEqual(report['devices'][0]['outcome'], 'unsupported')
                self.assertFalse(any(c.get('phase') == 'session_preparation'
                                     for c in report['devices'][0]['commands']))

    async def test_unsupported_or_denied_setup_keeps_bounded_pager_and_visible_partial(self):
        for body, status in (("% Invalid input detected at '^' marker.\n", 'unsupported'),
                             ('% Authorization failed.\n', 'denied')):
            with self.subTest(status=status):
                collector, session, report = await self.run_case({
                    PAGING: body, 'show ip arp': (ARP_HEADER + '--More--', '\r\n' + ARP_ROW)})
                prep = self.prep(report)
                self.assertEqual((prep['status'], prep['applied'], prep['continuation']),
                                 (status, False, 'bounded_pager'))
                self.assertEqual(report['snapshot']['status'], 'partial')
                self.assertIn('session_paging_' + status, report['devices'][0]['reasons'])
                self.assertEqual(session.executed, ['show version', PAGING, 'show ip arp', 'show later'])
                self.assertEqual(session.writes.count(b' '), 1)
                self.assertEqual(len(report['devices'][0]['facts']['arp']['rows']), 1)
                self.assertTrue(collector.evidence.verify()['ok'])

    async def test_nonempty_framed_setup_is_unconfirmed_and_preserves_actual_response(self):
        message = 'SYNTHETIC: session option not applied\n'
        _, session, report = await self.run_case({PAGING: message})
        prep = self.prep(report)
        self.assertEqual(prep['attempts'][0]['status'], 'success')  # Framing succeeded.
        self.assertEqual(prep['attempts'][0]['text'], message.strip())
        self.assertEqual((prep['status'], prep['applied'], prep['continuation']),
                         ('preparation_unexpected_output', False, 'bounded_pager'))
        self.assertIn('preparation_unexpected_output', report['devices'][0]['reasons'])
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertIn('show later', session.executed)
        self.assertNotIn('session_paging', report['devices'][0]['facts'])

    async def test_pager_limit_remains_after_success_and_unsupported_setup(self):
        config = replace(self.config, max_pages=0)
        for body in (ReplayReply(()), '% Invalid input detected.\n'):
            with self.subTest(body=body):
                _, session, report = await self.run_case({PAGING: body,
                    'show ip arp': (ARP_HEADER + '--More--', '\r\n' + ARP_ROW)}, config=config)
                arp = next(c for c in report['devices'][0]['commands'] if c['key'] == 'arp')
                self.assertEqual((arp['status'], arp['attempts'][0]['error']), ('limit', 'page_limit'))
                self.assertNotIn('show later', session.executed)
                self.assertNotIn(b' ', session.writes)
                self.assertEqual(report['snapshot']['status'], 'partial')

    async def test_unsafe_setup_stops_observations_and_preserves_partial_bytes(self):
        cases = (
            (ReplayReply((b'partial',), append_prompt=False), 'timeout', 'idle_deadline'),
            (ReplayReply((b'partial',), append_prompt=False, eof=True), 'disconnected', 'channel_eof'),
            (ReplayReply((b'--More--', b'\r\nrest')), 'limit', 'page_limit'),
            (b'x' * 512, 'limit', 'output_limit_truncated'),
            (b'first\x1b[2Achanged', 'desynchronized', 'unsupported_terminal_control'),
        )
        config = replace(self.config, max_pages=0, max_bytes=256)
        for body, status, error in cases:
            with self.subTest(status=status, error=error):
                collector, session, report = await self.run_case({PAGING: body}, config=config)
                prep = self.prep(report)
                self.assertEqual((prep['status'], prep['continuation']), (status, 'session_invalid'))
                self.assertEqual(prep['attempts'][0]['error'], error)
                self.assertGreater(prep['attempts'][0]['bytes'], 0)
                self.assertFalse(prep['applied'])
                self.assertEqual(session.executed, ['show version', PAGING])
                later = [c for c in report['devices'][0]['commands'] if c['key'] in ('arp', 'later')]
                self.assertEqual([c['status'] for c in later], ['skipped', 'skipped'])
                self.assertTrue(all(c['reason'] == 'session_invalid' for c in later))
                self.assertTrue(collector.evidence.verify()['ok'])
                self.assertTrue(session.channel._closed)

    async def test_both_plans_are_validated_before_session_settings(self):
        invalid = (CommandSpec('a', ('show a',), ('b',)), CommandSpec('b', ('show b',), ('a',)))
        _, session, report = await self.run_case(plan=invalid)
        self.assertEqual(session.executed, ['show version'])
        self.assertIn('dependency_cycle', report['devices'][0]['reasons'])
        for spec in (SessionPreparationSpec('session_paging', 'enable'),
                     SessionPreparationSpec('arp', PAGING)):
            with self.subTest(spec=spec):
                _, session, report = await self.run_case(preparation=(spec,))
                self.assertEqual(session.executed, ['show version'])
                self.assertEqual(report['devices'][0]['outcome'], 'unsupported')

    async def test_cancelled_preparation_keeps_raw_bytes_and_cannot_commit_success(self):
        session = self.session({PAGING: ReplayReply((b'prep-cancel',), append_prompt=False)})
        collector = self.collector(session)
        waiting = asyncio.Event()
        original_read = session.channel.read
        received = False
        async def observed_read(size=4096):
            nonlocal received
            if received:
                waiting.set()
            chunk = await original_read(size)
            if b'prep-cancel' in chunk:
                received = True
            return chunk
        session.channel.read = observed_read
        with patch('atlas_collector.engine.resolve_plan', return_value=OBSERVATIONS):
            task = asyncio.create_task(collector.run())
            async with asyncio.timeout(5):
                await waiting.wait()
                await collector.cancel()
                report = await task
        self.assertEqual(report['snapshot']['status'], 'cancelled')
        self.assertEqual(report['snapshot']['counts']['complete'], 0)
        self.assertEqual(session.executed, ['show version', PAGING])
        records = list(collector.output.rglob('session_paging-0.json'))
        self.assertEqual(len(records), 1)
        attempt = json.loads(records[0].read_text())
        self.assertEqual(attempt['status'], 'cancelled')
        self.assertIn(b'prep-cancel', (collector.output / attempt['raw_path']).read_bytes())
        self.assertTrue(session.channel._closed)

    async def test_source_change_after_preparation_is_fenced_after_raw_capture(self):
        session = self.session()
        collector = self.collector(session)
        original_execute = session.execute
        received = False
        async def changed_source(command):
            nonlocal received
            result = await original_execute(command)
            if command == PAGING:
                received = True
            return result
        session.execute = changed_source
        def identity():
            value = dict(collector.implementation)
            if received:
                value['sha256'] = '0' * 64
            return value
        with patch('atlas_collector.engine.resolve_plan', return_value=OBSERVATIONS), \
             patch('atlas_collector.engine.capture_implementation_identity', side_effect=identity):
            with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                await collector.run()
        self.assertEqual(session.executed, ['show version', PAGING])
        records = list(collector.output.rglob('session_paging-0.json'))
        self.assertEqual(len(records), 1)
        attempt = json.loads(records[0].read_text())
        self.assertEqual(attempt['status'], 'success')
        self.assertEqual((collector.output / attempt['raw_path']).read_bytes(),
                         PAGING.encode() + b'\r\n\r\nATLAS#')
        self.assertFalse((collector.output / 'manifest.json').exists())
        self.assertEqual(collector.state.snapshot(collector.snapshot_id)['status'], 'cancelled')

    async def test_completed_resume_does_not_repeat_session_preparation(self):
        collector, session, report = await self.run_case()
        self.assertEqual(report['snapshot']['status'], 'partial')
        self.assertIn('derived_interface_model_blocked', report['devices'][0]['reasons'])
        collector.close()
        def forbidden(_):
            self.fail('completed resume opened a new session')
        resumed = Collector(self.config, collector.output, forbidden)
        self.addCleanup(resumed.close)
        result = await resumed.run()
        self.assertEqual(result['snapshot']['status'], 'partial')
        self.assertEqual(result['devices'][0]['derivations'], report['devices'][0]['derivations'])
        self.assertEqual(session.executed.count(PAGING), 1)
        self.assertTrue(resumed.evidence.verify()['ok'])


if __name__ == '__main__':
    unittest.main()
