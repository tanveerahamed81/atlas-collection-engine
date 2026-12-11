"""Original IOS XR timestamp admission and shared inventory adapter.

The timestamp is an observed device label, not a trusted clock or UTC value.
Only a supported leading header can be removed from an inventory parser view;
its line remains blank so every component source span still addresses the
original response. The caller retains the original bytes independently.
"""
from __future__ import annotations

import re
from .inventory import parse_inventory

_TIMESTAMP = re.compile(
    r'^(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) +'
    r'(?P<month>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +'
    r'(?P<day>[0-9]{1,2}) +(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):'
    r'(?P<second>[0-9]{2})\.[0-9]{3} +[A-Z]{2,8}$')
_MONTH_DAYS = dict(zip(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'),
                      (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)))


def parse_timestamp_line(raw: str, line_number: int = 1) -> dict | None:
    """Admit one bounded documented millisecond timestamp form.

    Month/day and clock fields have range checks. No year is present, so leap
    year, weekday correspondence, timezone offset and actual device time remain
    unverified. CR is allowed only as a single trailing line terminator.
    """
    if len(raw) > 128:
        return None
    line = raw[:-1] if raw.endswith('\r') else raw
    if any(ord(c) < 32 or ord(c) > 126 for c in line):
        return None
    value = line.strip(' ')
    match = _TIMESTAMP.fullmatch(value)
    if (not match or not 1 <= int(match['day']) <= _MONTH_DAYS[match['month']]
            or int(match['hour']) > 23 or int(match['minute']) > 59
            or int(match['second']) > 59):
        return None
    return {'kind': 'device_timestamp', 'raw': value,
            'source_span': {'start_line': line_number, 'end_line': line_number},
            'clock_verified': False}


def paging_timestamp(text: str) -> dict | None:
    """Accept exactly one timestamp and otherwise only blank ASCII lines."""
    if len(text) > 512:
        return None
    observed = None
    for number, raw in enumerate(text.split('\n'), 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if not line.strip(' \t'):
            continue
        timestamp = parse_timestamp_line(raw, number)
        if timestamp is None or observed is not None:
            return None
        observed = timestamp
    return observed


def parse_xr_inventory(text: str) -> dict:
    """Use shared NAME/DESCR/PID/VID/SN framing after an optional header.

    Limits are independent Atlas policy. Invalid raw lines are replaced by a
    visible barrier before shared parsing; control-only or oversized whitespace
    cannot disappear through stripping or splitlines(). No unsupported empty
    inventory is declared successful.
    """
    if len(text) > 2_000_000:
        return {'rows': [], 'recognized': False, 'unparsed_count': 1,
                'unparsed_lines': ['XR inventory exceeds text limit'], 'headers': []}
    lines = text.split('\n')
    if len(lines) > 50_000:
        return {'rows': [], 'recognized': False, 'unparsed_count': 1,
                'unparsed_lines': ['XR inventory exceeds line limit'], 'headers': []}
    headers = []
    leading = True
    for number, raw in enumerate(lines, 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if len(line) > 4096 or any((ord(c) < 32 and c != '\t') or
                                   127 <= ord(c) < 160 or c in '\u2028\u2029'
                                   for c in line):
            lines[number - 1] = 'XR invalid raw line barrier'
            leading = False
            continue
        if not line.strip(' \t'):
            lines[number - 1] = ''
            continue
        if leading:
            timestamp = parse_timestamp_line(raw, number)
            if timestamp is not None:
                headers.append(timestamp)
                lines[number - 1] = ''
        leading = False
    result = parse_inventory('\n'.join(lines))
    result['headers'] = headers
    if len(result['rows']) > 4096:
        omitted = len(result['rows']) - 4096
        result['rows'] = result['rows'][:4096]
        result['unparsed_count'] += 1
        result['unparsed_lines'] = (result['unparsed_lines'] +
            [f'XR inventory row limit: {omitted} additional observations withheld'])[:100]
        result['rows_omitted'] = omitted
    return result
