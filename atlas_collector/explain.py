"""Explain persisted execution and derivation evidence without contacting devices.

The command verifies the saved manifest, then projects stored decisions. It does
not rerun current parsers on old captures or synthesize missing historical model
results. Verification is relative to an unsigned manifest, not authenticity.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from .contracts import CollectionError
from .evidence import EvidenceStore, safe_path
from .scope import canonical_address

MAX_REPORT_BYTES = 64_000_000
MAX_MANIFEST_BYTES = 64_000_000
MAX_DEVICES = 512
MAX_COMMANDS = 128
MAX_ATTEMPTS = 8
MAX_MODEL_ROWS = 100


def _bounded_bytes(path: Path, limit: int) -> bytes:
    with path.open('rb') as handle:
        value = handle.read(limit + 1)
    if len(value) > limit:
        raise CollectionError('explanation_input_budget_exceeded')
    return value


def _object(value):
    return value if type(value) is dict else {}


def _list(value):
    return value if type(value) is list else []


def compact_derivations(value: object, *, row_limit=MAX_MODEL_ROWS) -> dict:
    """Copy the stored model preview and declare every trimmed row/candidate list."""
    if type(row_limit) is not int or not 0 <= row_limit <= MAX_MODEL_ROWS:
        raise CollectionError('invalid_derivation_preview_limit')
    if type(value) is not dict:
        return {'schema_version': 1, 'status': 'not_recorded', 'features': [],
                'reason': 'No derived-model record exists in this saved device result.'}
    result = {key: deepcopy(item) for key, item in value.items() if key != 'features'}
    features = _list(value.get('features'))
    result['features'] = []
    result['preview_features_omitted'] = max(0, len(features) - 8)
    for raw in features[:8]:
        if type(raw) is not dict:
            continue
        feature = {}
        for key, item in raw.items():
            if raw.get('key') == 'local_addresses' and key == 'rows' and type(item) is list:
                # Address source references can be large. Apply one feature-wide
                # address budget before copying, as well as the interface budget.
                feature[key] = []
                remaining = row_limit
                total_addresses = sum(len(_list(_object(row).get('addresses'))) for row in item)
                for row in item[:row_limit]:
                    if type(row) is not dict:
                        feature[key].append(deepcopy(row))
                        continue
                    copied = {name: deepcopy(value) for name, value in row.items() if name != 'addresses'}
                    addresses = row.get('addresses')
                    if type(addresses) is list:
                        shown = min(remaining, len(addresses))
                        copied['addresses'] = deepcopy(addresses[:shown])
                        remaining -= shown
                        if shown < len(addresses):
                            copied['preview_addresses_total'] = len(addresses)
                            copied['preview_addresses_omitted'] = len(addresses) - shown
                    elif 'addresses' in row:
                        copied['addresses'] = deepcopy(addresses)
                    feature[key].append(copied)
                feature['preview_rows_total'] = len(item)
                feature['preview_rows_omitted'] = max(0, len(item) - row_limit)
                feature['preview_addresses_total'] = total_addresses
                feature['preview_addresses_omitted'] = total_addresses - (row_limit - remaining)
            elif key in ('rows', 'candidates') and type(item) is list:
                feature[key] = deepcopy(item[:row_limit])
                feature['preview_' + key + '_total'] = len(item)
                feature['preview_' + key + '_omitted'] = max(0, len(item) - row_limit)
            else:
                feature[key] = deepcopy(item)
        result['features'].append(feature)
    result['preview_notice'] = ('This is a bounded copy of saved derivations. The complete report.json '
                                'and accepted device document retain the original result.')
    return result


def compact_topology(value: object, *, row_limit=MAX_MODEL_ROWS) -> dict:
    """Copy saved relationships without inferring missing historical results."""
    if type(row_limit) is not int or not 0 <= row_limit <= MAX_MODEL_ROWS:
        raise CollectionError('invalid_topology_preview_limit')
    if type(value) is not dict:
        return {'schema': 'atlas-neighbor-projection-v1', 'status': 'not_recorded',
                'reason': 'No relationship projection exists in this saved snapshot.',
                'rows': [], 'links': [], 'dependencies': []}
    result = {}
    for key, item in value.items():
        if key in ('rows', 'links', 'dependencies', 'diagnostics', 'devices') and type(item) is list:
            result[key] = deepcopy(item[:row_limit])
            result['preview_' + key + '_total'] = len(item)
            result['preview_' + key + '_omitted'] = max(0, len(item) - row_limit)
        else:
            result[key] = deepcopy(item)
    for link in _list(result.get('links')):
        if type(link) is dict and type(link.get('observation_ids')) is list:
            ids = link['observation_ids']
            link['preview_observation_ids_total'] = len(ids)
            link['preview_observation_ids_omitted'] = max(0, len(ids) - row_limit)
            link['observation_ids'] = ids[:row_limit]
    result['preview_notice'] = (f'Stored relationship decisions, limited to {row_limit} entries per list. '
                                'The complete report.json retains every recorded decision. '
                                'Reciprocal observations do not certify a physical cable or live state.')
    return result


def _stage(record: object, facts: dict) -> dict:
    c = _object(record)
    key = c.get('key')
    phase = c.get('phase', 'identification' if key == 'identity' else 'observation')
    result = {name: deepcopy(c.get(name)) for name in ('key', 'status', 'reason', 'requires', 'evidence')
              if name in c}
    result['phase'] = phase
    attempts = _list(c.get('attempts'))
    result['attempts'] = [{name: deepcopy(a[name]) for name in
                          ('key', 'ordinal', 'command', 'requested_command', 'status', 'raw_path',
                           'sha256', 'bytes', 'snapshot_id', 'address', 'attempt') if name in a}
                         for a in map(_object, attempts[:MAX_ATTEMPTS])]
    result['attempts_omitted'] = max(0, len(attempts) - MAX_ATTEMPTS)
    if 'parse_diagnostics' in c:
        result['parse'] = {name: deepcopy(_object(c['parse_diagnostics']).get(name)) for name in
                           ('parser', 'attempt_index', 'recognized', 'unparsed_count')}
    fact = _object(facts.get(key)) if type(key) is str else {}
    if fact:
        result['observation_summary'] = {'recognized': fact.get('recognized'),
            'unparsed_count': fact.get('unparsed_count'), 'row_count': len(_list(fact.get('rows')))}
    if phase == 'session_preparation':
        result.update(applied=c.get('applied'), continuation=c.get('continuation'))
    if phase == 'planning':
        p = _object(c.get('planning'))
        result['planning'] = {name: deepcopy(p[name]) for name in
                              ('enabled', 'status', 'reason', 'planned_count', 'omitted_count',
                               'platform', 'platform_supported') if name in p}
    return result


def _verify_report_capture_references(devices: list, manifest_files: list, snapshot_id: str) -> int:
    """Require every reported capture to name the exact bytes already verified."""
    listed = {entry['path']: entry for entry in manifest_files}
    count = 0
    for device in devices:
        commands = device.get('commands', [])
        if type(commands) is not list:
            raise CollectionError('invalid_explanation_commands')
        for command in commands:
            if type(command) is not dict or type(command.get('attempts', [])) is not list:
                raise CollectionError('invalid_explanation_commands')
            for ordinal, capture in enumerate(command.get('attempts', [])):
                if type(capture) is not dict:
                    raise CollectionError('invalid_explanation_capture')
                entry = listed.get(capture.get('raw_path')) if type(capture.get('raw_path')) is str else None
                if entry is None:
                    raise CollectionError('explanation_capture_not_manifested')
                if (type(capture.get('bytes')) is not int or capture['bytes'] != entry.get('bytes')
                        or capture.get('sha256') != entry.get('sha256')):
                    raise CollectionError('explanation_capture_identity_mismatch')
                key, attempt = command.get('key'), device.get('attempt')
                if (type(key) is not str or re.fullmatch(r'[a-z][a-z0-9_-]{0,40}', key) is None
                        or type(attempt) is not int or not 1 <= attempt <= 5
                        or capture.get('key') != key or type(capture.get('ordinal')) is not int
                        or capture['ordinal'] != ordinal or capture.get('snapshot_id') != snapshot_id
                        or capture.get('snapshot_id') != device.get('snapshot_id')
                        or capture.get('address') != device.get('address')
                        or type(capture.get('attempt')) is not int or capture['attempt'] != attempt):
                    raise CollectionError('explanation_capture_context_mismatch')
                count += 1
    return count


def explain_snapshot(output: Path, *, address: str | None = None) -> dict:
    root = Path(output).resolve()
    if not root.is_dir():
        raise CollectionError('explanation_snapshot_missing')
    # Bound primary JSON before calling the existing full artifact verifier.
    manifest_bytes = _bounded_bytes(safe_path(root, 'manifest.json'), MAX_MANIFEST_BYTES)
    report_bytes = _bounded_bytes(safe_path(root, 'report.json'), MAX_REPORT_BYTES)
    manifest, report = json.loads(manifest_bytes), json.loads(report_bytes)
    if type(manifest) is not dict or type(report) is not dict:
        raise CollectionError('invalid_explanation_snapshot')
    files = _list(manifest.get('files'))
    report_entries = [entry for entry in files if type(entry) is dict and entry.get('path') == 'report.json']
    if len(report_entries) != 1:
        raise CollectionError('explanation_report_not_manifested')
    expected = report_entries[0]
    if (type(expected.get('bytes')) is not int or expected['bytes'] != len(report_bytes)
            or expected.get('sha256') != hashlib.sha256(report_bytes).hexdigest()):
        raise CollectionError('explanation_report_identity_mismatch')
    snapshot = _object(report.get('snapshot'))
    if (not snapshot.get('id') or manifest.get('snapshot_id') != snapshot.get('id')
            or manifest.get('status') != snapshot.get('status')
            or manifest.get('mode') != report.get('mode')):
        raise CollectionError('explanation_snapshot_identity_mismatch')
    integrity = EvidenceStore(root).verify()
    if not integrity['ok']:
        raise CollectionError('explanation_evidence_verification_failed')
    # Refuse a changed input during verification; do not combine two generations.
    if (_bounded_bytes(safe_path(root, 'manifest.json'), MAX_MANIFEST_BYTES) != manifest_bytes
            or _bounded_bytes(safe_path(root, 'report.json'), MAX_REPORT_BYTES) != report_bytes):
        raise CollectionError('explanation_input_changed_during_verification')
    devices = report.get('devices')
    if type(devices) is not list or any(type(device) is not dict for device in devices):
        raise CollectionError('invalid_explanation_devices')
    capture_count = _verify_report_capture_references(devices, files, snapshot['id'])
    selected = devices
    if address is not None:
        address = canonical_address(address)
        selected = [device for device in devices if device.get('address') == address]
        if not selected:
            raise CollectionError('explanation_device_not_found')
        if len(selected) != 1:
            raise CollectionError('explanation_device_ambiguous')
    result = {
        'schema': 'atlas-execution-explanation-v1',
        'snapshot': {'id': snapshot['id'], 'status': snapshot['status'], 'mode': report.get('mode')},
        'integrity': {**integrity, 'basis': 'relative_to_saved_unsigned_manifest',
                      'report_capture_references_verified': capture_count},
        'publication': {'report': 'verified', 'manifest': 'verified',
                        'database': 'not_covered_by_manifest',
                        'downstream_model_ingestion': 'not_implemented'},
        'scope': {'device_records_total': len(devices), 'selected_records': len(selected),
                  'shown_records': min(len(selected), MAX_DEVICES),
                  'omitted_records': max(0, len(selected) - MAX_DEVICES),
                  'network_connections_opened': 0, 'parsers_rerun': False,
                  'note': 'Stored command and model decisions; no claim about unrecorded reference-product execution.'},
        'devices': [],
        'topology': compact_topology(report.get('topology')),
    }
    for device in selected[:MAX_DEVICES]:
        commands = _list(device.get('commands'))
        facts = _object(device.get('facts'))
        item = {name: deepcopy(device[name]) for name in
                ('address', 'attempt', 'depth', 'outcome', 'fingerprint', 'reasons') if name in device}
        item['stages'] = [_stage(command, facts) for command in commands[:MAX_COMMANDS]]
        item['stages_omitted'] = max(0, len(commands) - MAX_COMMANDS)
        item['derivations'] = compact_derivations(device.get('derivations'))
        result['devices'].append(item)
    return result
