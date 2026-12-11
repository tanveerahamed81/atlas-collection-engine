"""Crash/recovery and refusal cases at the public collector/evidence boundary."""
from __future__ import annotations

from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from atlas_collector.config import Config
from atlas_collector.contracts import CollectionError
from atlas_collector.engine import Collector
from atlas_collector.evidence import EvidenceStore, atomic_write, json_bytes
from atlas_collector.finalization import inspect_finalization
from atlas_collector.scope import Scope
from test_core_adversarial import FakeSession


def files(root):
    result = {}
    for path in root.rglob('*'):
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            result[path.relative_to(root).as_posix()] = path.read_bytes()
        elif stat.S_ISLNK(mode):
            result[path.relative_to(root).as_posix()] = ('link', os.readlink(path))
        elif not stat.S_ISDIR(mode):
            result[path.relative_to(root).as_posix()] = ('special', mode)
    return result


class FinalizationRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        # Collector canonicalizes its output path. Match that identity before
        # path-specific mocks, including Windows short-name temporary paths.
        self.root = Path(self.temporary.name).resolve() / 'run'
        self.config = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)), concurrency=1)
        self.connections = []

    def factory(self, address):
        self.connections.append(address)
        return FakeSession()

    async def initial(self, crash=None):
        def interrupted_write(path, data, **kwargs):
            atomic_write(path, data, **kwargs)
            checkpoint = 'staged-report' if path.parent.name == 'finalization' else path.name
            if checkpoint == crash:
                raise OSError('authored crash after durable ' + checkpoint)
        collector = Collector(self.config, self.root, self.factory)
        try:
            with patch('atlas_collector.finalization.atomic_write', side_effect=interrupted_write):
                if crash:
                    with self.assertRaisesRegex(OSError, 'authored crash'):
                        await collector.run()
                else:
                    await collector.run()
        finally:
            collector.close()
        return json.loads(next((self.root / 'finalization').glob('report-*.json')).read_bytes())

    async def resume(self):
        collector = Collector(self.config, self.root, self.factory)
        try:
            return await collector.run()
        finally:
            collector.close()

    def refused_without_writes(self, reason=None):
        before = files(self.root)
        count = len(self.connections)
        with patch('atlas_collector.engine.StateStore') as writer, patch('atlas_collector.engine.EvidenceStore') as store:
            with self.assertRaisesRegex(CollectionError, reason or 'seal_|resume_'):
                Collector(self.config, self.root, self.factory)
            writer.assert_not_called()
            store.assert_not_called()
        self.assertEqual(files(self.root), before)
        self.assertEqual(len(self.connections), count)

    async def assert_recovers(self, checkpoint):
        expected = await self.initial(checkpoint)
        before = files(self.root)
        count = len(self.connections)
        actual = await self.resume()
        self.assertEqual(actual, expected)
        self.assertEqual(len(self.connections), count)
        self.assertTrue(inspect_finalization(self.root)['complete'])
        self.assertTrue(EvidenceStore(self.root).verify()['ok'])
        for path, data in before.items():
            if not path.startswith('state.sqlite3'):
                self.assertEqual(files(self.root)[path], data, path)
        frozen = files(self.root)
        self.assertEqual(await self.resume(), expected)
        self.assertEqual(len(self.connections), count)
        self.assertEqual(files(self.root), frozen)

    async def test_crash_after_staged_report_rebuilds_without_new_session(self):
        await self.assert_recovers('staged-report')

    async def test_crash_after_intent_recovers_exact_report_without_new_session(self):
        await self.assert_recovers('seal-intent.json')

    async def test_crash_after_report_recovers_manifest_without_replacing_report(self):
        await self.assert_recovers('report.json')

    async def test_crash_after_manifest_completes_without_replacing_either_file(self):
        await self.assert_recovers('manifest.json')

    async def test_crash_after_complete_recovers_only_missing_inspector(self):
        await self.assert_recovers('seal-complete.json')

    async def test_deleted_completed_manifest_remains_refused(self):
        await self.initial()
        (self.root / 'manifest.json').unlink()
        self.refused_without_writes('resume_manifest_missing')

    async def test_deleted_completed_report_is_refused(self):
        await self.initial()
        (self.root / 'report.json').unlink()
        self.refused_without_writes('resume_manifest_missing')

    async def test_legacy_sealed_snapshot_is_read_without_migration(self):
        expected = await self.initial()
        (self.root / 'seal-intent.json').unlink()
        (self.root / 'seal-complete.json').unlink()
        next((self.root / 'finalization').iterdir()).unlink()
        (self.root / 'finalization').rmdir()
        before = files(self.root)
        count = len(self.connections)
        self.assertEqual(await self.resume(), expected)
        self.assertEqual(len(self.connections), count)
        self.assertEqual(files(self.root), before)

    async def test_legacy_orphan_report_has_no_recovery_authority(self):
        await self.initial('report.json')
        (self.root / 'seal-intent.json').unlink()
        self.refused_without_writes('resume_manifest_missing')

    async def test_missing_staged_report_is_refused(self):
        await self.initial('seal-intent.json')
        next((self.root / 'finalization').iterdir()).unlink()
        self.refused_without_writes()

    async def test_corrupt_staged_report_is_refused(self):
        await self.initial('seal-intent.json')
        next((self.root / 'finalization').iterdir()).write_bytes(b'{}')
        self.refused_without_writes('seal_staged_report_mismatch')

    async def test_conflicting_report_cannot_be_replaced(self):
        await self.initial('seal-intent.json')
        (self.root / 'report.json').write_bytes(b'{"incumbent":"retain"}')
        self.refused_without_writes('seal_publication_conflict')

    async def test_conflicting_manifest_cannot_be_replaced(self):
        await self.initial('report.json')
        intended = json.loads((self.root / 'seal-intent.json').read_bytes())['manifest']
        intended['files'][0]['sha256'] = '0' * 64
        (self.root / 'manifest.json').write_bytes(json_bytes(intended))
        self.refused_without_writes('seal_publication_conflict')

    async def test_changed_raw_capture_is_refused_before_writer(self):
        await self.initial('report.json')
        next((self.root / 'artifacts').rglob('*.bin')).write_bytes(b'changed capture')
        self.refused_without_writes('seal_artifact_identity_mismatch')

    async def test_extra_artifact_cannot_be_silently_added_to_recovered_manifest(self):
        await self.initial('report.json')
        (self.root / 'artifacts/unlisted.bin').write_bytes(b'extra')
        self.refused_without_writes('seal_artifact_set_mismatch')

    async def test_changed_accepted_task_projection_is_refused(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute('UPDATE tasks SET depth=depth+1')
        self.refused_without_writes('seal_state_projection_mismatch')

    async def test_changed_accepted_artifact_mapping_is_refused(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute('UPDATE tasks SET artifact=NULL')
        self.refused_without_writes('seal_state_projection_mismatch')

    async def test_terminal_snapshot_with_queued_task_is_refused(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute("UPDATE tasks SET state='queued'")
        self.refused_without_writes('seal_state_not_terminal')

    async def test_running_snapshot_cannot_authorize_recovery(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute("UPDATE snapshots SET status='running'")
        self.refused_without_writes('seal_state_not_terminal')

    async def test_changed_event_projection_is_refused(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute("UPDATE events SET kind='changed' WHERE seq=1")
        self.refused_without_writes('seal_state_projection_mismatch')

    async def test_malformed_event_projection_is_a_closed_refusal(self):
        await self.initial('seal-intent.json')
        with closing(sqlite3.connect(self.root / 'state.sqlite3')) as connection, connection:
            connection.execute("UPDATE events SET detail='not json' WHERE seq=1")
        self.refused_without_writes('seal_state_projection_invalid')

    async def test_duplicate_manifest_entries_are_rejected(self):
        await self.initial('seal-intent.json')
        path = self.root / 'seal-intent.json'
        value = json.loads(path.read_bytes())
        value['manifest']['files'].append(deepcopy(value['manifest']['files'][0]))
        path.write_bytes(json_bytes(value))
        self.refused_without_writes('seal_duplicate_manifest_entry')

    async def test_noncanonical_stage_path_is_rejected(self):
        await self.initial('seal-intent.json')
        path = self.root / 'seal-intent.json'
        value = json.loads(path.read_bytes())
        value['staged_report'] = 'finalization/../report.json'
        path.write_bytes(json_bytes(value))
        self.refused_without_writes('seal_invalid_report_reference')

    async def test_wrong_mode_in_intent_cannot_select_another_context(self):
        await self.initial('seal-intent.json')
        path = self.root / 'seal-intent.json'
        value = json.loads(path.read_bytes())
        value['mode'] = 'live'
        path.write_bytes(json_bytes(value))
        self.refused_without_writes('seal_report_identity_mismatch')

    async def test_intent_duplicate_json_keys_are_rejected(self):
        await self.initial('seal-intent.json')
        path = self.root / 'seal-intent.json'
        path.write_bytes(path.read_bytes().replace(b'{', b'{"schema":"different",', 1))
        self.refused_without_writes('seal_duplicate_json_key')

    async def test_boolean_manifest_length_is_not_an_integer_count(self):
        await self.initial('seal-intent.json')
        path = self.root / 'seal-intent.json'
        value = json.loads(path.read_bytes())
        value['manifest']['files'][0]['bytes'] = True
        path.write_bytes(json_bytes(value))
        self.refused_without_writes('seal_invalid_manifest_entry')

    async def test_truncated_or_invalid_intent_is_rejected(self):
        await self.initial('seal-intent.json')
        (self.root / 'seal-intent.json').write_bytes(b'{')
        self.refused_without_writes('seal_invalid_json')

    async def test_oversized_intent_is_refused_without_reading_its_payload(self):
        await self.initial('seal-intent.json')
        with (self.root / 'seal-intent.json').open('r+b') as stream:
            stream.truncate(64 * 1024 * 1024 + 1)
        with patch('atlas_collector.engine.StateStore') as writer:
            with self.assertRaisesRegex(CollectionError, 'seal_file_type_or_size_invalid'):
                Collector(self.config, self.root, self.factory)
            writer.assert_not_called()

    async def test_unreadable_artifact_subtree_is_not_silently_omitted(self):
        await self.initial('report.json')
        scandir = os.scandir
        def denied(path):
            if Path(path).name == 'artifacts':
                raise PermissionError('authored subtree denial')
            return scandir(path)
        before = files(self.root)
        with patch('atlas_collector.finalization.os.scandir', side_effect=denied):
            with self.assertRaisesRegex(CollectionError, 'seal_artifact_tree_unreadable'):
                Collector(self.config, self.root, self.factory)
        self.assertEqual(files(self.root), before)

    async def test_unreadable_staging_directory_is_a_closed_refusal(self):
        await self.initial('seal-intent.json')
        iterdir = Path.iterdir
        def denied(path):
            if path.name == 'finalization':
                raise PermissionError('authored staging denial')
            return iterdir(path)
        with patch.object(Path, 'iterdir', denied):
            with self.assertRaisesRegex(CollectionError, 'seal_staging_unreadable'):
                Collector(self.config, self.root, self.factory)

    async def test_changed_completion_receipt_is_refused(self):
        await self.initial()
        (self.root / 'seal-complete.json').write_bytes(b'{}')
        self.refused_without_writes('seal_completion_mismatch')

    async def test_completion_without_intent_is_refused(self):
        await self.initial()
        (self.root / 'seal-intent.json').unlink()
        self.refused_without_writes('seal_completion_without_intent')

    async def test_nonregular_manifest_is_refused_before_opening_payload(self):
        await self.initial()
        # Portable assertion of the FIFO/special-file stat boundary. The
        # independent POSIX process review exercises a real FIFO as well.
        lstat = Path.lstat
        manifest = self.root / 'manifest.json'
        def special(path):
            if path == manifest:
                return SimpleNamespace(st_mode=stat.S_IFIFO, st_size=0)
            return lstat(path)
        before = files(self.root)
        with patch.object(Path, 'lstat', special), patch('atlas_collector.finalization.os.open',
                side_effect=AssertionError('Manifest payload must not be opened')) as opened:
            with self.assertRaisesRegex(CollectionError, 'resume_manifest_identity_invalid'):
                Collector(self.config, self.root, self.factory)
            opened.assert_not_called()
        self.assertEqual(files(self.root), before)


if __name__ == '__main__':
    unittest.main()
