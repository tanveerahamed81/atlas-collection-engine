"""Original, bounded IOS XE VRF inventory parser.

The supported contract is a VRF header, optional ID/RD, an interface section,
and IPv4/IPv6 or explicitly unscoped route-target observations. Names remain
opaque, case-sensitive observations: they are never commands, global keys, or
evidence of forwarding. An RD is not a unique VRF identifier.

Only a wholly consumed, nonempty collection is complete. No exact empty-output
or empty-list grammar was established in the recovered source, so neither
blank text nor absence-like tokens establish an empty inventory or collection.
"""
from __future__ import annotations

import ipaddress
import re

from .parsers import canonical_interface


_MAX_INPUT = 2_000_000
_MAX_LINES = 50_000
_MAX_LINE = 4096
_MAX_RECORDS = 4096
_MAX_NAME = 256
_MAX_VALUE = 128
_MAX_VALUES = 4096
_MAX_TOTAL_VALUES = 65_536
_MAX_AFIS = 64
_MAX_TOTAL_AFIS = 4096
_MAX_RAW_LINES = 64
_MAX_COLLECTION_TEXT = 16_384
_HEADER = re.compile(
    r'^VRF[ \t]+(?P<name>\S+?)(?:[ \t]+\(VRF[ \t]+Id[ \t]*=[ \t]*'
    r'(?P<id>[0-9]+)\))?[ \t]*;[ \t]*default[ \t]+RD(?:[ \t]+(?P<rd>.*))?$', re.I)
_TABLE_ID = re.compile(r'^VRF[ \t]+Table[ \t]+ID[ \t]*=[ \t]*(.*)$', re.I)
_AFI = re.compile(r'^Address family (IPV[46])(?:[ \t]+Unicast)?[ \t]+\([^()]{0,256}\):?$', re.I)
_AFI_LIKE = re.compile(r'^Address[ \t]+family\b', re.I)
_INTERFACES = re.compile(r'^Interfaces[ \t]*:[ \t]*$', re.I)
_TARGETS = re.compile(r'^(Import|Export)[ \t]+VPN[ \t]+route-target[ \t]+communities(?:[ \t]+(.*))?$', re.I)
_TARGET_LIKE = re.compile(r'^(?:Import|Export)[ \t]+VPN[ \t]+route-target\b', re.I)
_INTERFACE = re.compile(r'[A-Za-z][A-Za-z-]*[0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?(?::[0-9]+)?')
_PAIR = re.compile(r'([0-9]+|[0-9]{1,3}(?:\.[0-9]{1,3}){3}):([0-9]+)')


def _collection() -> dict:
    return {'state': 'unobserved', 'values': None, 'raw': [],
            'complete': False, 'observed_count': 0}


def _number(raw: str) -> int | None:
    if not raw or len(raw) > 10 or not raw.isascii() or not raw.isdigit():
        return None
    number = int(raw)
    return number if number <= 2 ** 32 - 1 else None


def _pair(raw: str) -> bool:
    """A bounded string grammar, not a claim about RD/RT protocol validity."""
    if len(raw) > _MAX_VALUE:
        return False
    match = _PAIR.fullmatch(raw)
    if not match or _number(match[2]) is None:
        return False
    if '.' not in match[1]:
        return _number(match[1]) is not None
    try:
        ipaddress.IPv4Address(match[1])
    except ValueError:
        return False
    return True


def parse_vrfs(text: str) -> dict:
    """Preserve partial records, section boundaries, duplicates, and unknowns.

    ``address_families`` contains observed sections, not an exhaustive capability
    list. Unscoped targets use ``unspecified`` and never imply IPv4 or IPv6.
    An unknown AFI or sibling section fences target attribution. Internal
    ``__Platform_`` records are omitted visibly and do not prove an empty result.

    Collection ``observed_count`` counts encountered tokens, including rejected
    ones; bounded ``raw`` keeps evidence even when values are unknown. The enum
    reserves ``explicit_none`` for a future proven grammar but does not emit it.
    """
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    current: dict | None = None
    current_af: dict | None = None
    pending: dict | None = None
    af_fenced = False
    blocked_indent: int | None = None
    internal = False
    skipped_internal = 0
    total_values = 0
    total_afis = 0
    record_limit = False
    seen_scalars: dict[str, tuple[object, str]] = {}
    histories: dict[str, dict] = {}

    def note(message: str, number: int | None = None) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            prefix = f'Line {number}: ' if number is not None else ''
            diagnostics.append((prefix + message)[:512])

    def result() -> dict:
        return {'rows': rows, 'recognized': bool(rows) and not record_limit,
                'unparsed_lines': diagnostics, 'unparsed_count': diagnostic_count,
                'skipped_internal_count': skipped_internal}

    if len(text) > _MAX_INPUT:
        note('VRF input exceeds the supported character budget')
        return result()
    lines = text.split('\n')
    if len(lines) > _MAX_LINES:
        note('VRF input exceeds the supported line budget')
        return result()

    def conflict(key: str, number: int) -> None:
        if key not in current['conflicting_fields']:
            current['conflicting_fields'].append(key)
        note('Conflicting VRF observation: ' + key, number)

    def scalar(key: str, value: object, raw: str, number: int) -> None:
        if key in seen_scalars:
            previous, old_raw = seen_scalars[key]
            if previous != value or (value is None and old_raw != raw):
                conflict(key, number)
                current[key] = None
                current[key + '_raw'] = None
                seen_scalars[key] = (None, '')
            return
        seen_scalars[key] = (value, raw)
        current[key], current[key + '_raw'] = value, raw[:_MAX_VALUE]

    def raw_append(parts: list[str], line: str) -> None:
        remaining = _MAX_COLLECTION_TEXT - sum(map(len, parts))
        if remaining > 0 and len(parts) < _MAX_RAW_LINES:
            parts.append(line[:min(512, remaining)])

    def finish_collection() -> None:
        nonlocal pending
        if pending is None:
            return
        invalid = pending['invalid'] or not pending['count']
        value = {'state': 'unknown' if invalid else 'observed',
                 'values': None if invalid else pending['values'],
                 'raw': pending['raw'], 'complete': not invalid,
                 'observed_count': pending['count']}
        if invalid:
            note('Incomplete or unsupported VRF ' + pending['key'] + ' collection', pending['line'])
        target, key = pending['target'], pending['key']
        previous = target[key]
        if previous['state'] != 'unobserved':
            same = (previous['complete'] and value['complete'] and
                    set(previous['values']) == set(value['values']))
            merged_raw = previous['raw'][:]
            for part in value['raw']:
                raw_append(merged_raw, part)
            value['raw'] = merged_raw
            value['observed_count'] += previous['observed_count']
            if not same:
                value.update(state='unknown', values=None, complete=False)
                prefix = ('address_families.' + target['family'] + '.') if 'family' in target else ''
                conflict(prefix + key, pending['line'])
        target[key] = value
        pending = None

    def add_tokens(line: str) -> bool:
        nonlocal total_values
        grammar_valid = True
        raw_append(pending['raw'], line)
        pending['text_size'] += len(line)
        pending['line_count'] += 1
        tokens = line.split()
        pending['count'] += len(tokens)
        if (pending['count'] > _MAX_VALUES or pending['text_size'] > _MAX_COLLECTION_TEXT or
                pending['line_count'] > _MAX_RAW_LINES):
            pending['invalid'] = True
        for token in tokens:
            if pending['key'] == 'interfaces':
                valid = len(token) <= _MAX_VALUE and _INTERFACE.fullmatch(token) is not None
                value = canonical_interface(token) if valid else None
            else:
                valid = token.startswith('RT:') and _pair(token[3:])
                value = token if valid else None
            if not valid:
                grammar_valid = False
                pending['invalid'] = True
            if valid and not pending['invalid']:
                if total_values >= _MAX_TOTAL_VALUES:
                    pending['invalid'] = True
                else:
                    total_values += 1
                    pending['values'].append(value)
        return grammar_valid

    def start_collection(target: dict, key: str, number: int, indent: int) -> None:
        nonlocal pending
        pending = {'target': target, 'key': key, 'line': number, 'indent': indent,
                   'values': [], 'raw': [], 'count': 0, 'invalid': False,
                   'text_size': 0, 'line_count': 0}

    def finish_af(number: int) -> None:
        nonlocal current_af
        if current_af is not None:
            current_af['source_span']['end_line'] = max(
                current_af['source_span']['start_line'], number)
        current_af = None

    def make_af(family: str, number: int) -> dict | None:
        nonlocal total_afis
        if len(current['address_families']) >= _MAX_AFIS or total_afis >= _MAX_TOTAL_AFIS:
            note('VRF address-family observations exceed the supported budget', number)
            return None
        family_row = {'family': family, 'import_targets': _collection(),
                      'export_targets': _collection(),
                      'source_span': {'start_line': number, 'end_line': number}}
        current['address_families'].append(family_row)
        total_afis += 1
        return family_row

    def flush(number: int) -> None:
        nonlocal current, seen_scalars, record_limit
        finish_collection()
        finish_af(number)
        if current is None:
            return
        current['source_span']['end_line'] = max(current['source_span']['start_line'], number)
        if len(rows) >= _MAX_RECORDS:
            record_limit = True
            note('VRF record count exceeds the supported budget', current['source_span']['start_line'])
            current = None
            return
        history = histories.setdefault(current['name'], {'rows': [], 'fields': {}})
        if history['rows']:
            current['duplicate_name'] = True
            for old in history['rows']:
                old['duplicate_name'] = True
            note('Repeated VRF name retained as a separate observation: ' + current['name'],
                 current['source_span']['start_line'])
        facts = [(key, current[key]) for key in ('vrf_id', 'route_distinguisher')
                 if current[key] is not None]
        if current['interfaces']['complete']:
            facts.append(('interfaces', tuple(sorted(set(current['interfaces']['values'])))))
        for family in current['address_families']:
            for direction in ('import_targets', 'export_targets'):
                collection = family[direction]
                if collection['complete']:
                    facts.append(('address_families.' + family['family'] + '.' + direction,
                                  tuple(sorted(set(collection['values'])))))
        for key, value in facts:
            previous = history['fields'].get(key)
            if previous is None:
                history['fields'][key] = {'value': value, 'rows': [current], 'conflict': False}
            else:
                if previous['value'] != value:
                    previous['conflict'] = True
                if previous['conflict']:
                    conflict(key, current['source_span']['start_line'])
                    for old in previous['rows']:
                        if key not in old['conflicting_fields']:
                            old['conflicting_fields'].append(key)
                if not previous['rows'] or previous['rows'][-1] is not current:
                    previous['rows'].append(current)
        history['rows'].append(current)
        rows.append(current)
        current = None
        seen_scalars = {}

    for number, original in enumerate(lines, 1):
        raw = original.removesuffix('\r')
        line = raw.strip(' \t')
        indent = len(raw) - len(raw.lstrip(' \t'))
        if len(raw) > _MAX_LINE or any(ord(char) < 32 and char != '\t' or ord(char) == 127 for char in raw):
            if pending is not None:
                pending['invalid'] = True
            flush(number - 1)
            internal = False
            af_fenced = True
            note('Oversized or control-bearing VRF line fences the record', number)
            continue
        if not line:
            finish_collection()
            continue
        header = _HEADER.fullmatch(line)
        if header:
            flush(number - 1)
            internal = False
            if indent:
                note('Indented VRF header is outside the supported record grammar', number)
                continue
            name = header['name']
            if len(name) > _MAX_NAME:
                note('VRF name exceeds the supported length', number)
                continue
            if name.lower().startswith('__platform_'):
                internal = True
                skipped_internal += 1
                note('Internal platform VRF omitted: ' + name, number)
                continue
            current = {'name': name, 'vrf_id': None, 'vrf_id_raw': None,
                       'route_distinguisher': None, 'route_distinguisher_raw': None,
                       'interfaces': _collection(), 'address_families': [],
                       'source_span': {'start_line': number, 'end_line': number},
                       'conflicting_fields': [], 'duplicate_name': False}
            af_fenced, blocked_indent = False, None
            if header['id'] is not None:
                value = _number(header['id'])
                scalar('vrf_id', value, header['id'], number)
                if value is None:
                    note('VRF ID is outside the supported unsigned 32-bit range', number)
            if header['rd'] is not None:
                rd, separator, tail = header['rd'].partition(';')
                rd = rd.strip()
                value = rd if _pair(rd) else None
                scalar('route_distinguisher', value, rd, number)
                if value is None:
                    note('Unrecognized or unsupported route distinguisher: ' + rd, number)
                if separator:
                    note('Unmodeled VRF header suffix: ' + tail.strip(), number)
            continue
        table_id = _TABLE_ID.fullmatch(line)
        if re.match(r'^VRF\b', line, re.I) and table_id is None and not re.match(r'^VRF[ \t]+label\b', line, re.I):
            flush(number - 1)
            internal = False
            af_fenced = True
            note('Malformed or unsupported VRF header: ' + line, number)
            continue
        if internal:
            continue
        if current is None:
            note('Line outside a supported VRF record: ' + line, number)
            continue
        if _AFI_LIKE.match(line):
            finish_collection()
            finish_af(number - 1)
            matched = _AFI.fullmatch(line)
            if indent or blocked_indent is not None and indent > blocked_indent:
                matched = None
            if matched:
                current_af = make_af(matched[1].lower(), number)
                af_fenced = current_af is None
                blocked_indent = None
            else:
                af_fenced = True
                blocked_indent = indent if blocked_indent is None else min(indent, blocked_indent)
                note('Unknown address-family section fences route targets: ' + line, number)
            continue
        interfaces = _INTERFACES.fullmatch(line)
        targets = _TARGETS.fullmatch(line)
        is_boundary = (interfaces or targets or table_id or _TARGET_LIKE.match(line) or
                       re.match(r'^Interfaces\b|^VRF[ \t]+label\b', line, re.I))
        if is_boundary:
            finish_collection()
            if blocked_indent is not None and indent > blocked_indent:
                note('Supported-looking field nested in an unknown section: ' + line, number)
                continue
            if interfaces:
                finish_af(number - 1)
                af_fenced = bool(current['address_families'])
                blocked_indent = None
                start_collection(current, 'interfaces', number, indent)
            elif targets:
                if current_af is None and not af_fenced:
                    current_af = make_af('unspecified', number)
                if current_af is None:
                    note('Route-target section has no supported address-family context', number)
                    continue
                key = 'import_targets' if targets[1].lower() == 'import' else 'export_targets'
                start_collection(current_af, key, number, indent)
                if targets[2] is not None and not add_tokens(targets[2]):
                    finish_collection()
                    finish_af(number)
                    af_fenced, blocked_indent = True, indent
            elif table_id:
                value = _number(table_id[1])
                scalar('vrf_id', value, table_id[1], number)
                if value is None:
                    note('Invalid or unsupported VRF Table ID', number)
            else:
                finish_af(number - 1)
                af_fenced = True
                blocked_indent = indent if blocked_indent is None else min(indent, blocked_indent)
                note('Unsupported VRF section boundary: ' + line, number)
            continue
        if pending is not None:
            if indent > pending['indent'] or pending['key'] != 'interfaces' and line.startswith('RT:'):
                if not add_tokens(line):
                    finish_collection()
                    finish_af(number - 1)
                    af_fenced, blocked_indent = True, indent
                continue
            finish_collection()
        finish_af(number - 1)
        af_fenced = True
        blocked_indent = indent if blocked_indent is None else min(indent, blocked_indent)
        note('Unmodeled VRF text fences following collections: ' + line, number)
        if indent == 0:
            flush(number - 1)

    flush(len(lines) - (1 if lines and lines[-1] == '' else 0))
    return result()
