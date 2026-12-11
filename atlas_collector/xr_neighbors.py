"""Original, bounded IOS XR neighbor-detail parsers.

Recovered-source observations establish the distinct XR record fields and
description boundaries. Primary Cisco examples establish the address-section
headings and the optional type/space/path interface form. Atlas deliberately
requires those sections instead of searching descriptions for addresses.

The supported slice is ASCII detail output, not LLDP snoop, summary tables, or
an IOS XE grammar alias. Empty output has no successful-empty interpretation.
Rows describe advertisements; they do not establish reachability or identity.
"""
from __future__ import annotations

import ipaddress
import re

from .contracts import CollectionError
from .scope import canonical_address
from .xr_support import parse_timestamp_line


MAX_TEXT = 2_000_000
MAX_LINES = 50_000
MAX_LINE = 4096
MAX_RECORDS = 4096
MAX_RECORD_LINES = 256
MAX_RECORD_CHARS = 65_536
MAX_DESCRIPTION_LINES = 64
MAX_DESCRIPTION_CHARS = 8192
MAX_ADDRESSES = 64
MAX_COMMAND_ADDRESSES = 16_384
MAX_DIAGNOSTICS = 100

_LOCAL = re.compile(r'^Local Interface *: *(.*)$')
_DEVICE = re.compile(r'^Device +ID *: *(.*)$', re.I)
_SEPARATOR = re.compile(r'^-{3,}$')
_ADDRESS = re.compile(r'^(IPv4|IPv6) +address *: *(.*)$', re.I)
_COUNT = re.compile(r'^Total entries displayed *: *([0-9]{1,9})$')
_VERSION = re.compile(r'^Version *: *(.*)$', re.I)
_CDP_END_DESCRIPTION = re.compile(
    r'^(?:advertisement +version *: *[12]|Duplex *: *(?:full|half|unknown))$', re.I)
_PLATFORM = re.compile(r'^Platform *: *(.*?), *Capabilities *: *(.*)$', re.I)
_INTERFACE_TOKEN = re.compile(r'(?=[A-Za-z0-9_.:/-]*[0-9])[A-Za-z][A-Za-z0-9_.:/-]{0,127}')
_INTERFACE_SPACED = re.compile(r'([A-Za-z][A-Za-z0-9_-]{0,63}) +([0-9][A-Za-z0-9_./:-]{0,63})')
_LEGEND_CODES = {'R': 'Router', 'B': 'Bridge', 'T': 'Telephone',
                 'C': 'DOCSIS Cable Device', 'W': 'WLAN Access Point',
                 'P': 'Repeater', 'S': 'Station', 'O': 'Other'}


def _span(number: int) -> dict:
    return {'start_line': number, 'end_line': number}


def _observation(raw: str, number: int) -> dict:
    return {'raw_line': raw, 'source_span': _span(number)}


def _scalar(value: str, maximum: int, *, empty: bool = False) -> bool:
    return ((empty or bool(value)) and len(value) <= maximum
            and all(32 <= ord(character) <= 126 for character in value))


def _interface(value: str, *, spaced: bool) -> str | None:
    """Join an explicit XR type/path pair without changing the type name."""
    if _INTERFACE_TOKEN.fullmatch(value):
        return value
    match = _INTERFACE_SPACED.fullmatch(value) if spaced else None
    if match:
        joined = ''.join(match.groups())
        return joined if _INTERFACE_TOKEN.fullmatch(joined) else None
    return None


class _Parser:
    def __init__(self, protocol: str):
        self.protocol = protocol
        self.command = 'show ' + protocol + ' neighbors detail'
        self.rows: list[dict] = []
        self.headers: list[dict] = []
        self.diagnostics: list[str] = []
        self.diagnostic_count = 0
        self.record_count = 0
        self.address_count = 0
        self.declared_count: int | None = None
        self.footer_seen = False
        self._clear()

    def _clear(self) -> None:
        self.row: dict | None = None
        self.invalid = False
        self.section: dict | None = None
        self.description = False
        self.description_lines: list[str] = []
        self.description_chars = 0
        self.record_chars = 0
        self.address_attempts = 0
        self.addresses_blocked = False
        self.seen: set[str] = set()

    def note(self, message: str, number: int | None = None) -> None:
        self.diagnostic_count += 1
        if self.row is not None:
            self.row['complete'] = False
        if len(self.diagnostics) < MAX_DIAGNOSTICS:
            prefix = f'Line {number}: ' if number is not None else ''
            # Diagnostics are bounded printable text, even for rejected lines.
            safe = ''.join(c if 32 <= ord(c) <= 126 else '?' for c in message)
            self.diagnostics.append((prefix + safe)[:512])

    def finish(self, *, drop: bool = False) -> None:
        if self.row is not None and not drop:
            required = (('local_port', 'chassis_id', 'remote_port')
                        if self.protocol == 'lldp'
                        else ('device_id', 'local_port', 'remote_port'))
            missing = [key for key in required if not self.row.get(key)]
            if missing:
                self.note('Incomplete XR ' + self.protocol.upper() + ' record: '
                          + ', '.join(missing), self.row['source_span']['start_line'])
            if not missing and not self.invalid:
                self.row['system_description'] = '\n'.join(self.description_lines)
                self.rows.append(self.row)
        self._clear()

    def barrier(self, message: str, number: int) -> None:
        # An invalid raw line inside a description cannot end that description
        # and grant authority to a field-looking line that follows it.
        was_description = self.description
        self.note(message, number)
        self.finish(drop=True)
        self.description = was_description

    def append(self, raw: str, number: int) -> bool:
        if self.row is None:
            return False
        if (len(self.row['raw_lines']) >= MAX_RECORD_LINES or
                self.record_chars + len(raw) > MAX_RECORD_CHARS):
            self.barrier('XR neighbor record exceeds retention limit', number)
            return False
        self.row['raw_lines'].append(raw)
        self.row['source_span']['end_line'] = number
        self.record_chars += len(raw)
        return True

    def begin(self, value: str, raw: str, number: int) -> bool:
        self.finish()
        if self.footer_seen:
            self.note('XR neighbor record follows a count footer', number)
            return True
        self.record_count += 1
        if self.record_count > MAX_RECORDS:
            self.note('XR neighbor record limit reached; remaining output withheld', number)
            return False
        self.row = {'protocol': self.protocol, 'command': self.command,
                    'management_addresses': [], 'entry_addresses': [],
                    'address_observations': [], 'field_provenance': {},
                    'capabilities': [], 'remote_name': None, 'complete': True,
                    'source_span': _span(number), 'raw_lines': []}
        self.append(raw, number)
        if self.protocol == 'lldp':
            normalized = _interface(value, spaced=False)
            self.assign('local_port', normalized, raw, number, required=True)
            self.row['local_port_raw'] = value
        else:
            identity = value if _scalar(value, 512) else None
            self.assign('device_id', identity, raw, number, required=True)
            self.row['remote_name'] = identity
        return True

    def assign(self, key: str, value, raw: str, number: int, *, required: bool = False) -> None:
        if key in self.seen:
            self.note('Repeated or conflicting XR field: ' + key, number)
            if required:
                self.invalid = True
            return
        self.seen.add(key)
        if value is None:
            self.note('Invalid XR field: ' + key, number)
            if required:
                self.invalid = True
            return
        self.row[key] = value
        self.row['field_provenance'][key] = _observation(raw, number)

    def start_section(self, role: str, raw: str, number: int) -> None:
        key = role + '_addresses'
        if key in self.seen:
            self.note('Repeated XR address section: ' + role, number)
            self.invalid = True
        self.seen.add(key)
        self.section = {'role': role, **_observation(raw, number)}
        self.row['field_provenance'].setdefault(key, _observation(raw, number))

    def address(self, match: re.Match, raw: str, number: int) -> None:
        if self.section is None:
            self.note('XR address outside its supported address section', number)
            return
        self.address_attempts += 1
        self.address_count += 1
        if self.addresses_blocked:
            return
        if (self.address_attempts > MAX_ADDRESSES or
                self.address_count > MAX_COMMAND_ADDRESSES):
            self.note('XR address limit reached; this record addresses withheld', number)
            self.row['management_addresses'] = []
            self.row['entry_addresses'] = []
            self.row['address_observations'] = []
            self.row['addresses_withheld'] = True
            self.addresses_blocked = True
            return
        label, value = match.groups()
        try:
            address = ipaddress.ip_address(value)
            if address.version != (4 if label.lower() == 'ipv4' else 6):
                raise ValueError('address label family mismatch')
            canonical = canonical_address(value)
            if canonical == '0.0.0.0':
                raise ValueError('unspecified IPv4 address')
        except (ValueError, CollectionError):
            self.note('Invalid XR ' + label + ' address: ' + value, number)
            return
        role = self.section['role']
        addresses = self.row[role + '_addresses']
        if canonical not in addresses:
            addresses.append(canonical)
        self.row['address_observations'].append({
            'address': canonical, 'raw_address': value,
            'address_family': 'ipv4' if ipaddress.ip_address(canonical).version == 4 else 'ipv6',
            'observed_address_family': 'ipv4' if address.version == 4 else 'ipv6',
            'label': label,
            'role': role, 'section': dict(self.section), **_observation(raw, number)})

    def start_description(self, initial: str, raw: str, number: int) -> None:
        if 'system_description' in self.seen:
            self.note('Repeated XR description section', number)
            self.invalid = True
        self.seen.add('system_description')
        self.row['field_provenance'].setdefault('system_description', _observation(raw, number))
        self.section = None
        self.description = True
        if initial:
            self.describe(initial, raw, number)

    def describe(self, line: str, raw: str, number: int) -> None:
        if self.row is None:
            return
        if (len(self.description_lines) >= MAX_DESCRIPTION_LINES or
                self.description_chars + len(line) > MAX_DESCRIPTION_CHARS):
            self.barrier('XR description exceeds retention limit', number)
            return
        self.description_lines.append(line)
        self.description_chars += len(line)
        self.row['field_provenance']['system_description']['source_span']['end_line'] = number
        # These are retained as text, with an explicit diagnostic for an
        # unterminated description that resembles a fresh structured section.
        if re.match(r'^(?:Local|Device|Management|Entry)\b', line, re.I):
            self.note('Field-looking text inside unterminated XR description', number)

    def lldp_field(self, line: str, raw: str, number: int) -> bool:
        if re.fullmatch(r'Management Addresses *:', line):
            self.start_section('management', raw, number)
            return True
        address = _ADDRESS.fullmatch(line)
        if address:
            self.address(address, raw, number)
            return True
        self.section = None
        if re.fullmatch(r'System Description *:', line):
            self.start_description('', raw, number)
            return True
        fields = ((r'Chassis +id *: *(.*)', 'chassis_id', 256, True),
                  (r'Port +id *: *(.*)', 'remote_port', 256, True),
                  (r'Port Description *: *(.*)', 'port_description', 1024, False),
                  (r'System Name *: *(.*)', 'remote_name', 512, False))
        for pattern, key, maximum, required in fields:
            match = re.fullmatch(pattern, line, re.I)
            if match:
                value = match[1]
                valid = _scalar(value, maximum, empty=not required)
                self.assign(key, value if valid else None, raw, number, required=required)
                if key == 'remote_port':
                    self.row.setdefault('remote_port_raw', value)
                return True
        match = re.fullmatch(r'(System|Enabled) Capabilities *: *([A-Z](?: *, *[A-Z])*)?', line)
        if match:
            key = 'capabilities' if match[1] == 'System' else 'enabled_capabilities'
            raw_value = match[2] or ''
            values = [value.strip().lower() for value in raw_value.split(',')] if raw_value else []
            self.assign(key, values, raw, number)
            self.row.setdefault(key + '_raw', raw_value)
            return True
        match = re.fullmatch(r'(Time remaining|Hold Time) *: *([0-9]{1,5}) seconds', line)
        if match:
            key = 'time_remaining_seconds' if match[1] == 'Time remaining' else 'hold_time_seconds'
            value = int(match[2])
            self.assign(key, value if value <= 65535 else None, raw, number)
            return True
        match = re.fullmatch(r'Peer MAC Address *: *((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})', line)
        if match:
            self.assign('peer_mac_address', match[1], raw, number)
            return True
        return False

    def cdp_field(self, line: str, raw: str, number: int) -> bool:
        if re.fullmatch(r'Entry address\(es\) *:', line):
            self.start_section('entry', raw, number)
            return True
        address = _ADDRESS.fullmatch(line)
        if address:
            self.address(address, raw, number)
            return True
        self.section = None
        version = _VERSION.fullmatch(line)
        if version:
            self.start_description(version[1], raw, number)
            return True
        for pattern, key in ((r'Interface *: *(.*)', 'local_port'),
                             (r'Port ID \(outgoing port\) *: *(.*)', 'remote_port')):
            match = re.fullmatch(pattern, line)
            if match:
                self.assign(key, _interface(match[1], spaced=True), raw, number, required=True)
                self.row.setdefault(key + '_raw', match[1])
                return True
        match = re.fullmatch(r'SysName *: *(.*)', line)
        if match:
            self.assign('system_name', match[1] if _scalar(match[1], 512, empty=True) else None,
                        raw, number)
            return True
        match = _PLATFORM.fullmatch(line)
        if match:
            platform, caps = match.groups()
            self.assign('platform', platform if _scalar(platform, 512) else None, raw, number)
            self.assign('capabilities', caps.lower().split() if _scalar(caps, 256, empty=True)
                        and re.fullmatch(r'[A-Za-z -]*', caps) else None, raw, number)
            self.row.setdefault('capabilities_raw', caps)
            return True
        match = re.fullmatch(r'Holdtime *: *([0-9]{1,5}) sec', line, re.I)
        if match:
            value = int(match[1])
            self.assign('hold_time_seconds', value if value <= 65535 else None, raw, number)
            return True
        if _CDP_END_DESCRIPTION.fullmatch(line):
            match = re.fullmatch(r'advertisement +version *: *([12])', line, re.I)
            key, value = ('advertisement_version', int(match[1])) if match else ('duplex', line.split(':', 1)[1].strip().lower())
            self.assign(key, value, raw, number)
            return True
        return False

    def result(self) -> dict:
        self.finish()
        if self.declared_count is not None and self.declared_count != len(self.rows):
            self.note('XR LLDP count mismatch: declared ' + str(self.declared_count)
                      + ', retained ' + str(len(self.rows)))
        if not self.rows and not self.diagnostic_count:
            self.note('No complete XR ' + self.protocol.upper() + ' neighbor records; empty result unknown')
        result = {'rows': self.rows, 'recognized': bool(self.rows),
                  'unparsed_lines': self.diagnostics, 'unparsed_count': self.diagnostic_count,
                  'headers': self.headers}
        if self.declared_count is not None:
            result['reported_count'] = self.declared_count
        return result


def _parse(text: str, protocol: str) -> dict:
    state = _Parser(protocol)
    if len(text) > MAX_TEXT:
        state.note('XR neighbor output exceeds text limit')
        return state.result()
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()  # A final LF is not a new observed line.
    if len(lines) > MAX_LINES:
        state.note('XR neighbor output exceeds line limit')
        return state.result()
    leading = True
    legend_remaining = 0
    legend_seen = False
    for number, raw in enumerate(lines, 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if (len(line) > MAX_LINE or
                any((ord(c) < 32 and c != '\t') or ord(c) > 126 for c in line)):
            leading = False
            state.barrier('Invalid or overlong XR raw line', number)
            continue
        line = line.strip(' \t')
        if not line:
            state.append(raw, number)
            state.description = False
            state.section = None
            continue
        if state.description:
            if protocol == 'cdp' and _CDP_END_DESCRIPTION.fullmatch(line):
                state.description = False
            else:
                if state.append(raw, number):
                    state.describe(line, raw, number)
                continue
        if leading:
            leading = False
            timestamp = parse_timestamp_line(raw, number)
            if timestamp is not None:
                state.headers.append({**timestamp, 'raw_line': raw})
                continue
        header = (_LOCAL if protocol == 'lldp' else _DEVICE).fullmatch(line)
        if header:
            legend_remaining = 0
            if not state.begin(header[1], raw, number):
                break
            continue
        boundary = re.match(r'^Local' if protocol == 'lldp' else r'^Device', line, re.I)
        if boundary:
            state.finish()
            state.note('Malformed XR ' + protocol.upper() + ' record boundary', number)
            continue
        if _SEPARATOR.fullmatch(line):
            state.finish()
            continue
        if protocol == 'lldp' and line.startswith('Total'):
            state.finish()
            if state.footer_seen:
                state.note('Repeated XR LLDP count footer', number)
            else:
                count = _COUNT.fullmatch(line)
                if count:
                    state.declared_count = int(count[1])
                    state.headers.append({'kind': 'neighbor_count', 'value': int(count[1]),
                                          **_observation(raw, number)})
                else:
                    state.note('Malformed XR LLDP count footer', number)
            state.footer_seen = True
            continue
        if protocol == 'lldp' and state.row is None and state.record_count == 0:
            if line == 'Capability codes:' and not legend_seen:
                legend_seen = True
                legend_remaining = 2
                state.headers.append({'kind': 'capability_legend', **_observation(raw, number)})
                continue
            if legend_remaining:
                parts = line.split(', ')
                if len(parts) == 4 and all(
                        len(part) > 4 and part[:1] == '(' and part[2:4] == ') '
                        and _LEGEND_CODES.get(part[1]) == part[4:] for part in parts):
                    legend_remaining -= 1
                    state.headers.append({'kind': 'capability_legend_row', **_observation(raw, number)})
                    continue
                legend_remaining = 0
        if state.row is None:
            state.note('Unsupported or orphan XR text: ' + line, number)
            continue
        if not state.append(raw, number):
            continue
        known = (state.lldp_field(line, raw, number) if protocol == 'lldp'
                 else state.cdp_field(line, raw, number))
        if not known:
            state.note('Unsupported XR record text; remaining fields detached: ' + line, number)
            state.finish()
    return state.result()


def parse_xr_lldp(text: str) -> dict:
    """Parse the bounded XR LLDP detail slice; management sections alone seed candidates."""
    return _parse(text, 'lldp')


def parse_xr_cdp(text: str) -> dict:
    """Parse the bounded XR CDP detail slice; entry sections alone seed candidates."""
    return _parse(text, 'cdp')
