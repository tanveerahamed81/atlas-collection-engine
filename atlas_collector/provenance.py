"""Bind derived observations to one command capture and device attempt.

This is an independently designed Atlas contract. It validates the relationship
between the in-memory collector records; EvidenceStore and its manifest verify
the stored bytes. No network call, file read, parser rerun or default row occurs
here. A failed input is never promoted by the presence of a stale facts object.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import PurePosixPath
import re

from .contracts import CollectionError
from .scope import canonical_address

MAX_COMMAND_RECORDS = 128
MAX_OBSERVATION_ROWS = 4096
MAX_BODY_CHARACTERS = 16_000_000
MAX_BODY_LINES = 50_000
_KEY = re.compile(r'[a-z][a-z0-9_-]{0,40}')
_SHA = re.compile(r'[0-9a-f]{64}')
_ID = re.compile(r'[0-9a-f]{32}')
_BREAK = re.compile(r'\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]')
# The XR inventory adapter fences non-LF controls before invoking inventory,
# so its retained source spans refer to the original LF-delimited body.
_SPLITLINES_PARSERS = {'interfaces', 'inventory', 'cdp', 'lldp'}


def _integer(value, minimum=0, maximum=2 ** 63 - 1):
    return type(value) is int and minimum <= value <= maximum


def _body_lines(text: str, rule: str) -> int:
    if rule == 'lf':
        return text.count('\n') + 1
    # Equivalent to len(str.splitlines()), without allocating every line of a
    # hostile body. Stop once the declared derivation budget is exceeded.
    count, end = 0, 0
    for match in _BREAK.finditer(text):
        count += 1
        end = match.end()
        if count > MAX_BODY_LINES:
            return count
    return count + (1 if end < len(text) else 0)


@dataclass(frozen=True)
class Observation:
    key: str
    state: str
    reason: str
    command_status: str | None = None
    rows: tuple = ()
    capture: dict | None = None
    diagnostics: tuple[str, ...] = ()
    line_rule: str = 'lf'
    body_line_count: int = 0

    @property
    def usable(self) -> bool:
        return self.state in ('observed', 'partial')

    def summary(self, requirement: str) -> dict:
        if requirement not in ('required', 'optional'):
            raise CollectionError('invalid_dependency_requirement')
        return {'key': self.key, 'requirement': requirement, 'state': self.state,
                'reason': self.reason, 'command_status': self.command_status,
                'row_count': len(self.rows),
                'recognized_empty': self.state == 'observed' and not self.rows,
                'capture': dict(self.capture) if self.capture is not None else None,
                'diagnostics': list(self.diagnostics)}

    def source(self, row_index: int) -> dict:
        if not self.usable or self.capture is None or not _integer(row_index, 0, len(self.rows) - 1):
            raise CollectionError('invalid_observation_row_reference')
        row = self.rows[row_index]
        if type(row) is not dict:
            raise CollectionError('invalid_observation_row')
        if 'source_span' in row and 'source_lines' in row:
            raise CollectionError('ambiguous_observation_source_span')
        if 'source_span' in row:
            span = row['source_span']
            start, end = (span.get('start_line'), span.get('end_line')) if type(span) is dict else (None, None)
        elif 'source_lines' in row:
            span = row['source_lines']
            start, end = (span.get('start'), span.get('end')) if type(span) is dict else (None, None)
        else:
            raise CollectionError('missing_observation_source_span')
        if not (_integer(start, 1, self.body_line_count) and _integer(end, start, self.body_line_count)):
            raise CollectionError('invalid_observation_source_span')
        return {**self.capture, 'row_index': row_index,
                'source_span': {'start_line': start, 'end_line': end},
                'line_rule': self.line_rule, 'line_basis': 'decoded_command_body'}


class ObservationIndex:
    """Read-only, attempt-scoped access to already collected observations.

Rows are borrowed from the collector and must not be mutated. Derived models
copy the selected values they publish. The index never caches across devices,
attempts or snapshots, and does not infer that an absent row means absence on
the device. It is an attribution check, not a cryptographic attestation.
"""

    def __init__(self, device: dict, *, snapshot_id: str, address: str, device_attempt: int):
        if (type(snapshot_id) is not str or _ID.fullmatch(snapshot_id) is None
                or type(address) is not str or not _integer(device_attempt, 1, 5)):
            raise CollectionError('invalid_observation_context')
        try:
            canonical = canonical_address(address)
        except (CollectionError, ValueError, TypeError):
            raise CollectionError('invalid_observation_context') from None
        if canonical != address:
            raise CollectionError('invalid_observation_context')
        self.snapshot_id, self.address, self.device_attempt = snapshot_id, address, device_attempt
        self._path_prefix = f'artifacts/{snapshot_id}/{hashlib.sha256(address.encode()).hexdigest()[:24]}/'
        self._device = device if type(device) is dict else {}
        self._facts = self._device.get('facts')
        records = self._device.get('commands')
        self._records = {}
        self._invalid = None
        if type(records) is not list or len(records) > MAX_COMMAND_RECORDS:
            self._invalid = 'invalid_or_excessive_command_records'
        elif any(type(record) is not dict for record in records):
            self._invalid = 'invalid_command_record'
        else:
            for record in records:
                key = record.get('key')
                if type(key) is not str or _KEY.fullmatch(key) is None:
                    self._invalid = 'invalid_command_key'
                    break
                self._records.setdefault(key, []).append(record)
        self._identity_folder = None
        if self._invalid is None:
            identity = self._records.get('identity', [])
            if (len(identity) != 1 or identity[0].get('status') != 'success'
                    or type(identity[0].get('attempts')) is not list or len(identity[0]['attempts']) != 1):
                self._invalid = 'identity_not_attributed'
            else:
                try:
                    capture = self._capture(identity[0]['attempts'][0], key='identity', ordinal=0,
                                            command='show version', status='success')
                    self._identity_folder = PurePosixPath(capture['raw_path']).parent.as_posix()
                except CollectionError:
                    self._invalid = 'identity_not_attributed'

    def _capture(self, attempt, *, key, ordinal, command, status) -> dict:
        if type(attempt) is not dict:
            raise CollectionError('invalid_capture_record')
        expected = {'key': key, 'ordinal': ordinal, 'command': command, 'status': status,
                    'snapshot_id': self.snapshot_id, 'address': self.address, 'attempt': self.device_attempt}
        for name, value in expected.items():
            if type(attempt.get(name)) is not type(value) or attempt[name] != value:
                raise CollectionError('capture_' + name + '_mismatch')
        if 'requested_command' in attempt and attempt['requested_command'] != command:
            raise CollectionError('capture_requested_command_mismatch')
        sha, size, raw_path, body = (attempt.get(k) for k in ('sha256', 'bytes', 'raw_path', 'text'))
        if type(sha) is not str or _SHA.fullmatch(sha) is None or not _integer(size, 0, 16_000_000):
            raise CollectionError('invalid_capture_identity')
        if type(body) is not str or len(body) > MAX_BODY_CHARACTERS:
            raise CollectionError('invalid_or_excessive_capture_body')
        if type(raw_path) is not str or any(ord(c) < 32 or c == '\\' for c in raw_path):
            raise CollectionError('invalid_capture_path')
        path = PurePosixPath(raw_path)
        if path.is_absolute() or path.as_posix() != raw_path or any(p in ('', '.', '..') for p in raw_path.split('/')):
            raise CollectionError('invalid_capture_path')
        parts = path.parts
        if (len(parts) != 5 or not raw_path.startswith(self._path_prefix)
                or re.fullmatch(str(self.device_attempt) + r'-[0-9a-f]{32}', parts[3]) is None
                or parts[4] != f'{key}-{ordinal}-{sha}.bin'):
            raise CollectionError('capture_attempt_path_mismatch')
        folder = path.parent.as_posix()
        if self._identity_folder is not None and folder != self._identity_folder:
            raise CollectionError('capture_lease_namespace_mismatch')
        return {'command_key': key, 'attempt_index': ordinal, 'command': command,
                'raw_path': raw_path, 'sha256': sha, 'bytes': size,
                'snapshot_id': self.snapshot_id, 'address': self.address,
                'device_attempt': self.device_attempt}

    def get(self, key: str, *, commands: tuple[str, ...], parser: str,
            max_rows: int = MAX_OBSERVATION_ROWS) -> Observation:
        if (type(key) is not str or _KEY.fullmatch(key) is None
                or type(commands) is not tuple or not 1 <= len(commands) <= 8
                or any(type(command) is not str or not command.startswith('show ') for command in commands)
                or len(set(commands)) != len(commands) or type(parser) is not str or not parser
                or not _integer(max_rows, 0, MAX_OBSERVATION_ROWS)):
            raise CollectionError('invalid_observation_request')

        def rejected(state, reason, command_status=None):
            return Observation(key, state, reason, command_status, diagnostics=(reason,))

        if self._invalid:
            return rejected('invalid', self._invalid)
        records = self._records.get(key, [])
        if not records:
            return rejected('unavailable', 'command_not_collected')
        if len(records) != 1:
            return rejected('invalid', 'ambiguous_command_records')
        record = records[0]
        status = record.get('status')
        if type(status) is not str:
            return rejected('invalid', 'invalid_command_status')
        if status not in ('success', 'partial_parse'):
            return rejected('unavailable', 'command_' + status[:64], status[:64])
        attempts = record.get('attempts')
        if type(attempts) is not list or not 1 <= len(attempts) <= len(commands):
            return rejected('invalid', 'invalid_command_attempts', status)
        try:
            capture = None
            for ordinal, attempt in enumerate(attempts):
                capture = self._capture(attempt, key=key, ordinal=ordinal, command=commands[ordinal],
                                        status='success' if ordinal == len(attempts) - 1 else 'unsupported')
        except CollectionError as exc:
            return rejected('invalid', exc.reason, status)
        facts = self._facts.get(key) if type(self._facts) is dict else None
        diagnostics = record.get('parse_diagnostics')
        if type(facts) is not dict or type(diagnostics) is not dict:
            return rejected('invalid', 'missing_parse_attribution', status)
        count = facts.get('unparsed_count')
        if (facts.get('recognized') is not True or diagnostics.get('recognized') is not True
                or diagnostics.get('parser') != parser
                or not _integer(diagnostics.get('attempt_index'), 0, len(attempts) - 1)
                or diagnostics['attempt_index'] != len(attempts) - 1
                or not _integer(count) or type(diagnostics.get('unparsed_count')) is not int
                or diagnostics['unparsed_count'] != count
                or (status == 'success') != (count == 0)):
            return rejected('invalid', 'parse_attribution_mismatch', status)
        rows = facts.get('rows')
        if type(rows) is not list or len(rows) > max_rows or any(type(row) is not dict for row in rows):
            return rejected('invalid', 'invalid_or_excessive_observation_rows', status)
        rule = 'splitlines' if parser in _SPLITLINES_PARSERS else 'lf'
        line_count = _body_lines(attempts[-1]['text'], rule)
        if line_count > MAX_BODY_LINES:
            return rejected('invalid', 'observation_body_line_budget', status)
        state = 'observed' if status == 'success' else 'partial'
        return Observation(key, state, 'attributed' if state == 'observed' else 'partial_parse',
                           status, tuple(rows), capture,
                           () if state == 'observed' else ('partial_parse',), rule, line_count)
