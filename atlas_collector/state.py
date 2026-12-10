"""Durable snapshot-scoped queue with atomic leases and fenced completion.

SQLite is the queue authority. Network calls never hold a database transaction.
Expired work may run again; only the current token can commit a result.
"""
from __future__ import annotations
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time
import uuid
from .contracts import CollectionError, Lease
from .scope import Scope, canonical_address

TERMINAL = ('complete', 'partial', 'unsupported', 'failed', 'cancelled')


class StateStore:
    def __init__(self, path: Path, *, clock=time.time):
        self.path, self.clock = Path(path), clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS snapshots(
            id TEXT PRIMARY KEY, config_hash TEXT NOT NULL, mode TEXT NOT NULL,
            status TEXT NOT NULL, started_at REAL NOT NULL, finished_at REAL);
        CREATE TABLE IF NOT EXISTS tasks(
            snapshot_id TEXT NOT NULL, address TEXT NOT NULL, depth INTEGER NOT NULL,
            state TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
            available_at REAL NOT NULL, token TEXT, lease_until REAL,
            artifact TEXT, error TEXT, PRIMARY KEY(snapshot_id,address));
        CREATE TABLE IF NOT EXISTS events(
            seq INTEGER PRIMARY KEY AUTOINCREMENT, snapshot_id TEXT NOT NULL,
            at REAL NOT NULL, kind TEXT NOT NULL, address TEXT, detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS origins(
            snapshot_id TEXT NOT NULL,address TEXT NOT NULL,source TEXT NOT NULL,
            protocol TEXT NOT NULL,command_key TEXT NOT NULL,
            PRIMARY KEY(snapshot_id,address,source,protocol,command_key));
        CREATE TABLE IF NOT EXISTS neighbors(
            snapshot_id TEXT NOT NULL, source TEXT NOT NULL, address TEXT NOT NULL,
            protocol TEXT NOT NULL, command_key TEXT NOT NULL,
            PRIMARY KEY(snapshot_id,source,address,protocol,command_key));
        CREATE INDEX IF NOT EXISTS tasks_ready ON tasks(snapshot_id,state,available_at);
        ''')

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def _event(self, sid: str, kind: str, address=None, **detail):
        self.db.execute('INSERT INTO events(snapshot_id,at,kind,address,detail) VALUES(?,?,?,?,?)',
                        (sid, self.clock(), kind, address, json.dumps(detail, sort_keys=True)))

    def create_snapshot(self, config_hash: str, mode: str, snapshot_id: str | None = None) -> str:
        sid = snapshot_id or uuid.uuid4().hex
        with self.transaction():
            row = self.db.execute('SELECT * FROM snapshots WHERE id=?', (sid,)).fetchone()
            if row:
                if row['config_hash'] != config_hash or row['mode'] != mode:
                    raise CollectionError('resume_config_mismatch')
                return sid
            self.db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?,NULL)',
                            (sid, config_hash, mode, 'running', self.clock()))
            self._event(sid, 'snapshot_created', mode=mode)
        return sid

    def snapshot(self, sid: str) -> dict:
        row = self.db.execute('SELECT * FROM snapshots WHERE id=?', (sid,)).fetchone()
        if not row:
            raise CollectionError('snapshot_not_found')
        result = dict(row)
        result['counts'] = {state: 0 for state in ('queued', 'leased') + TERMINAL}
        for counts in self.db.execute('SELECT state,count(*) n FROM tasks WHERE snapshot_id=? GROUP BY state', (sid,)):
            result['counts'][counts['state']] = counts['n']
        return result

    def _active(self, sid):
        row = self.db.execute('SELECT status FROM snapshots WHERE id=?', (sid,)).fetchone()
        return bool(row and row['status'] == 'running')

    def _enqueue(self, sid, address, scope, depth, source, protocol, command_key):
        reason = scope.decision(address, depth)
        if reason != 'allowed':
            self._event(sid, 'candidate_rejected', str(address)[:128], reason=reason, source=source)
            return reason
        address = canonical_address(address)
        if not self._active(sid):
            return 'snapshot_closed'
        existing = self.db.execute('SELECT state,depth FROM tasks WHERE snapshot_id=? AND address=?', (sid, address)).fetchone()
        if existing:
            self.db.execute('INSERT OR IGNORE INTO origins VALUES(?,?,?,?,?)',
                            (sid, address, source, protocol, command_key))
            if depth < existing['depth']:
                self.db.execute('UPDATE tasks SET depth=? WHERE snapshot_id=? AND address=?', (depth, sid, address))
                self._event(sid, 'candidate_depth_improved', address, before=existing['depth'], after=depth)
                # Re-expand accepted observations when a shorter path is found.
                for child in self.db.execute('SELECT * FROM neighbors WHERE snapshot_id=? AND source=?', (sid, address)).fetchall():
                    self._enqueue(sid, child['address'], scope, depth + 1, address, child['protocol'], child['command_key'])
            self._event(sid, 'candidate_duplicate', address, source=source)
            return 'duplicate'
        count = self.db.execute('SELECT count(*) FROM tasks WHERE snapshot_id=?', (sid,)).fetchone()[0]
        if count >= scope.max_devices:
            self._event(sid, 'candidate_rejected', address, reason='device_limit', source=source)
            return 'device_limit'
        self.db.execute('INSERT INTO tasks(snapshot_id,address,depth,state,available_at) VALUES(?,?,?,\'queued\',?)',
                        (sid, address, depth, self.clock()))
        self.db.execute('INSERT OR IGNORE INTO origins VALUES(?,?,?,?,?)',
                        (sid, address, source, protocol, command_key))
        self._event(sid, 'candidate_enqueued', address, depth=depth, source=source, protocol=protocol, command_key=command_key)
        return 'enqueued'

    def enqueue(self, sid: str, address: str, scope: Scope, *, depth=0, source='seed', protocol='seed', command_key='') -> str:
        with self.transaction():
            return self._enqueue(sid, address, scope, depth, source, protocol, command_key)

    def claim(self, sid: str, *, lease_seconds: float, max_attempts: int) -> Lease | None:
        now = self.clock()
        with self.transaction():
            if not self._active(sid):
                return None
            expired = self.db.execute('SELECT * FROM tasks WHERE snapshot_id=? AND state=\'leased\' AND lease_until<=?', (sid, now)).fetchall()
            for row in expired:
                state = 'failed' if row['attempt'] >= max_attempts else 'queued'
                self.db.execute('UPDATE tasks SET state=?,token=NULL,lease_until=NULL,error=\'lease_expired\',available_at=? WHERE snapshot_id=? AND address=?',
                                (state, now, sid, row['address']))
                self._event(sid, 'lease_expired', row['address'], attempt=row['attempt'], state=state)
            row = self.db.execute('SELECT * FROM tasks WHERE snapshot_id=? AND state=\'queued\' AND available_at<=? ORDER BY depth,address LIMIT 1', (sid, now)).fetchone()
            if not row:
                return None
            token = uuid.uuid4().hex
            until = now + lease_seconds
            attempt = row['attempt'] + 1
            self.db.execute('UPDATE tasks SET state=\'leased\',attempt=?,token=?,lease_until=?,error=NULL WHERE snapshot_id=? AND address=?',
                            (attempt, token, until, sid, row['address']))
            self._event(sid, 'lease_claimed', row['address'], attempt=attempt)
            return Lease(sid, row['address'], token, attempt, row['depth'], until)

    def _owns(self, lease: Lease):
        return self._active(lease.snapshot_id) and self.db.execute(
            'SELECT 1 FROM tasks WHERE snapshot_id=? AND address=? AND state=\'leased\' AND token=? AND lease_until>?',
            (lease.snapshot_id, lease.address, lease.token, self.clock())).fetchone() is not None

    def heartbeat(self, lease: Lease, lease_seconds: float) -> bool:
        with self.transaction():
            if not self._owns(lease):
                return False
            self.db.execute('UPDATE tasks SET lease_until=? WHERE snapshot_id=? AND address=?',
                            (self.clock() + lease_seconds, lease.snapshot_id, lease.address))
            return True

    def finish(self, lease: Lease, outcome: str, artifact: str, neighbors: list[dict], scope: Scope) -> bool:
        if outcome not in ('complete', 'partial', 'unsupported'):
            raise CollectionError('invalid_success_outcome')
        # Caller writes and fsyncs the immutable artifact before this transaction.
        with self.transaction():
            if not self._owns(lease):
                self._event(lease.snapshot_id, 'stale_result_rejected', lease.address, attempt=lease.attempt)
                return False
            self.db.execute('UPDATE tasks SET state=?,artifact=?,token=NULL,lease_until=NULL WHERE snapshot_id=? AND address=?',
                            (outcome, artifact, lease.snapshot_id, lease.address))
            self._event(lease.snapshot_id, 'device_finished', lease.address, outcome=outcome, attempt=lease.attempt)
            depth = self.db.execute('SELECT depth FROM tasks WHERE snapshot_id=? AND address=?', (lease.snapshot_id, lease.address)).fetchone()[0]
            for n in neighbors:
                self.db.execute('INSERT OR IGNORE INTO neighbors VALUES(?,?,?,?,?)', (lease.snapshot_id, lease.address, n['address'], n['protocol'], n['command_key']))
                self._enqueue(lease.snapshot_id, n['address'], scope, depth + 1,
                              lease.address, n['protocol'], n['command_key'])
            return True

    def fail(self, lease: Lease, reason: str, *, retryable: bool, max_attempts: int, backoff_seconds: float = 1) -> bool:
        with self.transaction():
            if not self._owns(lease):
                return False
            retry = retryable and lease.attempt < max_attempts
            state = 'queued' if retry else 'failed'
            self.db.execute('UPDATE tasks SET state=?,token=NULL,lease_until=NULL,error=?,available_at=? WHERE snapshot_id=? AND address=?',
                            (state, reason, self.clock() + backoff_seconds * (2 ** (lease.attempt - 1)), lease.snapshot_id, lease.address))
            self._event(lease.snapshot_id, 'device_retry' if retry else 'device_failed', lease.address, reason=reason, attempt=lease.attempt)
            return True

    def cancel(self, sid: str):
        with self.transaction():
            if not self._active(sid):
                return
            self.db.execute('UPDATE snapshots SET status=\'cancelled\',finished_at=? WHERE id=?', (self.clock(), sid))
            self.db.execute('UPDATE tasks SET state=\'cancelled\',token=NULL,lease_until=NULL WHERE snapshot_id=? AND state IN (\'queued\',\'leased\')', (sid,))
            self._event(sid, 'snapshot_cancelled')

    def finalize(self, sid: str) -> str:
        with self.transaction():
            if not self._active(sid):
                return self.snapshot(sid)['status']
            counts = self.snapshot(sid)['counts']
            if counts['queued'] or counts['leased']:
                return 'running'
            degraded = counts['partial'] + counts['unsupported'] + counts['failed'] + counts['cancelled']
            # An empty snapshot is not a successful collection.
            status = 'partial' if degraded or not counts['complete'] else 'complete'
            self.db.execute('UPDATE snapshots SET status=?,finished_at=? WHERE id=?', (status, self.clock(), sid))
            self._event(sid, 'snapshot_finished', status=status)
            return status

    def tasks(self, sid: str) -> list[dict]:
        rows = [dict(r) for r in self.db.execute('SELECT snapshot_id,address,depth,state,attempt,artifact,error FROM tasks WHERE snapshot_id=? ORDER BY address', (sid,))]
        for row in rows:
            row['origins'] = [dict(r) for r in self.db.execute('SELECT source,protocol,command_key FROM origins WHERE snapshot_id=? AND address=? ORDER BY source,protocol,command_key', (sid, row['address']))]
        return rows

    def events(self, sid: str) -> list[dict]:
        return [dict(r, detail=json.loads(r['detail'])) for r in self.db.execute('SELECT seq,at,kind,address,detail FROM events WHERE snapshot_id=? ORDER BY seq', (sid,))]

    def close(self):
        self.db.close()
