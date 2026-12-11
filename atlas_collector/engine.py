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
from .preparation import resolve_preparation, validate_preparation, preparation_response
from .scope import canonical_address
from .state import StateStore
from .vrf_routes import plan_vrf_routes, VRF_ROUTE_EVIDENCE

UNSAFE = {'timeout', 'disconnected', 'limit', 'cancelled', 'desynchronized', 'command_context_mismatch'}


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
        planning_done = False

        def add_vrf_plan(inventory_status, parsed=None, attempt=None, attempt_index=None, *, reason=None):
            nonlocal planning_done
            if planning_done:
                raise CollectionError('duplicate_vrf_route_plan')
            xr = identity.vendor == 'cisco' and identity.os == 'iosxr'
            if xr:
                # This profile has no VRF observation or route-command contract.
                # Never feed an XR response into the IOS XE dynamic planner.
                inventory_status, parsed, attempt, attempt_index = 'not_collected', None, None, None
                reason = 'platform_not_supported'
            generated, summary = plan_vrf_routes(enabled=self.config.collect_vrf_routes,
                max_vrf_routes=self.config.max_vrf_routes, inventory_status=inventory_status,
                inventory=parsed, inventory_attempt=attempt, inventory_attempt_index=attempt_index,
                unavailable_reason=reason)
            if xr:
                summary.update(platform='iosxr', platform_supported=False)
            commands.append({'key': 'vrf_route_plan', 'phase': 'planning',
                'status': summary['status'], 'attempts': [],
                'requires': ['identity'] if xr else ['identity', 'vrfs'],
                'evidence': ['ATLAS-XR-ROUTE-POLICY'] if xr else list(VRF_ROUTE_EVIDENCE), 'planning': summary})
            facts['vrf_route_plan'] = summary
            planning_done = True
            if summary['enabled'] and summary['status'] != 'planned':
                reasons.append('vrf_route_plan_' + summary['reason'])
            return generated

        def context_metadata(spec):
            if spec.context is None:
                return {}
            return {'context': asdict(spec.context), 'inventory_source': asdict(spec.inventory_source)}

        try:
            await session.open()
            self._check_run_continuity(metadata=False)
            probe = await session.execute('show version')
            first = self.evidence.command(lease, 'identity', 0, probe,
                requested_command='show version' if probe.command != 'show version' else None)
            # Preserve the received bytes before refusing changed parsing code.
            self._check_run_continuity(metadata=False)
            probe_status = probe.status if probe.command == 'show version' else 'command_context_mismatch'
            commands.append({'key': 'identity', 'status': probe_status, 'attempts': [first],
                             'evidence': ['SRC-C16', 'SRC-showVersion', 'REA-identification']})
            if probe_status != 'success':
                reasons.append('identity_' + probe_status)
                add_vrf_plan('not_collected', reason='identity_' + probe_status)
                return {'fingerprint': asdict(identity), 'outcome': 'partial', 'commands': commands,
                        'facts': facts, 'neighbors': [], 'reasons': reasons}
            identity = fingerprint(probe.text)
            try:
                # Validate both stages before changing even session-local state.
                plan = order_plan(resolve_plan(identity))
                if any(spec.key == 'vrf_route_plan' or spec.key.startswith('routes_vrf_') for spec in plan):
                    raise CollectionError('reserved_vrf_command_key')
                preparation = validate_preparation(resolve_preparation(identity),
                    reserved=('identity', *(spec.key for spec in plan)))
                if any(spec.key == 'vrf_route_plan' or spec.key.startswith('routes_vrf_') for spec in preparation):
                    raise CollectionError('reserved_vrf_command_key')
            except CollectionError as exc:
                reasons.append(exc.reason)
                add_vrf_plan('not_collected', reason=exc.reason)
                return {'fingerprint': asdict(identity), 'outcome': 'unsupported', 'commands': commands,
                        'facts': facts, 'neighbors': [], 'reasons': reasons}
            succeeded, session_valid = {'identity'}, True
            if identity.os == 'iosxr':
                add_vrf_plan('not_collected', reason='platform_not_supported')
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
                record['attempts'].append(self.evidence.command(lease, spec.key, 0, result,
                    requested_command=spec.command if result.command != spec.command else None))
                # Capture bytes before the platform-specific acknowledgement rule.
                self._check_run_continuity(metadata=False)
                status = result.status if result.command == spec.command else 'command_context_mismatch'
                if status == 'success':
                    acknowledgement = preparation_response(identity, result.text)
                    record['acknowledgement'] = acknowledgement
                    if not acknowledgement['accepted']:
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
            # Extend this same loop with immutable, bounded specs only after
            # the exact inventory attempt has been parsed and recorded.
            pending = list(plan)
            for spec in pending:
                if self.cancelled.is_set():
                    reasons.append('cancelled')
                    break
                missing = set(spec.requires) - succeeded
                if missing or not session_valid:
                    commands.append({'key': spec.key, 'status': 'skipped', 'attempts': [],
                                     'reason': 'dependency_failed' if missing else 'session_invalid',
                                     'requires': list(spec.requires), **context_metadata(spec)})
                    reasons.append(spec.key + '_skipped')
                    if spec.key == 'vrfs':
                        add_vrf_plan('skipped', reason='inventory_dependency_failed' if missing else 'session_invalid')
                    continue
                attempts, status, parsed = [], 'unsupported', None
                for ordinal, command in enumerate(spec.alternatives):
                    self._check_run_continuity(metadata=False)
                    result = await session.execute(command)
                    attempts.append(self.evidence.command(lease, spec.key, ordinal, result,
                        context=spec.context, inventory_source=spec.inventory_source,
                        requested_command=command if result.command != command else None))
                    self._check_run_continuity(metadata=False)
                    status = result.status
                    if result.command != command:
                        status = 'command_context_mismatch'
                        session_valid = False
                    if status in UNSAFE:
                        session_valid = False
                    if status == 'success':
                        if spec.parser:
                            parsed = (parse(spec.parser, result.text, context=spec.context) if spec.context is not None
                                      else parse(spec.parser, result.text))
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
                          'requires': list(spec.requires), 'evidence': list(spec.evidence),
                          **context_metadata(spec)}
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
                        if spec.inventory_source is not None:
                            parsed['inventory_source'] = asdict(spec.inventory_source)
                            for row in parsed['rows']:
                                row['inventory_source'] = asdict(spec.inventory_source)
                        facts[spec.key] = parsed
                    if spec.parser in ('lldp', 'xr_lldp') and parsed and self.config.expand_neighbors:
                        neighbors.extend(asdict(n) for n in neighbors_from_lldp(parsed))
                    if spec.parser in ('cdp', 'xr_cdp') and parsed and self.config.expand_neighbors:
                        neighbors.extend(asdict(n) for n in neighbors_from_cdp(parsed))
                if status != 'success':
                    reasons.append(spec.key + '_' + status)
                if spec.key == 'vrfs':
                    generated = add_vrf_plan(status, parsed, attempts[-1] if attempts else None,
                                             len(attempts) - 1 if attempts else None)
                    # Generated identifiers cannot collide with reviewed
                    # static keys, preparation keys, or prior observations.
                    generated = order_plan(generated, satisfied=('identity', *(item.key for item in plan)))
                    pending.extend(generated)
            if not planning_done:
                add_vrf_plan('not_collected', reason='cancelled' if self.cancelled.is_set() else 'inventory_not_collected')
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
                self._check_run_continuity()
                # Derived features consume existing captures only. Preserve the
                # base fingerprint, facts and command order in their own fields.
                from .models import derive_models
                result['derivations'] = derive_models(result, snapshot_id=lease.snapshot_id,
                    address=lease.address, device_attempt=lease.attempt)
                if result['derivations']['status'] == 'partial':
                    result['outcome'] = 'partial'
                    result['reasons'].extend('derived_' + feature['key'] + '_' + feature['status']
                        for feature in result['derivations']['features']
                        if feature['status'] in ('partial', 'blocked'))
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
