from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.cli import main
from atlas_collector.contracts import CollectionError
from atlas_collector.evidence import EvidenceStore
from atlas_collector.explain import compact_derivations, explain_snapshot
from derivation_support import SID, ADDRESS, ATTEMPT, add_observation, make_device


class ExplanationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        device = make_device()
        device.update(snapshot_id=SID, address=ADDRESS, attempt=ATTEMPT, depth=0)
        add_observation(device, 'interfaces', 'show interfaces', 'interfaces',
                        [{'interface': 'Gi1/0/1', 'source_lines': {'start': 1, 'end': 1}}],
                        text='Authored interface output\n')
        self.report = {'schema_version': 1, 'mode': 'synthetic-replay-iosxe',
                       'snapshot': {'id': SID, 'status': 'complete'},
                       'devices': [device], 'events': []}
        self.write_snapshot()

    def write_snapshot(self):
        records = []
        for device in self.report['devices']:
            for command in device.get('commands', []):
                for attempt in command.get('attempts', []):
                    body = attempt['text'].encode()
                    path = self.root / attempt['raw_path']
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(body)
                    records.append({'path': attempt['raw_path'], 'bytes': len(body),
                                    'sha256': hashlib.sha256(body).hexdigest()})
        body = json.dumps(self.report).encode()
        (self.root / 'report.json').write_bytes(body)
        records.append({'path': 'report.json', 'bytes': len(body),
                        'sha256': hashlib.sha256(body).hexdigest()})
        manifest = {'schema_version': 1, 'snapshot_id': SID,
                    'status': self.report['snapshot']['status'], 'mode': self.report['mode'], 'files': records}
        (self.root / 'manifest.json').write_text(json.dumps(manifest))

    def update_report_record(self):
        body = json.dumps(self.report).encode()
        (self.root / 'report.json').write_bytes(body)
        path = self.root / 'manifest.json'
        manifest = json.loads(path.read_text())
        manifest['files'] = [entry for entry in manifest['files'] if entry['path'] != 'report.json']
        manifest['files'].append({'path': 'report.json', 'bytes': len(body),
                                  'sha256': hashlib.sha256(body).hexdigest()})
        path.write_text(json.dumps(manifest))

    def test_saved_decisions_and_capture_links_are_verified_without_network(self):
        with patch('socket.socket', side_effect=AssertionError('No network permitted')):
            result = explain_snapshot(self.root, address=ADDRESS)
        self.assertTrue(result['integrity']['ok'])
        self.assertEqual(result['integrity']['report_capture_references_verified'], 2)
        self.assertFalse(result['integrity']['manifest_signed'])
        self.assertEqual(result['scope']['network_connections_opened'], 0)
        self.assertFalse(result['scope']['parsers_rerun'])
        self.assertEqual(result['publication']['downstream_model_ingestion'], 'not_implemented')
        stages = result['devices'][0]['stages']
        self.assertEqual([stage['phase'] for stage in stages], ['identification', 'observation'])
        self.assertEqual(stages[1]['observation_summary']['row_count'], 1)
        self.assertNotIn('text', stages[1]['attempts'][0])
        self.assertNotIn('raw_b64', stages[1]['attempts'][0])

    def test_historical_result_does_not_gain_new_derived_models(self):
        result = explain_snapshot(self.root)
        self.assertEqual(result['devices'][0]['derivations']['status'], 'not_recorded')
        self.assertEqual(result['devices'][0]['derivations']['features'], [])

    def test_stored_model_preview_preserves_omission_and_original(self):
        value = {'schema_version': 1, 'features': [{'key': 'interface_model', 'status': 'partial',
                    'rows': [{'interface': f'Gi1/0/{i}', 'sources': {'example': i}} for i in range(120)],
                    'candidates': [{'row_index': i} for i in range(110)]}]}
        before = deepcopy(value)
        copied = compact_derivations(value)
        model = copied['features'][0]
        self.assertEqual((len(model['rows']), model['preview_rows_omitted']), (100, 20))
        self.assertEqual((len(model['candidates']), model['preview_candidates_omitted']), (100, 10))
        model['rows'][0]['sources']['example'] = 'changed'
        self.assertEqual(value, before)

    def test_cli_returns_json_and_does_not_change_snapshot_files(self):
        before = {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        output = StringIO()
        with redirect_stdout(output):
            code = main(['explain', '--output', str(self.root), '--address', ADDRESS])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())['devices'][0]['address'], ADDRESS)
        self.assertEqual(before, {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_partial_snapshot_explanation_success_is_verification_not_collection(self):
        self.report['snapshot']['status'] = 'partial'
        self.report['devices'][0]['outcome'] = 'partial'
        self.write_snapshot()
        result = explain_snapshot(self.root)
        self.assertEqual(result['snapshot']['status'], 'partial')
        self.assertTrue(result['integrity']['ok'])

    def test_unknown_address_is_not_silently_replaced(self):
        with self.assertRaisesRegex(CollectionError, 'explanation_device_not_found'):
            explain_snapshot(self.root, address='192.0.2.99')

    def test_duplicate_address_is_ambiguous(self):
        self.report['devices'].append(deepcopy(self.report['devices'][0]))
        self.update_report_record()
        with self.assertRaisesRegex(CollectionError, 'explanation_device_ambiguous'):
            explain_snapshot(self.root, address=ADDRESS)

    def test_missing_snapshot_does_not_create_directory(self):
        missing = self.root / 'never-created'
        with self.assertRaisesRegex(CollectionError, 'explanation_snapshot_missing'):
            explain_snapshot(missing)
        self.assertFalse(missing.exists())

    def test_changed_report_is_refused_before_projection(self):
        (self.root / 'report.json').write_text('{"tampered": true}')
        with self.assertRaisesRegex(CollectionError, 'explanation_report_identity_mismatch'):
            explain_snapshot(self.root)

    def test_unmanifested_report_is_refused(self):
        path = self.root / 'manifest.json'
        manifest = json.loads(path.read_text())
        manifest['files'] = [entry for entry in manifest['files'] if entry['path'] != 'report.json']
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(CollectionError, 'explanation_report_not_manifested'):
            explain_snapshot(self.root)

    def test_broken_raw_bytes_are_refused(self):
        raw = self.root / self.report['devices'][0]['commands'][1]['attempts'][0]['raw_path']
        raw.write_bytes(b'changed')
        with self.assertRaisesRegex(CollectionError, 'explanation_evidence_verification_failed'):
            explain_snapshot(self.root)

    def test_manifest_does_not_cover_unlisted_report_capture(self):
        self.report['devices'][0]['commands'][1]['attempts'][0]['raw_path'] = 'not-in-manifest.bin'
        self.update_report_record()
        with self.assertRaisesRegex(CollectionError, 'explanation_capture_not_manifested'):
            explain_snapshot(self.root)

    def test_capture_metadata_must_match_verified_file(self):
        self.report['devices'][0]['commands'][1]['attempts'][0]['sha256'] = '0' * 64
        self.update_report_record()
        with self.assertRaisesRegex(CollectionError, 'explanation_capture_identity_mismatch'):
            explain_snapshot(self.root)

    def test_capture_cannot_move_to_another_device_or_ordinal(self):
        self.report['devices'][0]['commands'][1]['attempts'][0]['address'] = '192.0.2.99'
        self.update_report_record()
        with self.assertRaisesRegex(CollectionError, 'explanation_capture_context_mismatch'):
            explain_snapshot(self.root)

    def test_snapshot_status_and_mode_must_agree(self):
        path = self.root / 'manifest.json'
        manifest = json.loads(path.read_text())
        manifest['status'] = 'partial'
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(CollectionError, 'explanation_snapshot_identity_mismatch'):
            explain_snapshot(self.root)

    def test_change_during_verification_does_not_mix_generations(self):
        actual = EvidenceStore.verify
        def changed(store):
            verified = actual(store)
            (self.root / 'report.json').write_text('{}')
            return verified
        with patch.object(EvidenceStore, 'verify', changed):
            with self.assertRaisesRegex(CollectionError, 'explanation_input_changed_during_verification'):
                explain_snapshot(self.root)

    def test_input_budget_is_checked_before_full_verification(self):
        with patch('atlas_collector.explain.MAX_REPORT_BYTES', 32):
            with patch.object(EvidenceStore, 'verify', side_effect=AssertionError('Must refuse first')):
                with self.assertRaisesRegex(CollectionError, 'explanation_input_budget_exceeded'):
                    explain_snapshot(self.root)

    def test_cli_reports_integrity_failure(self):
        (self.root / 'report.json').write_text('{}')
        error = StringIO()
        with redirect_stderr(error):
            code = main(['explain', '--output', str(self.root)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(error.getvalue())['error'], 'explanation_report_identity_mismatch')


if __name__ == '__main__':
    unittest.main()
