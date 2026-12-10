"""Connect discovery, fingerprinting, command plans, parsers, and durable evidence."""
from __future__ import annotations
import asyncio
from dataclasses import asdict
import json
import time
from pathlib import Path
from typing import Callable
from .config import Config
from .contracts import CollectionError, DeviceSession, Fingerprint, Lease
from .evidence import EvidenceStore, atomic_write, json_bytes
from .parsers import parse, neighbors_from_lldp
from .profiles import fingerprint, resolve_plan, order_plan
from .scope import canonical_address
from .state import StateStore

UNSAFE = {'timeout', 'disconnected', 'limit', 'cancelled', 'desynchronized'}


class Collector:
    def __init__(self, config: Config, output: Path, session_factory: Callable[[str], DeviceSession],
                 *, mode='replay', snapshot_id: str | None = None):
        self.config, self.output, self.session_factory, self.mode = config, Path(output).resolve(), session_factory, mode
        self.output.mkdir(parents=True, exist_ok=True)
        self.evidence = EvidenceStore(self.output)
        self.state = StateStore(self.output / 'state.sqlite3')
        # One output folder has one snapshot identity. New snapshot => new folder.
        run_path = self.output / 'run.json'
        if run_path.exists():
            saved = json.loads(run_path.read_text())
            if snapshot_id and saved['snapshot_id'] != snapshot_id:
                raise CollectionError('output_snapshot_mismatch')
            snapshot_id = saved['snapshot_id']
        self.snapshot_id = self.state.create_snapshot(config.digest, mode, snapshot_id)
        if not run_path.exists():
            atomic_write(run_path, json_bytes({'snapshot_id': self.snapshot_id, 'config_hash': config.digest, 'mode': mode}))
        self.cancelled = asyncio.Event()
        self._workers: list[asyncio.Task] = []

    async def cancel(self):
        self.cancelled.set()
        self.state.cancel(self.snapshot_id)
        current = asyncio.current_task()
        for worker in self._workers:
            if worker is not current:
                worker.cancel()

    async def _heartbeat(self, lease: Lease, owner: asyncio.Task):
        while True:
            await asyncio.sleep(self.config.lease_seconds / 3)
            if not self.state.heartbeat(lease, self.config.lease_seconds):
                owner.cancel()
                return

    async def _collect(self, lease: Lease) -> dict:
        # A second scope check immediately precedes the actual connection.
        reason = self.config.scope.decision(lease.address, lease.depth)
        if reason != 'allowed':
            raise CollectionError('connect_' + reason)
        session = self.session_factory(lease.address)
        commands, facts, neighbors, reasons = [], {}, [], []
        identity = Fingerprint()
        try:
            await session.open()
            probe = await session.execute('show version')
            first = self.evidence.command(lease, 'identity', 0, probe)
            commands.append({'key': 'identity', 'status': probe.status, 'attempts': [first],
                             'evidence': ['SRC-C16', 'SRC-showVersion', 'REA-identification']})
            if probe.status != 'success':
                return {'fingerprint': asdict(identity), 'outcome': 'partial', 'commands': commands,
                        'facts': facts, 'neighbors': [], 'reasons': ['identity_' + probe.status]}
            identity = fingerprint(probe.text)
            try:
                plan = order_plan(resolve_plan(identity))
            except CollectionError as exc:
                return {'fingerprint': asdict(identity), 'outcome': 'unsupported', 'commands': commands,
                        'facts': {}, 'neighbors': [], 'reasons': [exc.reason]}
            succeeded, session_valid = {'identity'}, True
            for spec in plan:
                if self.cancelled.is_set():
                    reasons.append('cancelled')
                    break
                missing = set(spec.requires) - succeeded
                if missing or not session_valid:
                    commands.append({'key': spec.key, 'status': 'skipped', 'attempts': [],
                                     'reason': 'dependency_failed' if missing else 'session_invalid',
                                     'requires': list(spec.requires)})
                    reasons.append(spec.key + '_skipped')
                    continue
                attempts, status, parsed = [], 'unsupported', None
                for ordinal, command in enumerate(spec.alternatives):
                    result = await session.execute(command)
                    attempts.append(self.evidence.command(lease, spec.key, ordinal, result))
                    status = result.status
                    if status in UNSAFE:
                        session_valid = False
                    if status == 'success':
                        if spec.parser:
                            parsed = parse(spec.parser, result.text)
                            if not parsed['recognized']:
                                status = 'parse_unknown'
                            elif parsed['unparsed_count']:
                                status = 'partial_parse'
                        break
                    # Deliberate conservative policy: only unsupported syntax permits
                    # an alternative. Authorization failure or bad framing never does.
                    if status != 'unsupported':
                        break
                commands.append({'key': spec.key, 'status': status, 'attempts': attempts,
                                 'requires': list(spec.requires), 'evidence': list(spec.evidence)})
                if status in ('success', 'partial_parse'):
                    succeeded.add(spec.key)
                    if parsed is not None:
                        facts[spec.key] = parsed
                    if spec.parser == 'lldp' and parsed and self.config.expand_neighbors:
                        neighbors = [asdict(n) for n in neighbors_from_lldp(parsed)]
                if status != 'success':
                    reasons.append(spec.key + '_' + status)
            return {'fingerprint': asdict(identity), 'outcome': 'partial' if reasons else 'complete',
                    'commands': commands, 'facts': facts, 'neighbors': neighbors, 'reasons': reasons}
        finally:
            await session.close()

    async def _worker(self):
        while not self.cancelled.is_set():
            lease = self.state.claim(self.snapshot_id, lease_seconds=self.config.lease_seconds,
                                     max_attempts=self.config.max_attempts)
            if not lease:
                status = self.state.finalize(self.snapshot_id)
                if status != 'running':
                    return
                await asyncio.sleep(0.05)
                continue
            heartbeat = asyncio.create_task(self._heartbeat(lease, asyncio.current_task()))
            try:
                started = time.monotonic()
                try:
                    # Python 3.11 wait_for can lose an external cancellation
                    # when its child completes concurrently (CPython #86296).
                    async with asyncio.timeout(self.config.device_timeout):
                        result = await self._collect(lease)
                except asyncio.TimeoutError:
                    raise CollectionError('device_deadline') from None
                if time.monotonic() - started >= self.config.device_timeout:
                    result['outcome'] = 'partial'
                    result['reasons'].append('device_deadline')
                artifact = self.evidence.device(lease, result)
                self.state.finish(lease, result['outcome'], artifact, result['neighbors'], self.config.scope)
            except asyncio.CancelledError:
                # Cancellation cannot commit success; already persisted command files survive.
                if not self.cancelled.is_set():
                    self.state.fail(lease, 'lease_lost_or_cancelled', retryable=True,
                                    max_attempts=self.config.max_attempts)
                    continue
                raise
            except CollectionError as exc:
                self.state.fail(lease, exc.reason, retryable=exc.retryable,
                                max_attempts=self.config.max_attempts)
            except (OSError, ValueError, KeyError) as exc:
                self.state.fail(lease, 'local_' + type(exc).__name__, retryable=False,
                                max_attempts=self.config.max_attempts)
            except Exception as exc:
                self.state.fail(lease, 'internal_' + type(exc).__name__, retryable=False,
                                max_attempts=self.config.max_attempts)
            finally:
                heartbeat.cancel()
                await asyncio.gather(heartbeat, return_exceptions=True)

    async def run(self) -> dict:
        if (self.output / 'manifest.json').exists():
            integrity = self.evidence.verify()
            if not integrity['ok']:
                raise CollectionError('existing_manifest_verification_failed')
        if self.state.snapshot(self.snapshot_id)['status'] == 'running':
            for seed in self.config.seeds:
                self.state.enqueue(self.snapshot_id, canonical_address(seed), self.config.scope)
            self._workers = [asyncio.create_task(self._worker()) for _ in range(self.config.concurrency)]
            try:
                results = await asyncio.gather(*self._workers, return_exceptions=True)
                unexpected = [r for r in results if isinstance(r, Exception)]
                if unexpected:
                    await self.cancel()
                    raise CollectionError('worker_internal_failure') from unexpected[0]
            except asyncio.CancelledError:
                await self.cancel()
                await asyncio.gather(*self._workers, return_exceptions=True)
            self.state.finalize(self.snapshot_id)
        report = self.evidence.build_report(self.state, self.snapshot_id)
        self.evidence.seal(report)
        from .inspector import write_inspector
        write_inspector(self.output, report)
        return report

    def close(self):
        self.state.close()
