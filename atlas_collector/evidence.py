"""Append-only attempt evidence and hash verification, separate from queue state."""
from __future__ import annotations
import base64
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
from .contracts import CollectionError, CommandResult, InventorySource, Lease, RouteContext


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True) + '\n').encode('utf-8')


def safe_path(root: Path, relative: str) -> Path:
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts:
        raise CollectionError('unsafe_artifact_path')
    path = root / rel
    if any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
        raise CollectionError('artifact_symlink_refused')
    if not path.resolve().is_relative_to(root.resolve()):
        raise CollectionError('unsafe_artifact_path')
    return path


def atomic_write(path: Path, data: bytes, *, replace=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise CollectionError('artifact_already_exists')
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if not replace:
            # Exclusive creation without exposing a partially written final file.
            try:
                os.link(temporary, path)
                os.unlink(temporary)
            except (NotImplementedError, OSError):
                if path.exists():
                    raise CollectionError('artifact_already_exists')
                # Windows rename is no-clobber. POSIX rename overwrites, so fail
                # closed if this filesystem cannot do an exclusive hard link.
                if os.name != 'nt':
                    raise CollectionError('atomic_no_replace_unavailable') from None
                os.rename(temporary, path)
        else:
            os.replace(temporary, path)
        # POSIX directory fsync makes the rename durable; Windows lacks this API.
        if os.name == 'posix':
            dfd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class EvidenceStore:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def attempt_dir(self, lease: Lease) -> Path:
        if not re.fullmatch(r'[a-f0-9]{32}', lease.snapshot_id) or not re.fullmatch(r'[a-f0-9]{32}', lease.token):
            raise CollectionError('invalid_attempt_identity')
        return safe_path(self.root, f'artifacts/{lease.snapshot_id}/{digest(lease.address.encode())[:24]}/{lease.attempt}-{lease.token}')

    def command(self, lease: Lease, key: str, ordinal: int, result: CommandResult, *,
                context: RouteContext | None = None,
                inventory_source: InventorySource | None = None,
                requested_command: str | None = None) -> dict:
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,40}', key):
            raise CollectionError('invalid_command_key')
        folder = self.attempt_dir(lease)
        sha = digest(result.raw)
        raw_path = folder / f'{key}-{ordinal}-{sha}.bin'
        atomic_write(raw_path, result.raw)
        record = {'command': result.command, 'status': result.status, 'text': result.text,
                  'raw_path': raw_path.relative_to(self.root).as_posix(), 'sha256': sha,
                  'bytes': len(result.raw), 'duration_ms': result.duration_ms,
                  'pages': result.pages, 'error': result.error,
                  'snapshot_id': lease.snapshot_id, 'address': lease.address,
                  'attempt': lease.attempt, 'key': key, 'ordinal': ordinal}
        if requested_command is not None:
            if type(requested_command) is not str or not requested_command or any(ord(c) < 32 for c in requested_command):
                raise CollectionError('invalid_requested_command')
            record['requested_command'] = requested_command
        # Capture the actual returned bytes and command even when a session
        # violates its requested command context. Context metadata cannot
        # replace authoritative evidence fields.
        if context is not None:
            if type(context) is not RouteContext:
                raise CollectionError('invalid_route_context')
            context.__post_init__()
            record['context'] = asdict(context)
        if inventory_source is not None:
            if type(inventory_source) is not InventorySource:
                raise CollectionError('invalid_vrf_inventory_source')
            inventory_source.__post_init__()
            if (inventory_source.snapshot_id != lease.snapshot_id
                    or inventory_source.address != lease.address
                    or inventory_source.device_attempt != lease.attempt
                    # Persisted artifact paths use POSIX spelling on every
                    # host; native Windows separators must not change identity.
                    or PurePosixPath(inventory_source.raw_path).parent.as_posix()
                    != folder.relative_to(self.root).as_posix()):
                raise CollectionError('vrf_inventory_attempt_mismatch')
            record['inventory_source'] = asdict(inventory_source)
        # Persist each command independently, including incomplete output.
        atomic_write(folder / f'{key}-{ordinal}.json', json_bytes(record))
        return record

    def device(self, lease: Lease, result: dict) -> str:
        envelope = {**result, 'schema_version': 1, 'snapshot_id': lease.snapshot_id,
                    'address': lease.address, 'attempt': lease.attempt,
                    'lease_token': lease.token}
        body = json_bytes(envelope)
        path = self.attempt_dir(lease) / f'device-{digest(body)}.json'
        atomic_write(path, body)
        return path.relative_to(self.root).as_posix()

    def read_device(self, relative: str, *, snapshot_id: str, address: str) -> dict:
        path = safe_path(self.root, relative)
        match = re.fullmatch(r'device-([a-f0-9]{64})\.json', path.name)
        if not match:
            raise CollectionError('invalid_artifact_name')
        raw = path.read_bytes()
        if digest(raw) != match.group(1):
            raise CollectionError('device_hash_mismatch')
        record = json.loads(raw)
        if record.get('snapshot_id') != snapshot_id or record.get('address') != address:
            raise CollectionError('artifact_identity_mismatch')
        for command in record.get('commands', []):
            for attempt in command.get('attempts', []):
                data = safe_path(self.root, attempt['raw_path']).read_bytes()
                if digest(data) != attempt['sha256'] or len(data) != attempt['bytes']:
                    raise CollectionError('raw_hash_mismatch')
        return record

    def build_report(self, state, sid: str, *, max_inline_bytes=8_000_000) -> dict:
        report = {'schema_version': 1, 'mode': state.snapshot(sid)['mode'],
                  'snapshot': state.snapshot(sid), 'devices': [], 'events': state.events(sid),
                  'evidence_kind': 'SSH channel bytes (after decryption), not network packets',
                  'omitted_inline_bytes': 0}
        used = 0
        for task in state.tasks(sid):
            if task['artifact']:
                record = self.read_device(task['artifact'], snapshot_id=sid, address=task['address'])
                record.pop('lease_token', None)
                for command in record.get('commands', []):
                    for attempt in command.get('attempts', []):
                        size = 4 * ((attempt['bytes'] + 2) // 3) + len(json_bytes(attempt['text']))
                        if used + size <= max_inline_bytes:
                            attempt['raw_b64'] = base64.b64encode(safe_path(self.root, attempt['raw_path']).read_bytes()).decode()
                            used += size
                        else:
                            report['omitted_inline_bytes'] += size
                            attempt['raw_b64'] = ''
                            attempt['text'] = '[Output omitted from HTML size budget; original retained in raw_path.]'
                            attempt['inline_omitted'] = True
                record.update({k: task[k] for k in ('state', 'depth', 'origins')})
            else:
                record = task
                record['outcome'] = task['state']
                record['commands'] = []
                record['reasons'] = [task['error']] if task['error'] else []
            report['devices'].append(record)
        return report

    def seal(self, report: dict):
        # Include incomplete and stale attempts for forensic access, never as accepted devices.
        records = []
        for path in sorted((self.root / 'artifacts').rglob('*')) if (self.root / 'artifacts').exists() else []:
            if path.is_file():
                relative = path.relative_to(self.root).as_posix()
                data = safe_path(self.root, relative).read_bytes()
                records.append({'path': relative, 'sha256': digest(data), 'bytes': len(data)})
        run_path = self.root / 'run.json'
        if run_path.exists():
            run_data = safe_path(self.root, 'run.json').read_bytes()
            records.append({'path': 'run.json', 'sha256': digest(run_data), 'bytes': len(run_data)})
        report_data = json_bytes(report)
        atomic_write(self.root / 'report.json', report_data, replace=True)
        records.append({'path': 'report.json', 'sha256': digest(report_data), 'bytes': len(report_data)})
        manifest = {'schema_version': 1, 'snapshot_id': report['snapshot']['id'],
                    'status': report['snapshot']['status'], 'mode': report['mode'],
                    'files': records,
                    'integrity_note': 'SHA-256 detects changes against this manifest; it is not a digital signature.'}
        if 'implementation' in report:
            manifest['implementation_sha256'] = report['implementation']['sha256']
        atomic_write(self.root / 'manifest.json', json_bytes(manifest), replace=True)
        return manifest

    def verify(self) -> dict:
        manifest_path = safe_path(self.root, 'manifest.json')
        manifest = json.loads(manifest_path.read_text())
        failures, verified = [], 0
        seen = set()
        for record in manifest['files']:
            relative = record['path']
            if relative in seen:
                failures.append({'path': relative, 'reason': 'duplicate_manifest_entry'})
                continue
            seen.add(relative)
            try:
                data = safe_path(self.root, relative).read_bytes()
                if digest(data) != record['sha256'] or len(data) != record['bytes']:
                    failures.append({'path': relative, 'reason': 'hash_or_size_mismatch'})
                else:
                    verified += 1
            except (CollectionError, OSError):
                failures.append({'path': relative, 'reason': 'missing_or_unsafe_file'})
        actual = {p.relative_to(self.root).as_posix() for p in (self.root / 'artifacts').rglob('*') if p.is_file()}
        for extra in sorted(actual - seen):
            failures.append({'path': extra, 'reason': 'unlisted_artifact'})
        return {'ok': not failures, 'verified_files': verified, 'failures': failures,
                'snapshot_id': manifest['snapshot_id'], 'manifest_signed': False}
