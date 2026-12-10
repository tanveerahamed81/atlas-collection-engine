"""Original, bounded parser for the IOS XE switchport observation subset.

The recovered command contract establishes Name sections, operational mode,
administrative/operational encapsulation, and access/native/voice/trunk VLANs.
Administrative mode and switchport enabled state are deliberately not inferred.
Encapsulation records which label supplied it; an explicit unknown operational
value cannot be replaced by administrative configuration.

Atlas accepts VLAN IDs 1..4094 and rejects ambiguous or unfinished lists. This
is a narrower policy than the recovered parser. A permitted VLAN list describes
this command's observation, not forwarding, VLAN existence, or a desired policy.
"""
from __future__ import annotations

import re

from .parsers import canonical_interface


_MAX_INPUT = 2_000_000
_MAX_LINES = 50_000
_MAX_RECORDS = 4096
_MAX_LINE = 4096
_MAX_VALUE = 512
_MAX_TRUNK_TEXT = 16_384
_MAX_TRUNK_LINES = 64
_MAX_EXPANDED_IDS = 1_048_576
_HEADER = re.compile(r'^Name\s*:\s*([A-Za-z][A-Za-z0-9./:_-]*\d[A-Za-z0-9./:_-]*)$', re.I)
_HEADER_LIKE = re.compile(r'^nam', re.I)
_LABEL = re.compile(r'^([A-Za-z][A-Za-z0-9 /()_-]*)\s*:\s*(.*)$')
_NUMBERED_VLAN = re.compile(r'^([0-9]+)(?:\s+\([^()]*\))?$')
_VOICE_VLAN = re.compile(r'^(?:vlan)?([0-9]+)(?:\s+\([^()]*\))?$', re.I)
_TRUNK_FRAGMENT = re.compile(r'[0-9]+(?:\s*-\s*[0-9]+)?(?:\s*,\s*[0-9]+(?:\s*-\s*[0-9]+)?)*,?')
_FIELD_LABELS = {
    'operational mode': 'operational_mode',
    'administrative trunking encapsulation': 'administrative_encapsulation',
    'operational trunking encapsulation': 'operational_encapsulation',
    'access mode vlan': 'access_vlan',
    'trunking native mode vlan': 'native_vlan',
    'voice vlan': 'voice_vlan',
    'trunking vlans enabled': 'trunk_allowed_vlans',
}
_MODES = {
    'access': 'access', 'static access': 'access',
    'trunk': 'trunk', 'static trunk': 'trunk', 'down': 'down',
    'private-vlan host': 'pvlan-host',
    'private-vlan trunk secondary': 'pvlan-host-trunk',
    'private-vlan promiscuous': 'pvlan-prom',
    'private-vlan trunk promiscuous': 'pvlan-prom-trunk',
    'tunnel': 'tunnel', 'dot1q-tunnel': 'dot1q-tunnel',
    'fabricpath': 'fabricpath', 'fex-fabric': 'fex-fabric', 'vntag': 'vntag',
    'general': 'general',
}


def _empty_trunk() -> dict:
    return {'state': 'unobserved', 'ids': None, 'raw': [], 'complete': False}


def parse_switchport(text: str) -> dict:
    """Retain supported Name-section facts and bounded, counted diagnostics.

    A Name alone is not a successful empty result. Malformed Name headers and
    unrelated unlabelled text fence records. Unknown labelled fields remain
    diagnostics without assigning their values to supported fields. Repeated
    contradictory fields become unknown; contradictory complete observations
    of the same canonical interface remain separate and are marked as conflicts.

    An enabled trunk list must be consumed in full. Numeric continuation lines
    are accepted only immediately after that field. Every token and range must
    be valid, and a trailing comma needs a following numeric continuation.
    """
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    current: dict | None = None
    seen: dict[str, tuple[object, str]] = {}
    observations: dict[str, dict] = {}
    pending: dict | None = None
    expanded_ids = 0
    truncated = len(text) > _MAX_INPUT

    def note(message: str, line_number: int | None = None) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            prefix = f'Line {line_number}: ' if line_number is not None else ''
            diagnostics.append((prefix + message)[:512])

    def conflict(key: str, line_number: int) -> None:
        if key not in current['conflicting_fields']:
            current['conflicting_fields'].append(key)
        note('Conflicting switchport ' + key, line_number)

    def assign(key: str, value: object, raw: str, line_number: int) -> None:
        # Even an invalid second declaration contradicts an earlier usable
        # declaration: it must not silently leave that earlier value authoritative.
        if key in seen:
            previous, previous_raw = seen[key]
            if (previous != value or
                    (value in (None, 'unknown') and previous_raw.casefold() != raw.casefold())):
                conflict(key, line_number)
                current[key] = 'unknown' if key.endswith('mode') or key.endswith('encapsulation') else None
                current[key + '_raw'] = None
                seen[key] = (None, '')
            return
        seen[key] = (value, raw)
        current[key] = value
        current[key + '_raw'] = raw[:_MAX_VALUE]

    def set_trunk(value: dict, line_number: int) -> None:
        nonlocal expanded_ids
        key = 'trunk_allowed_vlans'
        # ALL remains symbolic. State and complete establish the domain 1..4094;
        # ids=None does not by itself imply that the observation is unknown.
        if not value['complete']:
            signature = None
        elif value['state'] == 'all' or (value['ids'] and len(value['ids']) == 4094):
            signature = ('all',)
        else:
            signature = tuple(value['ids'])
        raw_signature = '\n'.join(value['raw'])
        if key in seen:
            previous, previous_raw = seen[key]
            if previous != signature or (signature is None and previous_raw != raw_signature):
                conflict(key, line_number)
                bounded_raw, remaining = [], _MAX_TRUNK_TEXT
                for part in current[key]['raw'][:32] + value['raw'][:32]:
                    if remaining <= 0:
                        break
                    bounded_raw.append(part[:remaining])
                    remaining -= len(part)
                current[key] = {'state': 'unknown', 'ids': None,
                                'raw': bounded_raw, 'complete': False}
                seen[key] = (None, '')
            return
        if value['complete'] and value['ids'] is not None:
            if expanded_ids + len(value['ids']) > _MAX_EXPANDED_IDS:
                note('Expanded VLAN observations exceed the supported command budget', line_number)
                value = dict(value, state='unknown', ids=None, complete=False)
                signature = None
            else:
                expanded_ids += len(value['ids'])
        current[key] = value
        seen[key] = (signature, raw_signature)

    def finish_trunk() -> None:
        nonlocal pending
        if pending is None:
            return
        parts = pending['parts']
        raw = parts[:_MAX_TRUNK_LINES]
        result = {'state': 'unknown', 'ids': None, 'raw': raw, 'complete': False}
        reason = pending['invalid']
        if not reason:
            normalized = [part.strip().lower() for part in parts]
            if len(normalized) == 1 and normalized[0] in ('all', 'none'):
                state = normalized[0]
                result.update(state=state, ids=None if state == 'all' else [], complete=True)
            elif any(not _TRUNK_FRAGMENT.fullmatch(part) for part in normalized):
                reason = 'Invalid or unsupported trunk VLAN list token'
            elif normalized[-1].endswith(','):
                reason = 'Unfinished trunk VLAN list after trailing comma'
            else:
                joined = normalized[0]
                for part in normalized[1:]:
                    joined += ('' if joined.endswith(',') else ',') + part
                intervals: set[tuple[int, int]] = set()
                for token in joined.split(','):
                    bounds = [part.strip() for part in token.split('-')]
                    if (len(bounds) not in (1, 2) or
                            any(len(part) > 4 or not part.isascii() or not part.isdigit()
                                for part in bounds)):
                        reason = 'Invalid trunk VLAN numeric token'
                        break
                    numbers = [int(part) for part in bounds]
                    if any(number < 1 or number > 4094 for number in numbers):
                        reason = 'Trunk VLAN outside the supported 1..4094 range'
                        break
                    if len(numbers) == 2 and numbers[0] > numbers[1]:
                        reason = 'Reversed trunk VLAN range is ambiguous'
                        break
                    intervals.add((numbers[0], numbers[-1]))
                if not reason:
                    # Validate every token, then merge intervals before any
                    # expansion. Repeated full-domain ranges cannot multiply
                    # processing into thousands of insertions per token.
                    merged: list[list[int]] = []
                    for low, high in sorted(intervals):
                        if merged and low <= merged[-1][1] + 1:
                            merged[-1][1] = max(merged[-1][1], high)
                        else:
                            merged.append([low, high])
                    ids = [number for low, high in merged for number in range(low, high + 1)]
                    result.update(state='explicit', ids=ids, complete=True)
        if reason:
            note(reason, pending['line'])
        set_trunk(result, pending['line'])
        pending = None

    def flush() -> None:
        nonlocal current, seen
        finish_trunk()
        if current is not None:
            if not seen:
                note('Switchport Name section has no supported observations',
                     current['source_span']['start_line'])
            elif len(rows) >= _MAX_RECORDS:
                note('Switchport record count exceeds the supported limit',
                     current['source_span']['start_line'])
            else:
                if 'operational_encapsulation' in seen:
                    source = 'operational'
                elif 'administrative_encapsulation' in seen:
                    source = 'administrative'
                else:
                    source = None
                current['encapsulation_source'] = source
                current['encapsulation'] = current.get(source + '_encapsulation') if source else None
                history = observations.setdefault(current['interface'], {})
                for key, (value, _) in seen.items():
                    if value is None or value == 'unknown':
                        continue
                    previous = history.get(key)
                    if previous is None:
                        history[key] = {'value': value, 'rows': [current], 'conflict': False}
                        continue
                    if previous['value'] != value:
                        conflict(key, current['source_span']['start_line'])
                        if not previous['conflict']:
                            for old_row in previous['rows']:
                                if key not in old_row['conflicting_fields']:
                                    old_row['conflicting_fields'].append(key)
                        previous['conflict'] = True
                    if previous['conflict'] and key not in current['conflicting_fields']:
                        current['conflicting_fields'].append(key)
                    previous['rows'].append(current)
                # The two raw fields plus chosen value/source are the public
                # encapsulation contract, not two inferred effective states.
                current.pop('operational_encapsulation', None)
                current.pop('administrative_encapsulation', None)
                rows.append(current)
        current = None
        seen = {}

    def begin(name: str, line_number: int) -> None:
        nonlocal current
        current = {'interface': canonical_interface(name),
                   'operational_mode': None, 'operational_mode_raw': None,
                   'administrative_encapsulation_raw': None,
                   'operational_encapsulation_raw': None,
                   'encapsulation': None, 'encapsulation_source': None,
                   'access_vlan': None, 'access_vlan_raw': None,
                   'native_vlan': None, 'native_vlan_raw': None,
                   'voice_vlan': None, 'voice_vlan_raw': None,
                   'trunk_allowed_vlans': _empty_trunk(),
                   'source_span': {'start_line': line_number, 'end_line': line_number},
                   'conflicting_fields': []}

    if truncated:
        # Do not manufacture a valid last token by cutting through a long line.
        text = text[:_MAX_INPUT].rsplit('\n', 1)[0] if '\n' in text[:_MAX_INPUT] else ''
    for line_number, raw_line in enumerate(text.split('\n'), 1):
        if line_number > _MAX_LINES:
            truncated = True
            break
        line = raw_line.removesuffix('\r').strip(' \t')
        if not line:
            # Blank lines end a numeric continuation. A dangling comma is still
            # an error, even if another record follows after the separator.
            finish_trunk()
            continue
        if len(line) > _MAX_LINE or any(ord(c) < 32 and c != '\t' or 127 <= ord(c) <= 159 for c in line):
            if pending is not None:
                pending['invalid'] = 'Invalid or oversized line interrupts trunk VLAN list'
            note('Invalid or oversized switchport line', line_number)
            flush()
            continue
        header = _HEADER.fullmatch(line)
        if header and len(header.group(1)) <= 128:
            flush()
            begin(header.group(1), line_number)
            continue
        if _HEADER_LIKE.match(line):
            note('Malformed switchport Name boundary', line_number)
            flush()
            continue
        label = _LABEL.fullmatch(line)
        if pending is not None and label is None:
            if current is not None:
                current['source_span']['end_line'] = line_number
            if (len(pending['parts']) >= _MAX_TRUNK_LINES or
                    pending['characters'] + len(line) > _MAX_TRUNK_TEXT):
                pending['invalid'] = 'Trunk VLAN list exceeds supported text limits'
            else:
                pending['parts'].append(line)
                pending['characters'] += len(line)
            # Keep consuming the field after a bad fragment. Nothing preceding
            # an unsupported continuation is exposed as a complete VLAN set.
            if not _TRUNK_FRAGMENT.fullmatch(line):
                pending['invalid'] = pending['invalid'] or 'Unsupported trunk VLAN continuation'
            continue
        finish_trunk()
        if label is None:
            note('Unrecognized switchport line: ' + line, line_number)
            flush()
            continue
        label_name = ' '.join(label.group(1).lower().split())
        key = _FIELD_LABELS.get(label_name)
        value_raw = label.group(2).strip()
        if current is None:
            note('Switchport field outside a valid Name section', line_number)
            continue
        current['source_span']['end_line'] = line_number
        if key is None:
            note('Unsupported switchport field: ' + label.group(1), line_number)
            continue
        if key == 'trunk_allowed_vlans':
            pending = {'parts': [value_raw[:_MAX_LINE]], 'characters': len(value_raw),
                       'line': line_number,
                       'invalid': 'Empty trunk VLAN declaration' if not value_raw else None}
            continue
        if len(value_raw) > _MAX_VALUE:
            note('Switchport field exceeds supported value length', line_number)
            assign(key, None, value_raw[:_MAX_VALUE], line_number)
            continue
        normalized = ' '.join(value_raw.lower().split())
        if key == 'operational_mode':
            value = _MODES.get(normalized)
            if re.fullmatch(r'\?+', normalized):
                value = 'unknown'
            if value is None:
                value = 'unknown'
                note('Unsupported operational switchport mode', line_number)
            assign(key, value, value_raw, line_number)
        elif key.endswith('_encapsulation'):
            if re.fullmatch(r'\?+', normalized):
                value = 'unknown'
            elif re.fullmatch(r'[a-z][a-z0-9_]*', normalized):
                value = normalized
            else:
                value = 'unknown'
                note('Unsupported switchport encapsulation value', line_number)
            assign(key, value, value_raw, line_number)
        else:
            match = (_VOICE_VLAN if key == 'voice_vlan' else _NUMBERED_VLAN).fullmatch(value_raw)
            value = None
            if match and len(match.group(1)) <= 4 and 1 <= int(match.group(1)) <= 4094:
                value = int(match.group(1))
            else:
                note('Invalid or unsupported ' + key + ' (supported VLANs: 1..4094)', line_number)
            assign(key, value, value_raw, line_number)
    if truncated:
        if pending is not None:
            pending['invalid'] = 'Input limit interrupted trunk VLAN observation'
        note('Switchport input exceeds supported size or line limits')
    flush()
    return {'rows': rows, 'recognized': bool(rows),
            'unparsed_lines': diagnostics, 'unparsed_count': diagnostic_count}
