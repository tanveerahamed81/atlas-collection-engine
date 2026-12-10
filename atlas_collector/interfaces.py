"""Original parser for a declared subset of IOS/IOS XE ``show interfaces``.

The record header is the boundary. A missing counter is unknown, not zero.
Output-drop units remain unknown because this command alone cannot establish
the platform-specific unit. Unknown lines and malformed fields stay visible.
"""
from __future__ import annotations

import re

from .parsers import canonical_interface, canonical_mac


_HEADER = re.compile(
    r'^(?P<name>[A-Za-z][A-Za-z0-9./:_-]*\d[A-Za-z0-9./:_-]*) is '
    r'(?P<oper>[^,]+), line protocol is (?P<protocol>[^()]+?)'
    r'(?: \((?P<reason>[^()]*)\))?$'
)
_INT = r'([0-9]+)'
_COUNTERS = (
    (re.compile(r'^' + _INT + r' packets input, ' + _INT + r' bytes(?:,.*)?$'),
     ('input_packets', 'input_bytes')),
    (re.compile(r'^' + _INT + r' packets output, ' + _INT + r' bytes(?:,.*)?$'),
     ('output_packets', 'output_bytes')),
    (re.compile(r'^' + _INT + r' input errors, ' + _INT + r' CRC, ' + _INT + r' frame, '
                + _INT + r' overrun, ' + _INT + r' ignored(?:,.*)?$'),
     ('input_errors', 'input_crc_errors', 'input_frame_errors', 'input_overruns', 'input_ignored')),
    (re.compile(r'^' + _INT + r' output errors, ' + _INT + r' collisions, '
                + _INT + r' interface resets$'),
     ('output_errors', 'collisions', 'interface_resets')),
)
# These are known parts of this command which the current contract does not
# normalize. Counts make that deliberate omission inspectable.
_UNMODELED = re.compile(
    r'^(?:Internet address is |Encapsulation |Keepalive |ARP type: |'
    r'Last input |Last clearing of |Input queue: |Output queue: |'
    r'Queueing strategy: |Output hang |Input flow-control is |'
    r'Unknown EtherType|Members in this channel: |'
    r'\d+ (?:second|minute) (?:input|output) rate |'
    r'\d+ (?:broadcasts|multicasts|runts|giants|watchdog|babbles|lost carrier|'
    r'unknown protocol drops|output buffer failures|carrier transitions|'
    r'pause input|pause output|underruns)|'
    r'Received \d+ broadcasts|reliability \d+/\d+|'
    r'Auto-duplex, Auto-speed|Half-duplex, Auto-speed|Full-duplex, Auto-speed)'
)


def _state(value: str) -> str:
    value = value.lower().strip()
    if value in ('up', 'up (spoofing)'):
        return 'up'
    if value in ('down', 'administratively down', 'disabled', 'standby mode'):
        return 'down'
    return 'unknown'


def parse_interfaces(text: str) -> dict:
    rows, issues = [], []
    current = None
    seen = set()
    unmodeled = 0
    orphan_block = False

    def issue(line_number, message):
        issues.append(f'Line {line_number}: {message}')

    def number_value(value, line_number):
        # Network counters use a bounded integer representation. Reject huge
        # decimal strings before int() instead of failing the whole device.
        if len(value) > 20 or int(value) > 2 ** 64 - 1:
            issue(line_number, 'Numeric value exceeds the supported unsigned 64-bit range')
            return None
        return int(value)

    def assign(name, value, line_number):
        if name in current and current[name] != value:
            issue(line_number, f'Conflicting {name} in {current["interface"]}')
            # Conflicting observations are not silently replaced with a winner.
            current.setdefault('conflicting_fields', []).append(name)
            current.pop(name, None)
        elif name not in current.get('conflicting_fields', []):
            current[name] = value

    def finish(last_line):
        nonlocal current
        if current is not None:
            current['source_lines']['end'] = last_line
            rows.append(current)
        current = None

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        match = _HEADER.fullmatch(line)
        if match:
            finish(number - 1)
            name = canonical_interface(match['name'])
            oper, protocol = match['oper'].strip(), match['protocol'].strip()
            current = {'interface': name, 'oper_state': _state(oper),
                       'protocol_state': _state(protocol), 'oper_state_raw': oper,
                       'protocol_state_raw': protocol,
                       'source_lines': {'start': number, 'end': number}, 'counters': {}}
            # Only explicit administrative shutdown establishes an admin state.
            if oper.lower() == 'administratively down':
                current['admin_state'] = 'down'
            if match['reason']:
                current['protocol_reason'] = match['reason']
            if name in seen:
                issue(number, f'Duplicate interface record: {name}')
                current['duplicate_interface'] = True
            seen.add(name)
            if 'unknown' in (current['oper_state'], current['protocol_state']):
                issue(number, 'Unrecognized interface state: ' + line)
            orphan_block = False
            continue
        # Broken headers must end the previous record before their fields arrive.
        if (not raw[:1].isspace() or
                re.match(r'^[A-Za-z][A-Za-z0-9./:_-]*\d[A-Za-z0-9./:_-]*(?:\s|$)', line)):
            finish(number - 1)
            orphan_block = True
            issue(number, 'Malformed interface header: ' + line)
            continue
        if current is None or orphan_block:
            issue(number, 'Line outside a valid interface record: ' + line)
            continue
        if line.startswith('Description:'):
            assign('description', line.partition(':')[2].strip(), number)
            continue
        if line.startswith('Hardware is '):
            hardware, separator, address = line.partition(', address is ')
            assign('hardware', hardware[len('Hardware is '):], number)
            if separator:
                mac_text = address.split()[0] if address.split() else ''
                mac = canonical_mac(mac_text)
                if mac:
                    assign('mac', mac, number)
                else:
                    issue(number, 'Invalid hardware MAC: ' + line)
            continue
        if line.startswith('MTU '):
            match = re.match(r'^MTU (\d+) bytes, BW (\d+) Kbit(?:/sec)?, DLY (\d+) usec(?:,.*)?$', line)
            if match:
                for name, value in zip(('mtu_bytes', 'bandwidth_kbps', 'delay_usec'), match.groups()):
                    converted = number_value(value, number)
                    if converted is not None:
                        assign(name, converted, number)
            else:
                issue(number, 'Malformed MTU/bandwidth line: ' + line)
            continue
        speed = re.match(r'^(Full|Half|Auto)[- ]duplex, (\d+(?:\.\d+)?)([kKmMgG])b/s(?:, (.*))?$', line, re.I)
        if speed:
            # Decimal arithmetic avoids binary rounding for fractional rates.
            from decimal import Decimal
            multiplier = {'k': 1000, 'm': 1000000, 'g': 1000000000}[speed[3].lower()]
            assign('duplex', speed[1].lower(), number)
            if len(speed[2]) > 21:
                issue(number, 'Speed exceeds the supported numeric range')
            else:
                rate = Decimal(speed[2]) * multiplier
                if rate > 2 ** 64 - 1 or rate != int(rate):
                    issue(number, 'Speed is outside the supported integer bit-rate range')
                else:
                    assign('speed_bps', int(rate), number)
            if speed[4]:
                assign('media_raw', speed[4], number)
            continue
        counter_match = False
        for pattern, names in _COUNTERS:
            match = pattern.fullmatch(line)
            if match:
                for name, value in zip(names, match.groups()):
                    value = number_value(value, number)
                    if value is None:
                        continue
                    counters = current['counters']
                    if name in counters and counters[name] != value:
                        issue(number, f'Conflicting counter {name}')
                        counters.pop(name, None)
                        current.setdefault('conflicting_counters', []).append(name)
                    elif name not in current.get('conflicting_counters', []):
                        counters[name] = value
                counter_match = True
                break
        if counter_match:
            continue
        if 'Total output drops:' in line:
            match = re.search(r'(?:^|; )Total output drops: (\d+)$', line)
            if match:
                converted = number_value(match[1], number)
                if converted is not None:
                    assign('output_drops', {'value': converted, 'unit': 'unknown'}, number)
                if line.startswith('Input queue:'):
                    unmodeled += 1
            else:
                issue(number, 'Malformed output drops: ' + line)
            continue
        if _UNMODELED.match(line):
            unmodeled += 1
            continue
        issue(number, 'Unparsed interface line: ' + line)
    finish(len(text.splitlines()))
    return {'rows': rows, 'recognized': bool(rows),
            'unparsed_lines': [value[:512] for value in issues[:100]],
            'unparsed_count': len(issues), 'known_unmodeled_lines': unmodeled,
            'coverage': 'declared interface subset; no counter-delta, utilization, or admin-up inference',
            'output_drop_unit': 'unknown; platform dependency not collected'}
