"""Exclusive local report publication with an immutable, recoverable seal intent.

The intent and completion receipt are unsigned local evidence, not an external
trust anchor. They distinguish interrupted publication from deletion of an
already completed manifest only while those local records remain intact.
"""
from __future__ import annotations

import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

from .contracts import CollectionError
from .evidence import atomic_write, digest, json_bytes, safe_path

MAX_DOCUMENT_BYTES = 64 * 1024 * 1024
MAX_MANIFEST_FILES = 100_000
INTENT = 'seal-intent.json'
COMPLETE = 'seal-complete.json'
INTEGRITY_NOTE = 'SHA-256 detects changes against this manifest; it is not a digital signature.'
_HASH = re.compile(r'[a-f0-9]{64}')
_SID = re.compile(r'[a-f0-9]{32}')
_TERMINAL = {'complete', 'partial', 'cancelled'}


def _require(condition, reason):
    if not condition:
        raise CollectionError(reason)


def _present(root: Path, name: str) -> bool:
    path = root / name
    return path.exists() or path.is_symlink()


def _relative(value) -> str:
    _require(type(value) is str and 1 <= len(value) <= 1024
             and all(32 < ord(char) < 127 for char in value)
             and '\\' not in value and ':' not in value, 'seal_invalid_path')
    path = PurePosixPath(value)
    _require(not path.is_absolute() and str(path) == value and '..' not in path.parts,
             'seal_invalid_path')
    return value


def _read(root: Path, relative: str, *, limit=MAX_DOCUMENT_BYTES) -> bytes:
    path = safe_path(root, _relative(relative))
    try:
        before = path.lstat()
        _require(stat.S_ISREG(before.st_mode) and before.st_size <= limit,
                 'seal_file_type_or_size_invalid')
        descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        with os.fdopen(descriptor, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            _require(stat.S_ISREG(opened.st_mode) and opened.st_size <= limit,
                     'seal_file_type_or_size_invalid')
            data = stream.read(limit + 1)
            after_open = os.fstat(stream.fileno())
        after = path.lstat()
        identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns)
        _require(identity(before) == identity(opened) == identity(after_open) == identity(after)
                 and len(data) == before.st_size, 'seal_file_changed_while_reading')
        return data
    except OSError:
        raise CollectionError('seal_file_missing_or_unreadable') from None


def _json(data: bytes):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            _require(key not in value, 'seal_duplicate_json_key')
            value[key] = item
        return value
    def constant(_):
        raise CollectionError('seal_invalid_json')
    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=constant)
    except (ValueError, RecursionError, UnicodeError):
        raise CollectionError('seal_invalid_json') from None


def _artifact_paths(root: Path) -> list[str]:
    start = root / 'artifacts'
    if not _present(root, 'artifacts'):
        return []
    _require(not start.is_symlink() and start.is_dir(), 'seal_unsafe_artifact_tree')
    paths = []
    visited = 0
    def traversal_error(_):
        raise CollectionError('seal_artifact_tree_unreadable')
    try:
        for directory, dirs, files in os.walk(start, followlinks=False, onerror=traversal_error):
            visited += len(dirs) + len(files)
            _require(visited <= 2 * MAX_MANIFEST_FILES
                     and len(Path(directory).relative_to(start).parts) <= 16,
                     'seal_artifact_tree_budget_exceeded')
            for name in dirs:
                path = Path(directory) / name
                _require(not path.is_symlink() and path.is_dir(), 'seal_unsafe_artifact_tree')
            for name in files:
                path = Path(directory) / name
                _require(stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(),
                         'seal_unsafe_artifact_tree')
                paths.append(_relative(path.relative_to(root).as_posix()))
                _require(len(paths) <= MAX_MANIFEST_FILES - 2, 'seal_manifest_budget_exceeded')
    except OSError:
        raise CollectionError('seal_artifact_tree_unreadable') from None
    return sorted(paths)


def _file_identity(root: Path, relative: str) -> dict:
    # The parser/device artifact and control-document bound also bounds this
    # release's per-file hashing input. A larger capture is refused explicitly.
    data = _read(root, relative)
    return {'path': relative, 'sha256': digest(data), 'bytes': len(data)}


def _report_identity(report: dict) -> tuple[str, str, str]:
    _require(type(report) is dict and type(report.get('snapshot')) is dict, 'seal_invalid_report')
    sid, outcome, mode = report['snapshot'].get('id'), report['snapshot'].get('status'), report.get('mode')
    _require(type(sid) is str and _SID.fullmatch(sid) is not None
             and type(outcome) is str and outcome in _TERMINAL
             and type(mode) is str and 1 <= len(mode) <= 128 and bool(mode.strip())
             and all(32 <= ord(char) < 127 for char in mode),
             'seal_invalid_report_identity')
    return sid, outcome, mode


def _staging(root: Path, stage_path: str):
    directory = root / 'finalization'
    if not _present(root, 'finalization'):
        return
    _require(not directory.is_symlink() and directory.is_dir(), 'seal_unsafe_staging')
    try:
        for path in directory.iterdir():
            _require(path.relative_to(root).as_posix() == stage_path
                     and not path.is_symlink() and path.is_file(), 'seal_unexpected_staged_file')
    except OSError:
        raise CollectionError('seal_staging_unreadable') from None


def _manifest(value, sid: str, outcome: str, mode: str) -> list[dict]:
    _require(type(value) is dict, 'seal_invalid_manifest')
    keys = {'schema_version', 'snapshot_id', 'status', 'mode', 'files', 'integrity_note'}
    _require(set(value) in (keys, keys | {'implementation_sha256'})
             and type(value.get('schema_version')) is int and value['schema_version'] == 1
             and value.get('snapshot_id') == sid and value.get('status') == outcome
             and value.get('mode') == mode and value.get('integrity_note') == INTEGRITY_NOTE,
             'seal_manifest_identity_mismatch')
    if 'implementation_sha256' in value:
        _require(type(value['implementation_sha256']) is str
                 and _HASH.fullmatch(value['implementation_sha256']) is not None,
                 'seal_manifest_identity_mismatch')
    rows = value.get('files')
    _require(type(rows) is list and 1 <= len(rows) <= MAX_MANIFEST_FILES, 'seal_manifest_budget_exceeded')
    paths = set()
    for row in rows:
        _require(type(row) is dict and set(row) == {'path', 'sha256', 'bytes'}, 'seal_invalid_manifest_entry')
        path = _relative(row['path'])
        _require(path in {'report.json', 'run.json'} or path.startswith('artifacts/'), 'seal_invalid_manifest_entry')
        _require(path not in paths, 'seal_duplicate_manifest_entry')
        paths.add(path)
        _require(type(row['sha256']) is str and _HASH.fullmatch(row['sha256']) is not None
                 and type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_DOCUMENT_BYTES,
                 'seal_invalid_manifest_entry')
    _require('report.json' in paths, 'seal_report_entry_missing')
    return rows


def _completion(intent_data: bytes, manifest_data: bytes, report_sha: str) -> bytes:
    return json_bytes({'schema': 'atlas-seal-complete-v1', 'intent_sha256': digest(intent_data),
                       'manifest_sha256': digest(manifest_data), 'report_sha256': report_sha})


def inspect_finalization(root: Path, *, saved: dict | None = None) -> dict | None:
    """Read-only validation of every durable input and incumbent publication.

    This does not inspect SQLite. Resume additionally verifies the terminal
    accepted-state projection through ``validate_state_projection`` before opening
    the original SQLite writer.
    """
    root = Path(root)
    if not _present(root, INTENT):
        _require(not _present(root, COMPLETE), 'seal_completion_without_intent')
        return None
    intent_data = _read(root, INTENT)
    intent = _json(intent_data)
    _require(type(intent) is dict and set(intent) == {'schema', 'snapshot_id', 'status', 'mode',
             'staged_report', 'report_sha256', 'report_bytes', 'manifest'}, 'seal_invalid_intent')
    _require(intent.get('schema') == 'atlas-seal-intent-v1', 'seal_invalid_intent')
    sid, outcome, mode = _report_identity({'snapshot': {'id': intent.get('snapshot_id'),
        'status': intent.get('status')}, 'mode': intent.get('mode')})
    sha = intent.get('report_sha256')
    _require(type(sha) is str and _HASH.fullmatch(sha) is not None
             and type(intent.get('report_bytes')) is int
             and 0 <= intent['report_bytes'] <= MAX_DOCUMENT_BYTES, 'seal_invalid_report_reference')
    stage = intent.get('staged_report')
    _require(stage == f'finalization/report-{sha}.json', 'seal_invalid_report_reference')
    _staging(root, stage)
    report_data = _read(root, stage)
    _require(digest(report_data) == sha and len(report_data) == intent['report_bytes'], 'seal_staged_report_mismatch')
    report = _json(report_data)
    _require(_report_identity(report) == (sid, outcome, mode), 'seal_report_identity_mismatch')
    rows = _manifest(intent['manifest'], sid, outcome, mode)
    if 'implementation' in report or 'implementation_sha256' in intent['manifest']:
        _require(type(report.get('implementation')) is dict
                 and intent['manifest'].get('implementation_sha256') == report['implementation'].get('sha256'),
                 'seal_manifest_identity_mismatch')
    expected_artifacts = {row['path'] for row in rows if row['path'].startswith('artifacts/')}
    _require(expected_artifacts == set(_artifact_paths(root)), 'seal_artifact_set_mismatch')
    _require(any(row['path'] == 'run.json' for row in rows) == _present(root, 'run.json'),
             'seal_run_entry_mismatch')
    for row in rows:
        if row['path'] == 'report.json':
            _require(row == {'path': 'report.json', 'sha256': sha, 'bytes': len(report_data)}, 'seal_report_entry_mismatch')
        else:
            _require(_file_identity(root, row['path']) == row, 'seal_artifact_identity_mismatch')
    if saved is not None:
        _require(sid == saved.get('snapshot_id') and mode == saved.get('mode')
                 and report.get('implementation') == saved.get('implementation')
                 and report.get('configuration_sha256') == saved.get('config_hash')
                 and report['snapshot'].get('binding_sha256') == saved.get('binding_sha256')
                 and report['snapshot'].get('config_hash') == saved.get('config_hash')
                 and intent['manifest'].get('implementation_sha256') == saved['implementation']['sha256'],
                 'seal_run_binding_mismatch')
    manifest_data = json_bytes(intent['manifest'])
    for path, expected in (('report.json', report_data), ('manifest.json', manifest_data)):
        if _present(root, path):
            _require(_read(root, path) == expected, 'seal_publication_conflict')
    complete = _present(root, COMPLETE)
    if complete:
        _require(_present(root, 'manifest.json') and _present(root, 'report.json'),
                 'resume_manifest_missing_use_new_directory')
        _require(_read(root, COMPLETE, limit=4096) == _completion(intent_data, manifest_data, sha),
                 'seal_completion_mismatch')
    return {'intent': intent, 'intent_data': intent_data, 'report': report, 'report_data': report_data,
            'manifest_data': manifest_data, 'complete': complete}


def validate_state_projection(root: Path, saved: dict, inspected: dict, connection):
    """Use the exact collector read projection on an already read-only connection."""
    from .state import StateStore
    from .evidence import EvidenceStore
    class ReadView:
        snapshot = StateStore.snapshot
        tasks = StateStore.tasks
        events = StateStore.events
        def __init__(self, database):
            self.db = database
    state = ReadView(connection)
    snapshot = state.snapshot(saved['snapshot_id'])
    _require(snapshot['status'] in _TERMINAL
             and snapshot['counts']['queued'] == snapshot['counts']['leased'] == 0,
             'seal_state_not_terminal')
    report = EvidenceStore(root, create=False).build_report(state, saved['snapshot_id'])
    report['implementation'] = saved['implementation']
    report['configuration_sha256'] = saved['config_hash']
    report['snapshot']['binding_sha256'] = saved['binding_sha256']
    report['snapshot']['config_hash'] = saved['config_hash']
    _require(json_bytes(report) == inspected['report_data'], 'seal_state_projection_mismatch')


def _publish_exact(root: Path, relative: str, data: bytes):
    path = safe_path(root, relative)
    if _present(root, relative):
        _require(_read(root, relative) == data, 'seal_publication_conflict')
        return
    try:
        atomic_write(path, data)
    except CollectionError as error:
        # Another publisher may have atomically created identical bytes.
        if error.reason != 'artifact_already_exists':
            raise
        _require(_read(root, relative) == data, 'seal_publication_conflict')


def publish_report(root: Path, report: dict) -> dict:
    root = Path(root)
    sid, outcome, mode = _report_identity(report)
    report_data = json_bytes(report)
    _require(len(report_data) <= MAX_DOCUMENT_BYTES, 'seal_report_budget_exceeded')
    _json(report_data)
    records = [_file_identity(root, path) for path in _artifact_paths(root)]
    if _present(root, 'run.json'):
        records.append(_file_identity(root, 'run.json'))
    records.append({'path': 'report.json', 'sha256': digest(report_data), 'bytes': len(report_data)})
    manifest = {'schema_version': 1, 'snapshot_id': sid, 'status': outcome,
                'mode': mode, 'files': records, 'integrity_note': INTEGRITY_NOTE}
    if 'implementation' in report:
        manifest['implementation_sha256'] = report['implementation']['sha256']
    _manifest(manifest, sid, outcome, mode)
    manifest_data = json_bytes(manifest)
    _require(len(manifest_data) <= MAX_DOCUMENT_BYTES, 'seal_manifest_budget_exceeded')
    inspected = inspect_finalization(root)
    if inspected is None and _present(root, 'manifest.json'):
        # Legacy frozen publication is compatible, never silently migrated.
        _require(_read(root, 'manifest.json') == manifest_data
                 and _read(root, 'report.json') == report_data, 'seal_publication_conflict')
        return manifest
    if inspected is None:
        _require(not _present(root, 'report.json'), 'resume_manifest_missing_use_new_directory')
        stage = f'finalization/report-{digest(report_data)}.json'
        _staging(root, stage)
        intent = {'schema': 'atlas-seal-intent-v1', 'snapshot_id': sid, 'status': outcome, 'mode': mode,
                  'staged_report': stage, 'report_sha256': digest(report_data),
                  'report_bytes': len(report_data), 'manifest': manifest}
        intent_data = json_bytes(intent)
        _require(len(intent_data) <= MAX_DOCUMENT_BYTES, 'seal_intent_budget_exceeded')
        _publish_exact(root, stage, report_data)
        _publish_exact(root, INTENT, intent_data)
        inspected = inspect_finalization(root)
    _require(inspected['report_data'] == report_data and inspected['manifest_data'] == manifest_data,
             'seal_state_projection_mismatch')
    if not inspected['complete']:
        _publish_exact(root, 'report.json', report_data)
        _publish_exact(root, 'manifest.json', manifest_data)
        # Recheck exact immutable dependencies before recording completion.
        inspected = inspect_finalization(root)
        _publish_exact(root, COMPLETE, _completion(inspected['intent_data'], manifest_data, digest(report_data)))
    return manifest
