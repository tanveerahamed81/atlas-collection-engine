"""Original bounded parser for a declared IOS XR ``show interface`` subset.

An unindented interface header establishes field ownership. Unknown boundaries
end that ownership; only another valid header can restore it. Names stay as
observed, and missing fields are unknown. ``complete`` describes admission of
the declared subset of a record, never a complete device interface inventory.

Field families are grounded in recovered XR source. Limits, full-line matching,
unsigned 64-bit integers, conflict handling and conservative boundaries are
independent Atlas policy. No vendor implementation is executed or included.
"""
from __future__ import annotations

import re
import unicodedata

from .xr_support import parse_timestamp_line


MAX_TEXT_CHARS = 2_000_000
MAX_LINES = 50_000
MAX_LINE_CHARS = 4096
MAX_RECORDS = 4096
MAX_NAME_CHARS = 128
MAX_DESCRIPTION_CHARS = 1024
MAX_DIAGNOSTICS = 100
MAX_DIAGNOSTIC_CHARS = 512
MAX_INTEGER = 2 ** 64 - 1

_HEADER = re.compile(
    r'(?P<name>[A-Za-z][A-Za-z0-9./:_-]{0,127}) is '
    r'(?P<oper>[A-Za-z][A-Za-z ()-]{0,79}), line protocol is '
    r'(?P<protocol>[A-Za-z][A-Za-z -]{0,63}?)'
    r'(?: \((?P<reason>[^()]{1,80})\))?')
_MAC = r'[0-9A-Fa-f]{4}\.[0-9A-Fa-f]{4}\.[0-9A-Fa-f]{4}'
_HARDWARE = re.compile(
    r'Hardware is (?P<hardware>[^,]{1,128})'
    r'(?:, address is (?P<mac>' + _MAC + r')'
    r'(?: \(bia (?P<bia>' + _MAC + r')\))?)?', re.I | re.A)
_MTU = re.compile(
    r'MTU (?P<mtu>[0-9]+)(?: bytes(?:, BW (?P<bw>[0-9]+) '
    r'(?P<unit>[KMGTkmgt]bit(?:/sec)?))?)?')
_SPEED = re.compile(
    r'(?P<duplex>(?i:(?:Full|Half|Auto|Unknown)-duplex|Duplex unknown)),? +'
    r'(?P<speed>[0-9]+)(?P<unit>[kKmMgGtT]?b/s)'
    r'(?:, (?P<media>[A-Za-z0-9+./_-]{1,64}),?)?')
_WORD_SPEED = re.compile(
    r'(?P<first>auto|full|half|unknown)[- ](?P<first_kind>duplex|speed),? +'
    r'(?P<second>auto|full|half|unknown)[- ](?P<second_kind>duplex|speed)',
    re.I | re.A)
_PACKETS = re.compile(
    r'(?P<packets>[0-9]+) packets (?P<direction>input|output), +'
    r'(?P<bytes>[0-9]+) bytes, +(?P<drops>[0-9]+) total '
    r'(?P<drop_direction>input|output) drops', re.I | re.A)
_BROADCAST = re.compile(
    r'(?P<direction>Received|Output) +(?P<broadcast>[0-9]+) broadcast packets, +'
    r'(?P<multicast>[0-9]+) multicast packets', re.I | re.A)
_COUNTER = re.compile(
    r'([0-9]+) (input errors|output errors|runts|giants|CRC|overrun)', re.I | re.A)
_COUNTER_NAMES = {
    'input errors': 'input_errors', 'output errors': 'output_errors',
    'runts': 'input_runts', 'giants': 'input_giants',
    'crc': 'input_crc_errors', 'overrun': 'input_overruns',
}
# These source-recognized field families are deliberately not normalized. Their
# omission is counted; they cannot supply state, rates, elapsed times or health.
_UNMODELED = re.compile(
    r'(?:Last clearing of "show interface" counters [^\n]{1,80}|'
    r'Last input [^, ]{1,64}, output [^, ]{1,64}|'
    r'[0-9]{1,5} (?:minute|second)s? (?:input|output) rate +'
    r'[0-9]{1,20} bits/sec, +[0-9]{1,20} packets/sec|'
    r'Encapsulation 802\.1Q Virtual LAN, VLAN Id [0-9]{1,4}|'
    r'Tunnel mode [A-Za-z][A-Za-z0-9 _./-]{0,127}|'
    r'Tunnel source [0-9A-Fa-f:.]{1,64}(?: \([A-Za-z0-9./:_-]{1,128}\))?'
    r'(?:, destination [0-9A-Fa-f:.]{1,64})?)', re.I | re.A)
_UNIT_FACTORS = {'': 1, 'k': 1000, 'm': 1_000_000,
                 'g': 1_000_000_000, 't': 1_000_000_000_000}


def _state(raw: str) -> str:
    value = raw.lower()
    if value in ('up', 'up (spoofing)'):
        return 'up'
    if value in ('down', 'administratively down', 'disabled', 'standby mode'):
        return 'down'
    return 'unknown'


def _unsafe_line(line: str) -> bool:
    # Tabs are allowed only in indentation. splitlines() is intentionally not
    # used: embedded Unicode/control separators must not create hidden records.
    body = line.lstrip(' \t')
    return ('\t' in body or any(
        unicodedata.category(char) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp')
        for char in body))


def parse_xr_interfaces(text: str) -> dict:
    """Return bounded observed rows with the common interface fact schema."""
    if type(text) is not str:
        raise TypeError('XR interface parser requires a string')
    result = {
        'rows': [], 'recognized': False, 'unparsed_lines': [], 'unparsed_count': 0,
        'known_unmodeled_lines': 0, 'headers': [],
        'coverage': ('declared IOS XR interface subset; raw names preserved; '
                     'no full-inventory, counter-delta, utilization, admin-up, '
                     'or transceiver-health inference'),
        'output_drop_unit': 'unknown; command alone does not establish the unit',
    }
    rows = result['rows']
    current = None
    seen = {}
    leading = True
    omitted = 0

    def issue(number, message):
        result['unparsed_count'] += 1
        if len(result['unparsed_lines']) < MAX_DIAGNOSTICS:
            result['unparsed_lines'].append(
                f'Line {number}: {message}'[:MAX_DIAGNOSTIC_CHARS])
        if current is not None:
            current['complete'] = False

    def finish(last_line):
        nonlocal current
        if current is not None:
            current['source_lines']['end'] = last_line
            rows.append(current)
        current = None

    def barrier(number, message):
        issue(number, message)
        finish(number - 1)

    def uint(value, number):
        if len(value) > 20 or int(value) > MAX_INTEGER:
            issue(number, 'Numeric value exceeds unsigned 64-bit range')
            return None
        return int(value)

    def assign(key, value, number, *, counter=False):
        values = current['counters'] if counter else current
        conflict_key = 'conflicting_counters' if counter else 'conflicting_fields'
        if key in current.get(conflict_key, []):
            return
        if key in values and values[key] != value:
            values.pop(key)
            current.setdefault(conflict_key, []).append(key)
            issue(number, f'Conflicting {key}; value withheld')
        else:
            values[key] = value

    def assign_speed(value, number):
        key = 'speed_bps' if type(value) is int else 'speed_state'
        other = 'speed_state' if key == 'speed_bps' else 'speed_bps'
        blocked = current.get('conflicting_fields', [])
        if other in current or key in blocked or other in blocked:
            current.pop(key, None)
            current.pop(other, None)
            for name in (key, other):
                if name not in current.setdefault('conflicting_fields', []):
                    current['conflicting_fields'].append(name)
            issue(number, 'Conflicting speed observations; value withheld')
        else:
            assign(key, value, number)

    if len(text) > MAX_TEXT_CHARS:
        issue(1, 'XR interface output exceeds text limit')
        return result
    lines = text.split('\n')
    if text.endswith('\n'):
        lines.pop()  # A final terminator does not invent another source line.
    if len(lines) > MAX_LINES:
        issue(1, 'XR interface output exceeds line limit')
        return result

    for number, raw in enumerate(lines, 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        # Admission precedes whitespace removal, including for blank-looking
        # controls and oversized whitespace-only lines.
        if len(line) > MAX_LINE_CHARS or _unsafe_line(line):
            leading = False
            barrier(number, 'Unsupported control character or overlong raw line')
            continue
        if not line.strip(' \t'):
            continue
        if leading:
            leading = False
            timestamp = parse_timestamp_line(raw, number)
            if timestamp is not None:
                result['headers'].append(timestamp)
                continue
        content = line.strip(' \t')
        header = _HEADER.fullmatch(line.rstrip(' ')) if not line.startswith((' ', '\t')) else None
        if header and any('0' <= char <= '9' for char in header['name']):
            finish(number - 1)
            if len(rows) >= MAX_RECORDS:
                omitted += 1
                if omitted == 1:
                    issue(number, 'Interface record limit reached; further records omitted')
                continue
            oper, protocol = header['oper'].strip(' '), header['protocol'].strip(' ')
            current = {
                'interface': header['name'], 'interface_raw': header['name'],
                'oper_state': _state(oper), 'protocol_state': _state(protocol),
                'oper_state_raw': oper, 'protocol_state_raw': protocol,
                'source_lines': {'start': number, 'end': number},
                'counters': {}, 'complete': True,
            }
            if oper.lower() == 'administratively down':
                current['admin_state'] = 'down'
            if header['reason']:
                current['protocol_reason'] = header['reason']
            if header['name'] in seen:
                seen[header['name']]['duplicate_interface'] = True
                seen[header['name']]['complete'] = False
                current['duplicate_interface'] = True
                issue(number, 'Duplicate exact interface name; records remain separate')
            else:
                seen[header['name']] = current
            if 'unknown' in (current['oper_state'], current['protocol_state']):
                issue(number, 'Unrecognized interface state retained as unknown')
            continue
        if omitted:
            continue
        if not line.startswith((' ', '\t')):
            barrier(number, 'Unsupported or malformed interface boundary: ' + content)
            continue
        if current is None:
            issue(number, 'Line outside a valid interface record: ' + content)
            continue
        if content.lower().startswith('description:'):
            description = content.partition(':')[2].strip(' ')
            if not description or len(description) > MAX_DESCRIPTION_CHARS:
                issue(number, 'Description is empty or exceeds supported length')
            else:
                assign('description', description, number)
            continue
        if content.lower().startswith('hardware is '):
            match = _HARDWARE.fullmatch(content)
            if not match or not match['hardware'].strip(' '):
                issue(number, 'Malformed hardware/MAC line: ' + content)
                continue
            assign('hardware', match['hardware'].strip(' '), number)
            if match['mac']:
                mac = match['mac'].replace('.', '').lower()
                assign('mac', ':'.join(mac[index:index + 2] for index in range(0, 12, 2)), number)
            if match['bia']:
                result['known_unmodeled_lines'] += 1
            continue
        if content.startswith('MTU '):
            match = _MTU.fullmatch(content)
            if not match:
                issue(number, 'Malformed or unsupported MTU/bandwidth line: ' + content)
                continue
            mtu = uint(match['mtu'], number)
            bandwidth = uint(match['bw'], number) if match['bw'] is not None else None
            if match['bw'] is not None:
                if bandwidth is None:
                    continue
                bandwidth *= _UNIT_FACTORS[match['unit'][0].lower()]
                if bandwidth > MAX_INTEGER:
                    issue(number, 'Bandwidth exceeds unsigned 64-bit bit-rate range')
                    continue
            if mtu is not None:
                assign('mtu_bytes', mtu, number)
                if bandwidth is not None:
                    assign('bandwidth_kbps', bandwidth // 1000, number)
            continue
        match = _SPEED.fullmatch(content)
        if match:
            rate = uint(match['speed'], number)
            if rate is None:
                continue
            rate *= _UNIT_FACTORS[match['unit'][:-3].lower()]
            if rate > MAX_INTEGER:
                issue(number, 'Speed exceeds unsigned 64-bit bit-rate range')
                continue
            duplex = match['duplex'].lower().split('-')[0]
            if duplex == 'duplex unknown':
                duplex = 'unknown'
            assign('duplex', duplex, number)
            assign_speed(rate, number)
            if match['media']:
                # An opaque observed label is not a transceiver capability or
                # health judgment. No aliases or physical media are inferred.
                assign('media_raw', match['media'], number)
            continue
        match = _WORD_SPEED.fullmatch(content)
        if match:
            values = {match['first_kind'].lower(): match['first'].lower(),
                      match['second_kind'].lower(): match['second'].lower()}
            if len(values) != 2 or values['speed'] not in ('auto', 'unknown'):
                issue(number, 'Unsupported duplex/speed word combination')
            else:
                assign('duplex', values['duplex'], number)
                assign_speed(values['speed'], number)
            continue
        match = _PACKETS.fullmatch(content)
        if match:
            direction = match['direction'].lower()
            if direction != match['drop_direction'].lower():
                issue(number, 'Packet and drop directions disagree')
                continue
            values = [uint(match[key], number) for key in ('packets', 'bytes', 'drops')]
            if all(value is not None for value in values):
                assign(direction + '_packets', values[0], number, counter=True)
                assign(direction + '_bytes', values[1], number, counter=True)
                assign(direction + '_drops', {'value': values[2], 'unit': 'unknown'}, number)
            continue
        match = _BROADCAST.fullmatch(content)
        if match:
            values = [uint(match[key], number) for key in ('broadcast', 'multicast')]
            if all(value is not None for value in values):
                direction = 'input' if match['direction'].lower() == 'received' else 'output'
                assign(direction + '_broadcast_packets', values[0], number, counter=True)
                assign(direction + '_multicast_packets', values[1], number, counter=True)
            continue
        tokens = re.split(r', +', content)
        matches = [_COUNTER.fullmatch(token) for token in tokens] if len(tokens) <= 6 else []
        if matches and all(matches):
            labels = [match[2].lower() for match in matches]
            if ('output errors' in labels and len(labels) != 1 or
                    'input errors' in labels[1:]):
                issue(number, 'Unsupported mixed counter directions or order')
                continue
            values = [uint(match[1], number) for match in matches]
            if all(value is not None for value in values):
                for label, value in zip(labels, values):
                    assign(_COUNTER_NAMES[label], value, number, counter=True)
            continue
        if _UNMODELED.fullmatch(content):
            result['known_unmodeled_lines'] += 1
            continue
        # An unknown indented line may be a record or nested-scope boundary.
        # Keeping ownership here could attach the next counter to a prior port.
        barrier(number, 'Unsupported interface line; record ownership ended: ' + content)
    finish(len(lines))
    result['recognized'] = bool(rows)
    if omitted:
        result['rows_omitted'] = omitted
    if not rows and not result['unparsed_count']:
        issue(1, 'No supported interface record observed; empty inventory is not established')
    return result
