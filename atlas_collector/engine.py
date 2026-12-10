"""Connect discovery, fingerprinting, command plans, parsers, and durable evidence."""
from __future__ import annotations
import asyncio
from dataclasses import asdict
import json
import time
from pathlib import Path
from typing import Callable
from .config import Config
from .build_identity import capture_implementation_identity, read_run_metadata, snapshot_binding, validate_resume
from .contracts import CollectionError, DeviceSession, Fingerprint, Lease
from .evidence import EvidenceStore, atomic_write, json_bytes
from .parsers import parse, neighbors_from_lldp
from .cdp import neighbors_from_cdp
from .profiles import fingerprint, resolve_plan, order_plan
from .preparation import resolve_preparation, validate_preparation
from .scope import canonical_address
from .state import StateStore

UNSAFE = {'timeout', 'disconnected', 'limit', 'cancelled', 'desynchronized'}


class Collector:
    def __init__(self, config: Config, output: Path, session_factory: Callable[[str], DeviceSession],
                 *, mode='replay', snapshot_id: str | None = None):
        self.config, self.output, self.session_factory, self.mode = config, Path(output).resolve(), session_factory, mode
        # Compatibility checks precede mkdir, evidence creation and the SQLite
        # writer. Old or changed implementations must use a new output folder.
        self.implementation = capture_implementation_identity()
        run_path = self.output / 'run.json'
        saved = None
        if run_path.exists() or run_path.is_symlink():
            saved = read_run_metadata(self.output)
            snapshot_id = validate_resume(self.output, saved, self.implementation,
                                          config_sha256=config.digest, mode=mode, snapshot_id=snapshot_id)
        elif self.output.exists() and any(self.output.iterdir()):
            raise CollectionError('resume_metadata_missing_use_new_directory')
        self.binding_sha256 = snapshot_binding(config.digest, self.implementation['sha256'])
        self.output.mkdir(parents=True, exist_ok=True)
        self.evidence = EvidenceStore(self.output)
        self.state = StateStore(self.output / 'state.sqlite3')
        try:
            # The legacy SQLite config_hash column now holds this combined
            # binding; run/report retain the separately named configuration hash.
            self.snapshot_id = self.state.create_snapshot(self.binding_sha256, mode, snapshot_id)
            if saved is None:
                atomic_write(run_path, json_bytes({'schema_version': 2, 'snapshot_id': self.snapshot_id,
                    'config_hash': config.digest, 'mode': mode, 'implementation': self.implementation,
                    'binding_sha256': self.binding_sha256}))
        except BaseException:
            self.state.close()
            raise
        self.cancelled = asyncio.Event()
        self._workers: list[asyncio.Task] = []
        self._continuity_failure: str | None = None

    def _check_run_continuity(self, *, metadata=True):
        """Fail closed at collection/acceptance/publication boundaries.

        This checks on-disk source and run metadata, not arbitrary in-memory
        monkey patches. Once a change is observed, this collector stays stopped.
        """
        if self._continuity_failure:
            raise CollectionError(self._continuity_failure)
        try:
            current = capture_implementation_identity()
        except CollectionError:
            self._continuity_failure = 'implementation_identity_unavailable_during_collection_use_new_directory'
            raise CollectionError(self._continuity_failure) from None
        if current['sha256'] != self.implementation['sha256']:
            self._continuity_failure = 'implementation_changed_during_collection_use_new_directory'
            raise CollectionError(self._continuity_failure)
        if metadata:
            try:
                validate_resume(self.output, read_run_metadata(self.output), current,
                                config_sha256=self.config.digest, mode=self.mode, snapshot_id=self.snapshot_id)
            except CollectionError:
                self._continuity_failure = 'run_metadata_changed_during_collection_use_new_directory'
                raise CollectionError(self._continuity_failure) from None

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
        # Recheck before each new device so a detected change cannot start
        # additional sessions under the original identity.
        self._check_run_continuity()
        session = self.session_factory(lease.address)
        commands, facts, neighbors, reasons = [], {}, [], []
        identity = Fingerprint()
        try:
            await session.open()
            self._check_run_continuity(metadata=False)
            probe = await session.execute('show version')
            first = self.evidence.command(lease, 'identity', 0, probe)
            # Preserve the received bytes before refusing changed parsing code.
            self._check_run_continuity(metadata=False)
            commands.append({'key': 'identity', 'status': probe.status, 'attempts': [first],
                             'evidence': ['SRC-C16', 'SRC-showVersion', 'REA-identification']})
            if probe.status != 'success':
                return {'fingerprint': asdict(identity), 'outcome': 'partial', 'commands': commands,
                        'facts': facts, 'neighbors': [], 'reasons': ['identity_' + probe.status]}
            identity = fingerprint(probe.text)
            try:
                # Validate both stages before changing even session-local state.
                plan = order_plan(resolve_plan(identity))
                preparation = validate_preparation(resolve_preparation(identity),
                    reserved=('identity', *(spec.key for spec in plan)))
            except CollectionError as exc:
                return {'fingerprint': asdict(identity), 'outcome': 'unsupported', 'commands': commands,
                        'facts': {}, 'neighbors': [], 'reasons': [exc.reason]}
            succeeded, session_valid = {'identity'}, True
            for spec in preparation:
                if self.cancelled.is_set():
                    reasons.append('cancelled')
                    break
                record = {'key': spec.key, 'phase': 'session_preparation',
                          'attempts': [], 'requires': ['identity'],
                          'evidence': list(spec.evidence), 'applied': False,
                          # Session setup never removes terminal safety limits.
                          'bounded_pager': True}
                if not session_valid:
                    record.update(status='skipped', reason='session_invalid',
                                  continuation='session_invalid')
                    commands.append(record)
                    reasons.append(spec.key + '_skipped')
                    continue
                result = await session.execute(spec.command)
                record['attempts'].append(self.evidence.command(lease, spec.key, 0, result))
                # Capture bytes before applying the source-derived empty-response rule.
                self._check_run_continuity(metadata=False)
                status = result.status
                if status == 'success' and result.text.strip():
                    status = 'preparation_unexpected_output'
                if status in UNSAFE:
                    session_valid = False
                record.update(status=status, applied=status == 'success',
                              continuation=('session_invalid' if not session_valid else
                                            'observations' if status == 'success' else 'bounded_pager'))
                commands.append(record)
                if status != 'success':
                    reasons.append(status if status == 'preparation_unexpected_output' else
                                   spec.key + '_' + status)
                # Atlas policy: optional unsupported/denied/unconfirmed setup
                # remains visible as partial, using the existing bounded pager.
                # No fallback CLI, enable attempt, or credential change is made.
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
                    self._check_run_continuity(metadata=False)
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
                record = {'key': spec.key, 'status': status, 'attempts': attempts,
                          'requires': list(spec.requires), 'evidence': list(spec.evidence)}
                if parsed is not None:
                    # A rejected parse is still useful evidence. Keep its bounded
                    # explanation without admitting rows or satisfying dependencies.
                    record['parse_diagnostics'] = {
                        'parser': spec.parser, 'attempt_index': len(attempts) - 1,
                        'recognized': parsed['recognized'],
                        'unparsed_count': parsed['unparsed_count'],
                        'unparsed_lines': [str(line)[:512]
                                           for line in parsed['unparsed_lines'][:100]],
                    }
                commands.append(record)
                if status in ('success', 'partial_parse'):
                    succeeded.add(spec.key)
                    if parsed is not None:
                        facts[spec.key] = parsed
                    if spec.parser == 'lldp' and parsed and self.config.expand_neighbors:
                        neighbors.extend(asdict(n) for n in neighbors_from_lldp(parsed))
                    if spec.parser == 'cdp' and parsed and self.config.expand_neighbors:
                        neighbors.extend(asdict(n) for n in neighbors_from_cdp(parsed))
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
                self._check_run_continuity()
                artifact = self.evidence.device(lease, result)
                self._check_run_continuity()
                self.state.finish(lease, result['outcome'], artifact, result['neighbors'], self.config.scope)
            except asyncio.CancelledError:
                # Cancellation cannot commit success; already persisted command files survive.
                if not self.cancelled.is_set():
                    self.state.fail(lease, 'lease_lost_or_cancelled', retryable=True,
                                    max_attempts=self.config.max_attempts)
                    continue
                raise
            except CollectionError as exc:
                if self._continuity_failure:
                    await self.cancel()
                    return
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
        # Recheck in case source or run metadata changed after construction.
        current = capture_implementation_identity()
        if current['sha256'] != self.implementation['sha256']:
            raise CollectionError('implementation_changed_before_run_use_new_directory')
        validate_resume(self.output, read_run_metadata(self.output), current,
                        config_sha256=self.config.digest, mode=self.mode, snapshot_id=self.snapshot_id)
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
            if self._continuity_failure:
                raise CollectionError(self._continuity_failure)
            self.state.finalize(self.snapshot_id)
        try:
            self._check_run_continuity()
            report = self.evidence.build_report(self.state, self.snapshot_id)
            self._check_run_continuity()
        except CollectionError:
            if self._continuity_failure:
                await self.cancel()
            raise
        report['implementation'] = self.implementation
        report['configuration_sha256'] = self.config.digest
        report['snapshot']['binding_sha256'] = self.binding_sha256
        report['snapshot']['config_hash'] = self.config.digest
        self.evidence.seal(report)
        from .inspector import write_inspector
        write_inspector(self.output, report)
        return report

    def close(self):
        self.state.close()
