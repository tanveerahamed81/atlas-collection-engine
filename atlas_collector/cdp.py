"""Original parser for the bounded IOS XE CDP detail format.

The command and record boundaries are informed by retained source evidence;
this implementation and its synthetic fixtures are independent. A valid row
needs a device ID, a local interface, and an outgoing port ID. Incomplete
records and unrecognized output remain visible through parse diagnostics.

Only addresses within explicit Entry/Management address sections can become
discovery candidates. Version text is descriptive, including address-looking
lines inside it. The zero-count grammar is an Atlas policy, not a statement
about every IOS XE release. No device or hostname is contacted by this module.
"""
from __future__ import annotations

import ipaddress
import re

from .contracts import CollectionError, Neighbor
from .parsers import canonical_interface
from .scope import canonical_address


_DEVICE = re.compile(r'^Device\s+ID\s*:\s*(.*)$', re.I)
# A torn or misspelled record label is still a boundary. Restricting this to
# a complete word would allow later fields to attach to the previous record.
_DEVICE_PREFIX = re.compile(r'^Device', re.I)
_INTERFACE = re.compile(
    r'^Interface\s*:\s*([^,]*),\s*Port\s+ID\s*\(outgoing\s+port\)\s*:\s*(.*)$', re.I)
_ADDRESS_SECTION = re.compile(r'^(Entry|Management)\s+address\(es\)\s*:\s*$', re.I)
_ADDRESS = re.compile(r'^(IP|IPv4|IPv6)\s+address\s*:\s*(\S+)(?:\s+\([^)]+\))?\s*$', re.I)
_COUNT = re.compile(r'^Total\s+cdp\s+entries\s+displayed\s*:\s*(\d+)\s*$', re.I)
_COUNT_PREFIX = re.compile(r'^Total\s+cdp\s+entries\s+displayed\b', re.I)
_PLATFORM = re.compile(r'^Platform\s*:\s*(.*?),\s*Capabilities\s*:\s*(.*)$', re.I)
_VERSION = re.compile(r'^Version\s*:\s*(.*)$', re.I)
_SLOT_PORT = re.compile(r'^Slot\s*:\s*(\d+)\s*,\s*Port\s*:\s*(\d+)\s*$', re.I)
_SEPARATOR = re.compile(r'^[-=]{3,}$')
# These are recognized record metadata, but are not normalized in this slice.
# A Version section ends only at an explicit protocol metadata boundary (or
# the next record/footer), never at an arbitrary address-looking line.
_METADATA = re.compile(
    r'^(?:advertisement\s+version\s*:\s*\d+|'
    r'Duplex\s*:\s*(?:full|half|unknown)|'
    r'Native\s+VLAN\s*:\s*\d+|'
    r'VTP\s+Management\s+Domain\s*:.*|'
    r'Holdtime\s*:\s*\d+\s*sec(?:onds)?|'
    r'(?:Power\s+drawn|Power\s+available|Power\s+request\s+id|'
    r'Power\s+management\s+id|Power\s+request\s+levels\s+are|'
    r'MTU|Trust\s+Bitmap|Untrusted\s+port\s+CoS)\s*:.*)$', re.I)


def parse_cdp(text: str) -> dict:
    """Return the shared parser envelope, with complete CDP records only.

    ``unparsed_count`` counts diagnostics, including incomplete records and
    count mismatches. At most 100 diagnostic strings of 512 characters each
    are retained. ``source_span`` uses inclusive, one-based input line numbers.
    A row can survive an invalid optional address, while the diagnostic makes
    the command a partial parse at the calling engine boundary.
    """
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    current: dict | None = None
    invalid_record = False
    section: str | None = None
    version_lines: list[str] = []
    declared_count: int | None = None
    footer_seen = False

    def note(message: str, line_number: int | None = None) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            prefix = f'Line {line_number}: ' if line_number is not None else ''
            diagnostics.append((prefix + message)[:512])

    def flush() -> None:
        nonlocal current, invalid_record, section, version_lines
        if current is not None:
            required = ('device_id', 'local_port', 'remote_port')
            missing = [key for key in required if not current.get(key)]
            if missing:
                note('Incomplete CDP neighbor record: ' + ', '.join(missing),
                     current['source_span']['start_line'])
            if not missing and not invalid_record:
                current['system_description'] = '\n'.join(version_lines).strip()
                current.setdefault('capabilities', [])
                rows.append(current)
        current, invalid_record, section, version_lines = None, False, None, []

    def assign(key: str, value, line_number: int, *, required: bool = False) -> None:
        nonlocal invalid_record
        if key in current and current[key] != value:
            note('Conflicting CDP field: ' + key, line_number)
            if required:
                invalid_record = True
        else:
            current[key] = value

    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        device = _DEVICE.fullmatch(line)
        if device and section != 'version':
            flush()
            if footer_seen:
                note('CDP record follows a count footer', line_number)
            identity = device.group(1).strip()
            current = {
                'device_id': identity,
                'remote_name': identity or None,
                'management_addresses': [],
                'entry_addresses': [],
                'source_span': {'start_line': line_number, 'end_line': line_number},
            }
            if len(identity) > 512 or any(ord(c) < 32 or ord(c) == 127 for c in identity):
                note('Invalid CDP device ID', line_number)
                invalid_record = True
            continue
        if section != 'version' and _DEVICE_PREFIX.match(line):
            # A malformed new-record header must not let its later address
            # section attach to the preceding otherwise-complete neighbor.
            flush()
            note('Malformed CDP device header', line_number)
            continue
        if _SEPARATOR.fullmatch(line):
            flush()
            continue
        count = _COUNT.fullmatch(line)
        if count or _COUNT_PREFIX.match(line):
            flush()
            if footer_seen:
                note('Repeated CDP count footer', line_number)
            footer_seen = True
            if count:
                value = count.group(1)
                if len(value) > 9:
                    note('Invalid CDP count', line_number)
                elif declared_count is None:
                    declared_count = int(value)
                elif declared_count != int(value):
                    note('Conflicting CDP count', line_number)
            else:
                note('Invalid CDP count footer', line_number)
            continue
        if current is None:
            note(line, line_number)
            continue
        current['source_span']['end_line'] = line_number

        if _METADATA.fullmatch(line):
            section = None
            continue
        if section == 'version':
            # Free-form Version text can contain strings resembling fields.
            # It is retained as description but never used as an address source.
            if _ADDRESS_SECTION.fullmatch(line):
                note('Address section inside unterminated CDP Version text', line_number)
            version_lines.append(line)
            continue
        version = _VERSION.fullmatch(line)
        if version:
            if version_lines:
                note('Repeated CDP Version section', line_number)
            section = 'version'
            if version.group(1).strip():
                version_lines.append(version.group(1).strip())
            continue
        address_section = _ADDRESS_SECTION.fullmatch(line)
        if address_section:
            section = address_section.group(1).lower()
            continue
        address = _ADDRESS.fullmatch(line)
        if address:
            if section not in ('entry', 'management'):
                note('CDP address outside an address section', line_number)
                continue
            try:
                parsed = ipaddress.ip_address(address.group(2))
                expected_version = 6 if address.group(1).lower() == 'ipv6' else 4
                if parsed.version != expected_version:
                    raise ValueError('address family differs from label')
                value = canonical_address(address.group(2))
            except (ValueError, CollectionError):
                note('Invalid CDP address: ' + address.group(2), line_number)
                continue
            addresses = current[section + '_addresses']
            if value not in addresses:
                addresses.append(value)
            continue
        # A field outside the address grammar closes the address section.
        section = None
        interface = _INTERFACE.fullmatch(line)
        if interface:
            local, remote = (part.strip() for part in interface.groups())
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.:/-]{0,127}', local):
                note('Invalid CDP local interface', line_number)
                invalid_record = True
                continue
            if not remote or len(remote) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in remote):
                note('Invalid CDP outgoing port ID', line_number)
                invalid_record = True
                continue
            slot = _SLOT_PORT.fullmatch(remote)
            normalized_remote = f'{slot.group(1)}:{slot.group(2)}' if slot else canonical_interface(remote)
            assign('local_port', canonical_interface(local), line_number, required=True)
            assign('remote_port', normalized_remote, line_number, required=True)
            assign('remote_port_raw', remote, line_number, required=True)
            continue
        if re.match(r'^Interface', line, re.I):
            note('Malformed CDP interface/port field', line_number)
            invalid_record = True
            continue
        platform = _PLATFORM.fullmatch(line)
        if platform:
            value, capability_text = (part.strip() for part in platform.groups())
            assign('platform', value, line_number)
            # Keep the advertised capability text as well as a small token list;
            # no inference about remote device class is made here.
            assign('capabilities_raw', capability_text, line_number)
            assign('capabilities', capability_text.lower().split(), line_number)
            continue
        note(line, line_number)
    flush()
    recognized = bool(rows)
    if declared_count is not None:
        if declared_count != len(rows):
            note(f'CDP count mismatch: declared {declared_count}, parsed {len(rows)}')
        elif declared_count == 0 and diagnostic_count == 0:
            recognized = True
    return {'rows': rows, 'recognized': recognized, 'unparsed_lines': diagnostics,
            'unparsed_count': diagnostic_count}


def neighbors_from_cdp(parsed: dict, *, limit: int = 1000) -> list[Neighbor]:
    """Emit unique literal candidates from labeled CDP address sections.

    Addresses in both sections remain separately attributed in their source
    row, even when the same address becomes one queue candidate. Scope,
    recursion depth, and work budgets are applied by the caller. Deduplication
    here is within CDP only; the caller retains independent LLDP observations.
    """
    neighbors, seen = [], set()
    if limit <= 0:
        return neighbors
    for row in parsed['rows']:
        for key in ('management_addresses', 'entry_addresses'):
            for value in row.get(key, []):
                try:
                    address = canonical_address(value)
                except CollectionError:
                    continue
                if address not in seen:
                    seen.add(address)
                    neighbors.append(Neighbor(address, 'cdp', 'cdp', row.get('remote_name'),
                                              row.get('local_port'), row.get('remote_port')))
                    if len(neighbors) >= limit:
                        return neighbors
    return neighbors
