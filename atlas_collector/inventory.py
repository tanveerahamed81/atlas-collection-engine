"""Original parser for the bounded IOS XE ``show inventory`` record format.

The command, labels, and optional split serial line are supported by retained
source evidence. This implementation is independent and deliberately requires
a complete record frame. Blank output has no established empty-success grammar.
Explicit blank values remain unknown; a component need not advertise a serial
number to be an observation. Interface-like names are preserved verbatim.

No device identity is replaced by an inventory component. The caller retains
the raw transcript and the inclusive, one-based ``source_span`` for each row.
"""
from __future__ import annotations

import re


_HEADER = re.compile(
    r'^NAME\s*:\s*(?P<name>"[^"]*"|[^",]*?)'
    r'(?:\s*,\s*|\s+)DESCR\s*:\s*(?P<description>"[^"]*"|[^"]*)$', re.I)
_PART_FIELDS = (
    r'^PID\s*:\s*(?P<product_id>[A-Za-z0-9_./+=-]*)'
    r'(?:\s*,\s*|\s+)VID\s*:\s*(?P<version_id>[A-Za-z0-9_./-]*)')
_COMBINED = re.compile(
    _PART_FIELDS + r'(?:\s*,\s*|\s+)SN\s*:\s*(?P<serial_number>.*)$', re.I)
_PARTS = re.compile(_PART_FIELDS + r'\s*$', re.I)
_SERIAL = re.compile(r'^SN\s*:\s*(?P<serial_number>.*)$', re.I)
_PART_PREFIX = re.compile(r'^(?:PID|VID|SN)', re.I)
_STRUCTURAL_LABEL = re.compile(r'\b(?:NAME|DESCR|PID|VID|SN)\s*:', re.I)
_NAME_CHASSIS = re.compile(r'^Switch\s*([0-9]+)\s*(?:System|chassis)?$', re.I)
_DESCRIPTION_CHASSIS = re.compile(
    r'^Chassis\s+([0-9]+)\b.*\bChassis\s+System\b', re.I)


def _value(raw: str) -> str | None:
    value = raw.strip()
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1].strip()
    return value or None


def _valid(value: str | None, limit: int) -> bool:
    return value is None or (len(value) <= limit and
                             not any(ord(c) < 32 or ord(c) == 127 for c in value))


def parse_inventory(text: str) -> dict:
    """Return complete named component observations and bounded diagnostics.

    ``NAME`` and ``DESCR`` must share a header. ``PID`` and ``VID`` must share
    the next field line, with ``SN`` there or on a separate following line.
    Each label must be present, but explicitly blank description/product/
    version/serial values become ``None``. A new or malformed header fences
    the preceding record; unrelated text also ends the current frame.

    Repeated or conflicting part fields invalidate that record. Valid sibling
    records survive, with diagnostics preventing a clean command result at the
    engine boundary. At most 100 diagnostic strings of 512 characters each are
    retained, while ``unparsed_count`` includes every diagnostic.
    """
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    current: dict | None = None
    observed_parts: dict[tuple[str, str], dict[str, set[str]]] = {}
    parts_seen = False
    serial_seen = False
    invalid_record = False

    def note(message: str, line_number: int | None = None) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            prefix = f'Line {line_number}: ' if line_number is not None else ''
            diagnostics.append((prefix + message)[:512])

    def chassis_id(row: dict) -> int | None:
        matches = [_NAME_CHASSIS.fullmatch(row['name']),
                   _DESCRIPTION_CHASSIS.match(row['description'] or '')]
        identifiers = [match.group(1) for match in matches if match]
        if any(len(value) > 9 for value in identifiers):
            note('Inventory chassis index exceeds the supported range',
                 row['source_span']['start_line'])
            return None
        values = {int(value) for value in identifiers}
        if len(values) > 1:
            note('Conflicting inventory chassis indices in name and description',
                 row['source_span']['start_line'])
            return None
        return next(iter(values)) if values else None

    def flush() -> None:
        nonlocal current, parts_seen, serial_seen, invalid_record
        if current is not None:
            missing = []
            if not current['name']:
                missing.append('nonblank NAME')
            if not parts_seen:
                missing.append('PID/VID labels')
            if not serial_seen:
                missing.append('SN label')
            if missing:
                note('Incomplete inventory record: ' + ', '.join(missing),
                     current['source_span']['start_line'])
            if not missing and not invalid_record:
                current['chassis_id'] = chassis_id(current)
                if current['serial_number'] is not None:
                    identity = (current['name'], current['serial_number'])
                    previous = observed_parts.setdefault(identity, {})
                    for key in ('product_id', 'version_id'):
                        value = current[key]
                        if value is None:
                            continue
                        values = previous.setdefault(key, set())
                        if values and value not in values:
                            note('Conflicting inventory ' + key +
                                 ' for the same component name and serial',
                                 current['source_span']['start_line'])
                        values.add(value)
                rows.append(current)
        current = None
        parts_seen = serial_seen = invalid_record = False

    def set_serial(raw: str, line_number: int) -> None:
        nonlocal serial_seen, invalid_record
        if serial_seen:
            note('Repeated inventory SN field', line_number)
            invalid_record = True
            return
        serial_seen = True
        value = raw.strip() or None
        # Commas and quotes are structural delimiters in the supported frame,
        # not serial-number syntax. Do not absorb another field as a serial.
        if (not _valid(value, 256) or
                (value and (any(c in value for c in ',"') or
                            _STRUCTURAL_LABEL.search(value)))):
            note('Invalid inventory serial field', line_number)
            invalid_record = True
        else:
            current['serial_number'] = value

    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if len(line) > 4096:
            if current is not None and _PART_PREFIX.match(line):
                invalid_record = True
            note('Inventory line exceeds the supported length', line_number)
            flush()
            continue
        header = _HEADER.fullmatch(line)
        if header:
            flush()
            name, description = (_value(header.group(key))
                                 for key in ('name', 'description'))
            current = {'name': name, 'description': description,
                       'product_id': None, 'version_id': None,
                       'serial_number': None, 'chassis_id': None,
                       'source_span': {'start_line': line_number, 'end_line': line_number}}
            if not _valid(name, 512) or not _valid(description, 2048):
                note('Invalid inventory name or description', line_number)
                invalid_record = True
            for key, value in (('name', name), ('description', description)):
                if (not header.group(key).lstrip().startswith('"') and
                        value and _STRUCTURAL_LABEL.search(value)):
                    note('Ambiguous repeated label in unquoted inventory ' + key, line_number)
                    invalid_record = True
            continue

        combined = _COMBINED.fullmatch(line)
        parts = combined or _PARTS.fullmatch(line)
        serial = None if parts else _SERIAL.fullmatch(line)
        if parts or serial:
            if current is None:
                note('Inventory fields outside a valid NAME/DESCR record', line_number)
                continue
            current['source_span']['end_line'] = line_number
            if parts:
                if parts_seen:
                    note('Repeated inventory PID/VID fields', line_number)
                    invalid_record = True
                    continue
                parts_seen = True
                for key in ('product_id', 'version_id'):
                    value = _value(parts.group(key))
                    if not _valid(value, 256):
                        note('Invalid inventory ' + key, line_number)
                        invalid_record = True
                    else:
                        current[key] = value
                if combined:
                    set_serial(combined.group('serial_number'), line_number)
            else:
                if not parts_seen:
                    note('Inventory SN appears before PID/VID fields', line_number)
                    invalid_record = True
                set_serial(serial.group('serial_number'), line_number)
            continue

        # An unsupported line is a barrier, so its following fields cannot
        # complete a prior header. A malformed part line additionally invalidates
        # the active record instead of preserving a contradictory observation.
        if current is not None and _PART_PREFIX.match(line):
            invalid_record = True
            note('Malformed inventory part field', line_number)
        else:
            note('Unrecognized inventory line: ' + line, line_number)
        flush()

    flush()
    return {'rows': rows, 'recognized': bool(rows), 'unparsed_lines': diagnostics,
            'unparsed_count': diagnostic_count}
