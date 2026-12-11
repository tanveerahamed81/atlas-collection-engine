"""Deterministic package-file identity for collection/resume compatibility.

This is a conservative source-file fingerprint, not an attestation of Python,
third-party dependencies, loaded code objects, a Git commit, or device behavior.
All regular files inside atlas_collector are included, except Python bytecode
and __pycache__. Thus a new parser, profile, data file, or asset changes identity.
Paths use POSIX separators. File bytes (including line endings) are not normalized.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import tempfile

from .contracts import CollectionError

SCHEME = 'atlas-package-files-sha256-v1'
SCOPE = ('Regular files under atlas_collector, excluding __pycache__ and .pyc/.pyo; '
         'exact file bytes and relative paths. Not runtime/dependency attestation.')
_MAX_FILES = 4096
_MAX_TOTAL_BYTES = 64 * 1024 * 1024
_HASH = re.compile(r'[a-f0-9]{64}')


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('utf-8')


def _identity_digest(files: list[dict]) -> str:
    return hashlib.sha256(_canonical({'scheme': SCHEME, 'files': files})).hexdigest()


def capture_implementation_identity(package_root: Path | None = None) -> dict:
    """Read source identity without importing or executing any target module."""
    root = Path(package_root) if package_root is not None else Path(__file__).resolve().parent
    if not root.is_dir():
        raise CollectionError('implementation_source_unavailable')
    files, total = [], 0
    try:
        for directory, names, filenames in os.walk(root, followlinks=False):
            names[:] = sorted(n for n in names if n != '__pycache__')
            if any((Path(directory) / name).is_symlink() for name in names):
                raise CollectionError('implementation_source_symlink')
            for name in sorted(filenames):
                path = Path(directory) / name
                if path.suffix.lower() in ('.pyc', '.pyo'):
                    continue
                if path.is_symlink() or not path.is_file():
                    raise CollectionError('implementation_source_symlink_or_special_file')
                size = path.stat().st_size
                if size < 0 or total + size > _MAX_TOTAL_BYTES or len(files) >= _MAX_FILES:
                    raise CollectionError('implementation_source_budget_exceeded')
                # A concurrent edit must not be silently recorded as a stable file.
                before = path.stat()
                content = path.read_bytes()
                after = path.stat()
                if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
                    raise CollectionError('implementation_source_changed_while_reading')
                total += len(content)
                files.append({'path': 'atlas_collector/' + path.relative_to(root).as_posix(),
                              'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()})
    except OSError:
        raise CollectionError('implementation_source_unavailable') from None
    files.sort(key=lambda record: record['path'])
    if not files or not any(record['path'] == 'atlas_collector/__init__.py' for record in files):
        raise CollectionError('implementation_source_unavailable')
    return {'scheme': SCHEME, 'scope': SCOPE, 'files': files, 'sha256': _identity_digest(files)}


def validate_implementation_identity(value) -> dict:
    """Reject malformed, reordered, duplicated or internally mismatched metadata."""
    reason = 'resume_implementation_identity_invalid_use_new_directory'
    if (not isinstance(value, dict) or set(value) != {'scheme', 'scope', 'files', 'sha256'}
            or value.get('scheme') != SCHEME or value.get('scope') != SCOPE
            or not isinstance(value.get('sha256'), str) or not _HASH.fullmatch(value['sha256'])
            or not isinstance(value.get('files'), list) or not 1 <= len(value['files']) <= _MAX_FILES):
        raise CollectionError(reason)
    files = value['files']
    paths, total = [], 0
    for record in files:
        if not isinstance(record, dict) or set(record) != {'path', 'bytes', 'sha256'}:
            raise CollectionError(reason)
        path = record['path']
        if not isinstance(path, str) or '\\' in path or len(path) > 1024:
            raise CollectionError(reason)
        parts = PurePosixPath(path).parts
        if (not parts or parts[0] != 'atlas_collector' or len(parts) < 2
                or any(part in ('..', '.', '__pycache__') for part in parts)
                or str(PurePosixPath(path)) != path
                or PurePosixPath(path).suffix.lower() in ('.pyc', '.pyo')):
            raise CollectionError(reason)
        if (type(record['bytes']) is not int or record['bytes'] < 0
                or not isinstance(record['sha256'], str) or not _HASH.fullmatch(record['sha256'])):
            raise CollectionError(reason)
        total += record['bytes']
        paths.append(path)
    if (paths != sorted(set(paths)) or total > _MAX_TOTAL_BYTES
            or 'atlas_collector/__init__.py' not in paths
            or value['sha256'] != _identity_digest(files)):
        raise CollectionError(reason)
    return value


def snapshot_binding(config_sha256: str, implementation_sha256: str) -> str:
    """Bind the existing SQLite snapshot hash to both config and implementation."""
    return hashlib.sha256(_canonical({'scheme': 'atlas-snapshot-binding-v1',
                                     'configuration_sha256': config_sha256,
                                     'implementation_sha256': implementation_sha256})).hexdigest()


def read_run_metadata(output: Path) -> dict:
    path = output / 'run.json'
    if not path.is_file() or path.is_symlink():
        raise CollectionError('resume_metadata_missing_use_new_directory')
    try:
        if path.stat().st_size > 2 * 1024 * 1024:
            raise CollectionError('resume_metadata_invalid_use_new_directory')
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise CollectionError('resume_metadata_invalid_use_new_directory') from None
    if not isinstance(value, dict):
        raise CollectionError('resume_metadata_invalid_use_new_directory')
    return value


def _validate_state_binding(path: Path, sid: str, binding: str, mode: str, *, validate_projection=None) -> None:
    """Read the queue binding without creating SQLite sidecars in the run folder.

    Immutable reads are safe for a checkpointed database. A pending WAL is read
    from an isolated temporary copy; opening the original with mode=ro alone
    can create -wal/-shm files. Concurrent changes cause a closed preflight.
    """
    wal = path.with_name(path.name + '-wal')
    if wal.is_symlink():
        raise CollectionError('resume_state_invalid_use_new_directory')
    def signature():
        result = []
        for item in (path, wal):
            if item.exists():
                stat = item.stat()
                result.append((stat.st_size, stat.st_mtime_ns, stat.st_ino))
            else:
                result.append(None)
        return result
    def query(database: Path, immutable: bool):
        uri = database.as_uri() + '?mode=ro' + ('&immutable=1' if immutable else '')
        connection = sqlite3.connect(uri, uri=True)
        try:
            row = connection.execute('SELECT config_hash,mode FROM snapshots WHERE id=?', (sid,)).fetchone()
            if row != (binding, mode):
                raise CollectionError('resume_state_binding_mismatch_use_new_directory')
            if validate_projection is not None:
                connection.row_factory = sqlite3.Row
                try:
                    validate_projection(connection)
                except (ValueError, KeyError, TypeError, RecursionError):
                    raise CollectionError('seal_state_projection_invalid') from None
            return row
        finally:
            connection.close()
    try:
        before = signature()
        if before[1] is not None and before[1][0] > 0:
            with tempfile.TemporaryDirectory(prefix='atlas-resume-check-') as temporary:
                copy = Path(temporary) / 'state.sqlite3'
                shutil.copyfile(path, copy)
                shutil.copyfile(wal, copy.with_name(copy.name + '-wal'))
                if signature() != before:
                    raise CollectionError('resume_state_changed_during_validation')
                row = query(copy, immutable=False)
        else:
            row = query(path, immutable=True)
        if signature() != before:
            raise CollectionError('resume_state_changed_during_validation')
    except (OSError, sqlite3.Error):
        raise CollectionError('resume_state_unreadable_use_new_directory') from None
    if row != (binding, mode):
        raise CollectionError('resume_state_binding_mismatch_use_new_directory')


def validate_resume(output: Path, saved: dict, current: dict, *, config_sha256: str,
                    mode: str, snapshot_id: str | None = None) -> str:
    """Read-only compatibility preflight; run before opening the queue writer."""
    if 'implementation' not in saved:
        raise CollectionError('resume_implementation_identity_missing_use_new_directory')
    identity = validate_implementation_identity(saved['implementation'])
    if identity['sha256'] != current['sha256']:
        raise CollectionError('resume_implementation_mismatch_use_new_directory')
    sid = saved.get('snapshot_id')
    if saved.get('schema_version') != 2 or not isinstance(sid, str) or not re.fullmatch(r'[a-f0-9]{32}', sid):
        raise CollectionError('resume_metadata_invalid_use_new_directory')
    if snapshot_id is not None and snapshot_id != sid:
        raise CollectionError('output_snapshot_mismatch')
    if saved.get('config_hash') != config_sha256 or saved.get('mode') != mode:
        raise CollectionError('resume_config_mismatch')
    if saved.get('binding_sha256') != snapshot_binding(config_sha256, identity['sha256']):
        raise CollectionError('resume_binding_identity_invalid_use_new_directory')
    state_path = output / 'state.sqlite3'
    if not state_path.is_file() or state_path.is_symlink():
        raise CollectionError('resume_state_missing_use_new_directory')
    manifest_path = output / 'manifest.json'
    from .finalization import inspect_finalization, validate_state_projection, _read
    if manifest_path.exists() or manifest_path.is_symlink():
        try:
            manifest = json.loads(_read(output, 'manifest.json'))
        except (CollectionError, OSError, ValueError):
            raise CollectionError('resume_manifest_identity_invalid_use_new_directory') from None
        if (not isinstance(manifest, dict) or manifest.get('snapshot_id') != sid
                or manifest.get('implementation_sha256') != identity['sha256']):
            raise CollectionError('resume_manifest_identity_invalid_use_new_directory')
    inspected = inspect_finalization(output, saved=saved)
    if (output / 'report.json').exists() and not manifest_path.exists() and inspected is None:
        raise CollectionError('resume_manifest_missing_use_new_directory')
    projection = (lambda connection: validate_state_projection(output, saved, inspected, connection)) if inspected else None
    _validate_state_binding(state_path, sid, saved['binding_sha256'], mode, validate_projection=projection)
    return sid
