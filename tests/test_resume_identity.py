"""Snapshot compatibility must be established before network or output writes."""
from __future__ import annotations

import asyncio
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.build_identity import (capture_implementation_identity,
    snapshot_binding, validate_implementation_identity)
from atlas_collector.cli import main
from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError, CommandSpec
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore
from atlas_collector.inspector import write_inspector
from atlas_collector.scope import Scope
from atlas_collector.transport import ReplaySession


def make_source(root: Path):
    root.mkdir(parents=True)
    (root / '__init__.py').write_bytes(b'VERSION = "example"\n')
    (root / 'profiles.py').write_bytes(b'COMMANDS = ("show version",)\n')
    (root / 'parsers.py').write_bytes(b'def parse(text): return text\n')


def file_snapshot(root: Path):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


class SourceIdentityTests(unittest.TestCase):
    def test_identity_is_deterministic_and_independent_of_absolute_location(self):
        with tempfile.TemporaryDirectory() as temporary:
            a, b = Path(temporary) / 'a', Path(temporary) / 'b'
            make_source(a)
            make_source(b)
            self.assertEqual(capture_implementation_identity(a), capture_implementation_identity(b))
            value = capture_implementation_identity(a)
            self.assertEqual(validate_implementation_identity(value), value)
            self.assertEqual([v['path'] for v in value['files']],
                             sorted(v['path'] for v in value['files']))

    def test_new_data_and_changed_parser_affect_identity_but_bytecode_does_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'package'
            make_source(root)
            before = capture_implementation_identity(root)
            (root / '__pycache__').mkdir()
            (root / '__pycache__' / 'parsers.cpython-311.pyc').write_bytes(b'generated')
            self.assertEqual(capture_implementation_identity(root), before)
            (root / 'profile.json').write_text('{"vendor":"example"}')
            added = capture_implementation_identity(root)
            self.assertNotEqual(added['sha256'], before['sha256'])
            (root / 'parsers.py').write_bytes(b'def parse(text): return text.splitlines()\n')
            self.assertNotEqual(capture_implementation_identity(root)['sha256'], added['sha256'])

    def test_modified_digest_record_or_duplicate_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'package'
            make_source(root)
            original = capture_implementation_identity(root)
            candidates = []
            changed = deepcopy(original); changed['sha256'] = '0' * 64; candidates.append(changed)
            changed = deepcopy(original); changed['files'][0]['sha256'] = '1' * 64; candidates.append(changed)
            changed = deepcopy(original); changed['files'].append(changed['files'][0]); candidates.append(changed)
            changed = deepcopy(original); changed['files'][0]['path'] = '../escape.py'; candidates.append(changed)
            for value in candidates:
                with self.subTest(value=value), self.assertRaises(CollectionError):
                    validate_implementation_identity(value)


class ResumeIdentityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / 'package'
        make_source(self.source)
        self.output = self.root / 'run'
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)), concurrency=1)
        # Stable independent package fixture avoids relying on repository edits
        # or the implementation's expected digest as a canned test answer.
        self.capture = patch('atlas_collector.engine.capture_implementation_identity',
                             side_effect=lambda: capture_implementation_identity(self.source))
        self.capture.start()
        self.addCleanup(self.capture.stop)
        self.connections = []

    def factory(self, address):
        self.connections.append(address)
        return ReplaySession({'show version': 'Unqualified example OS\n'}, settle_time=.005)

    def collector(self):
        return Collector(self.config, self.output, self.factory)

    def save_pending(self):
        collector = self.collector()
        sid = collector.snapshot_id
        collector.close()
        return sid

    def metadata(self):
        return json.loads((self.output / 'run.json').read_text())

    def replace_metadata(self, value):
        (self.output / 'run.json').write_text(json.dumps(value))

    def assert_preflight_rejects(self, reason):
        before = file_snapshot(self.output)
        with patch('atlas_collector.engine.StateStore') as queue, patch('atlas_collector.engine.EvidenceStore') as evidence:
            with self.assertRaisesRegex(CollectionError, reason):
                self.collector()
            queue.assert_not_called()
            evidence.assert_not_called()
        self.assertEqual(file_snapshot(self.output), before)
        self.assertEqual(self.connections, [])

    async def test_unchanged_pending_run_resumes_and_seals_identity(self):
        sid = self.save_pending()
        collector = self.collector()
        try:
            report = await collector.run()
            self.assertEqual(report['snapshot']['id'], sid)
            self.assertEqual(self.connections, ['192.0.2.1'])
            self.assertEqual(report['implementation'], self.metadata()['implementation'])
            self.assertEqual(report['snapshot']['config_hash'], self.config.digest)
            self.assertEqual(report['snapshot']['binding_sha256'], self.metadata()['binding_sha256'])
            manifest = json.loads((self.output / 'manifest.json').read_text())
            self.assertEqual(manifest['implementation_sha256'], report['implementation']['sha256'])
            self.assertTrue(any(record['path'] == 'run.json' for record in manifest['files']))
            self.assertTrue(collector.evidence.verify()['ok'])
        finally:
            collector.close()

    async def test_unchanged_completed_run_opens_no_more_sessions(self):
        first = self.collector()
        try:
            original = await first.run()
        finally:
            first.close()
        second = self.collector()
        try:
            resumed = await second.run()
            self.assertEqual(resumed['snapshot']['counts'], original['snapshot']['counts'])
            self.assertEqual(self.connections, ['192.0.2.1'])
        finally:
            second.close()

    async def test_changed_parser_is_rejected_before_any_writer(self):
        self.save_pending()
        (self.source / 'parsers.py').write_text('def parse(text): return []\n')
        self.assert_preflight_rejects('resume_implementation_mismatch_use_new_directory')

    async def test_legacy_run_without_identity_requires_new_directory(self):
        self.save_pending()
        saved = self.metadata()
        saved.pop('implementation')
        saved.pop('binding_sha256')
        saved.pop('schema_version')
        self.replace_metadata(saved)
        self.assert_preflight_rejects('resume_implementation_identity_missing_use_new_directory')

    async def test_missing_run_metadata_does_not_create_a_new_snapshot(self):
        self.save_pending()
        (self.output / 'run.json').unlink()
        self.assert_preflight_rejects('resume_metadata_missing_use_new_directory')

    async def test_invalid_identity_digest_is_rejected_before_writers(self):
        self.save_pending()
        saved = self.metadata()
        saved['implementation']['sha256'] = '0' * 64
        self.replace_metadata(saved)
        self.assert_preflight_rejects('resume_implementation_identity_invalid_use_new_directory')

    async def test_changed_file_manifest_with_original_digest_is_rejected(self):
        self.save_pending()
        saved = self.metadata()
        saved['implementation']['files'][0]['bytes'] += 1
        self.replace_metadata(saved)
        self.assert_preflight_rejects('resume_implementation_identity_invalid_use_new_directory')

    async def test_missing_binding_digest_is_rejected_before_writers(self):
        self.save_pending()
        saved = self.metadata()
        saved.pop('binding_sha256')
        self.replace_metadata(saved)
        self.assert_preflight_rejects('resume_binding_identity_invalid_use_new_directory')

    async def test_replacing_saved_identity_cannot_override_queue_binding(self):
        self.save_pending()
        (self.source / 'profiles.py').write_text('COMMANDS = ("show version", "show interfaces")\n')
        saved = self.metadata()
        saved['implementation'] = capture_implementation_identity(self.source)
        saved['binding_sha256'] = snapshot_binding(self.config.digest, saved['implementation']['sha256'])
        self.replace_metadata(saved)
        self.assert_preflight_rejects('resume_state_binding_mismatch_use_new_directory')

    async def test_pending_wal_resume_validation_does_not_touch_output_files(self):
        first = self.collector()
        try:
            # Keep the original connection open so snapshot metadata remains in WAL.
            before = file_snapshot(self.output)
            saved = self.metadata()
            saved['implementation']['sha256'] = '0' * 64
            self.replace_metadata(saved)
            self.assert_preflight_rejects('resume_implementation_identity_invalid_use_new_directory')
            self.assertEqual(file_snapshot(self.output)['state.sqlite3'], before['state.sqlite3'])
        finally:
            first.close()

    async def test_replaced_identity_is_rejected_against_pending_wal_without_writes(self):
        first = self.collector()
        try:
            # Current state exists only in a live WAL; validation must inspect
            # that state without creating/changing the original sidecar files.
            (self.source / 'profiles.py').write_text('CHANGED = True\n')
            saved = self.metadata()
            saved['implementation'] = capture_implementation_identity(self.source)
            saved['binding_sha256'] = snapshot_binding(self.config.digest, saved['implementation']['sha256'])
            self.replace_metadata(saved)
            self.assert_preflight_rejects('resume_state_binding_mismatch_use_new_directory')
        finally:
            first.close()

    async def test_unchanged_resume_reads_live_wal_without_changing_its_binding(self):
        first = self.collector()
        try:
            second = self.collector()
            try:
                self.assertEqual(second.snapshot_id, first.snapshot_id)
                self.assertEqual(second.binding_sha256, first.binding_sha256)
            finally:
                second.close()
        finally:
            first.close()

    async def test_source_changed_between_constructor_and_run_does_not_enqueue(self):
        collector = self.collector()
        try:
            before = file_snapshot(self.output)
            (self.source / 'profiles.py').write_text('CHANGED = True\n')
            with self.assertRaisesRegex(CollectionError, 'implementation_changed_before_run_use_new_directory'):
                await collector.run()
            self.assertEqual(file_snapshot(self.output), before)
            self.assertEqual(self.connections, [])
            self.assertEqual(collector.state.tasks(collector.snapshot_id), [])
        finally:
            collector.close()

    async def test_missing_or_modified_frozen_identity_is_rejected(self):
        collector = self.collector()
        try:
            await collector.run()
        finally:
            collector.close()
        self.connections.clear()
        path = self.output / 'manifest.json'
        original = json.loads(path.read_text())
        for change in ('missing', 'different'):
            value = deepcopy(original)
            if change == 'missing':
                value.pop('implementation_sha256')
            else:
                value['implementation_sha256'] = '0' * 64
            path.write_text(json.dumps(value))
            self.assert_preflight_rejects('resume_manifest_identity_invalid_use_new_directory')

    async def test_deleted_frozen_manifest_is_not_silently_regenerated(self):
        collector = self.collector()
        try:
            await collector.run()
        finally:
            collector.close()
        self.connections.clear()
        (self.output / 'manifest.json').unlink()
        self.assert_preflight_rejects('resume_manifest_missing_use_new_directory')

    def assert_no_accepted_changed_result(self, collector):
        counts = collector.state.snapshot(collector.snapshot_id)['counts']
        self.assertEqual(counts['complete'] + counts['partial'] + counts['unsupported'], 0)
        self.assertTrue(all(task['artifact'] is None for task in collector.state.tasks(collector.snapshot_id)))
        self.assertTrue(any(self.output.rglob('*.bin')), 'raw command bytes must survive rejection')
        self.assertFalse((self.output / 'report.json').exists())
        self.assertFalse((self.output / 'manifest.json').exists())

    async def test_active_source_change_preserves_bytes_but_stops_acceptance_and_next_device(self):
        self.config = replace(self.config, seeds=('192.0.2.1', '192.0.2.2'))
        collector = self.collector()
        original_factory = collector.session_factory
        def factory(address):
            session = original_factory(address)
            execute = session.execute
            async def changing_execute(command):
                result = await execute(command)
                (self.source / 'parsers.py').write_text('NEW_PARSER_MARKER = True\n')
                return result
            session.execute = changing_execute
            return session
        collector.session_factory = factory
        try:
            with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                await collector.run()
            self.assert_no_accepted_changed_result(collector)
            self.assertEqual(self.connections, ['192.0.2.1'])
            self.assertEqual(collector.state.snapshot(collector.snapshot_id)['status'], 'cancelled')
        finally:
            collector.close()

    async def test_source_change_inside_parser_is_rejected_before_artifact_acceptance(self):
        collector = self.collector()
        collector.session_factory = lambda address: ReplaySession({
            'show version': 'Cisco IOS XE Software, Version 17.15.4\n',
            'show ip arp': 'synthetic feature body\n'}, settle_time=.005)
        plan = (CommandSpec('arp', ('show ip arp',), ('identity',), 'arp'),)
        def changed_parser(key, text):
            (self.source / 'parsers.py').write_text('NEW_PARSER_MARKER = True\n')
            return {'recognized': True, 'unparsed_count': 0, 'rows': [{'new_parser_marker': True}]}
        try:
            with patch('atlas_collector.engine.resolve_plan', return_value=plan), \
                 patch('atlas_collector.engine.parse', side_effect=changed_parser):
                with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                    await collector.run()
            self.assert_no_accepted_changed_result(collector)
        finally:
            collector.close()

    async def test_source_change_after_artifact_write_cannot_commit_the_result(self):
        collector = self.collector()
        original = collector.evidence.device
        def changed_after_write(lease, result):
            path = original(lease, result)
            (self.source / 'profiles.py').write_text('CHANGED_AFTER_WRITE = True\n')
            return path
        try:
            with patch.object(collector.evidence, 'device', side_effect=changed_after_write):
                with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                    await collector.run()
            self.assert_no_accepted_changed_result(collector)
            self.assertTrue(list(self.output.rglob('device-*.json')), 'unaccepted attempt artifact stays available')
        finally:
            collector.close()

    async def test_active_metadata_change_cannot_be_accepted_or_resealed(self):
        collector = self.collector()
        original_factory = collector.session_factory
        def factory(address):
            session = original_factory(address)
            execute = session.execute
            async def changing_execute(command):
                result = await execute(command)
                saved = self.metadata()
                saved['config_hash'] = '0' * 64
                self.replace_metadata(saved)
                return result
            session.execute = changing_execute
            return session
        collector.session_factory = factory
        try:
            with self.assertRaisesRegex(CollectionError, 'run_metadata_changed_during_collection'):
                await collector.run()
            self.assert_no_accepted_changed_result(collector)
            self.assertEqual(self.metadata()['config_hash'], '0' * 64,
                             'collector must not silently repair substituted metadata')
        finally:
            collector.close()

    async def test_source_change_while_building_report_prevents_publication(self):
        collector = self.collector()
        original = collector.evidence.build_report
        def changed_report(*args, **kwargs):
            report = original(*args, **kwargs)
            (self.source / 'profiles.py').write_text('CHANGED_BEFORE_SEAL = True\n')
            return report
        try:
            with patch.object(collector.evidence, 'build_report', side_effect=changed_report):
                with self.assertRaisesRegex(CollectionError, 'implementation_changed_during_collection'):
                    await collector.run()
            self.assertFalse((self.output / 'report.json').exists())
            self.assertFalse((self.output / 'manifest.json').exists())
        finally:
            collector.close()

    async def test_metadata_change_while_building_report_prevents_publication(self):
        collector = self.collector()
        original = collector.evidence.build_report
        def changed_report(*args, **kwargs):
            report = original(*args, **kwargs)
            saved = self.metadata()
            saved['config_hash'] = '0' * 64
            self.replace_metadata(saved)
            return report
        try:
            with patch.object(collector.evidence, 'build_report', side_effect=changed_report):
                with self.assertRaisesRegex(CollectionError, 'run_metadata_changed_during_collection'):
                    await collector.run()
            self.assertFalse((self.output / 'report.json').exists())
            self.assertFalse((self.output / 'manifest.json').exists())
        finally:
            collector.close()

    async def test_legacy_verify_and_inspect_do_not_require_current_source_identity(self):
        self.output.mkdir()
        legacy = {'snapshot_id': '1' * 32, 'config_hash': self.config.digest, 'mode': 'replay'}
        self.replace_metadata(legacy)
        report = {'schema_version': 1, 'mode': 'replay',
                  'snapshot': {'id': legacy['snapshot_id'], 'status': 'partial', 'counts': {}},
                  'devices': [], 'events': []}
        EvidenceStore(self.output).seal(report)
        write_inspector(self.output, report)
        with patch('atlas_collector.engine.capture_implementation_identity', side_effect=AssertionError('must not inspect current build')):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(['verify', '--output', str(self.output)]), 0)
            with patch('atlas_collector.cli.serve') as viewer:
                self.assertEqual(main(['inspect', '--output', str(self.output), '--port', '0']), 0)
                viewer.assert_called_once_with(self.output.resolve(), 0)
        self.assertEqual(self.connections, [])


if __name__ == '__main__':
    unittest.main()
