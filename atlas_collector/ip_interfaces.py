"""Original bounded IOS XE ``show ip interface`` observation parser.

The recovered command and IOS parser establish the field families documented by
L3ID110-S01/S02. Bounds, full-line admission, exact names, conflict handling and
unknown routing context are Atlas policy. Missing context is never the default
VRF. An unnumbered address is a borrowed reference, not interface ownership.
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata


MAX_TEXT_CHARS = 2_000_000
MAX_LINES = 50_000
MAX_LINE_CHARS = 4096
MAX_RECORDS = 4096
MAX_ADDRESSES_PER_RECORD = 128
MAX_TOTAL_ADDRESSES = 16384
MAX_DIAGNOSTICS = 100
MAX_ROW_DIAGNOSTICS = 32
MAX_TEXT = 128

_NAME = r'[A-Za-z][A-Za-z0-9./:_-]{0,127}'
_IP = r'[0-9]{1,3}(?:\.[0-9]{1,3}){3}'
_HEADER = re.compile(
    r'(?P<name>' + _NAME + r') is (?P<oper>[A-Za-z][A-Za-z ()-]{0,79}), '
    r'line protocol is (?P<protocol>[A-Za-z][A-Za-z -]{0,63}?)'
    r'(?: \((?P<reason>[^()]{1,80})\))?')
_ADDRESS = re.compile(
    r'(?P<label>Internet address is|Secondary address) (?P<address>' + _IP + r')'
    r'(?:(?:/(?P<prefix>[0-9]{1,2}))|(?: +(?P<mask>' + _IP + r')))')
_UNNUMBERED = re.compile(
    r'Interface is unnumbered[^()]{0,256}\((?P<address>' + _IP + r')\)')
_VRF = re.compile(
    r'(?P<tunnel>Tunnel +)?VPN +Routing/Forwarding +"(?P<name>[^\s"]{1,128})"', re.I | re.A)
_DISABLED = re.compile(r'Internet +protocol +processing +disabled', re.I | re.A)
_MTU = re.compile(r'MTU is [0-9]{1,10} bytes', re.I | re.A)
_ACL = re.compile(r'(?:Outgoing|Inbound) +access +list +is +(?:not +set|[^\s,]{1,128})', re.I | re.A)
_HELPER = re.compile(r'Helper +address[^\r\n]{0,128}?(?P<address>' + _IP + r')', re.I | re.A)


def _unsafe(line):
    body = line.lstrip(' \t')
    return '\t' in body or any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') for c in body)


def _ipv4(value):
    address = ipaddress.IPv4Address(value)
    if str(address) != value:
        raise ValueError('noncanonical IPv4')
    return address


def _prefix(mask):
    # IPv4Network accepts host masks too. This contract accepts netmasks only.
    value = int(_ipv4(mask))
    inverse = value ^ 0xffffffff
    if inverse & (inverse + 1):
        raise ValueError('noncontiguous netmask')
    return value.bit_count()


def parse_ip_interfaces(text: str) -> dict:
    """Retain observed IPv4 fields; do not claim a complete address inventory.

    A global input or record/address budget breach discards the whole prefix.
    Unsupported boundaries end ownership. Rows before that boundary remain
    explicitly partial; later fields cannot leak into a prior interface.
    """
    if type(text) is not str:
        raise TypeError('IP interface parser requires a string')
    result = {'rows': [], 'recognized': False, 'unparsed_lines': [], 'unparsed_count': 0,
              'known_unmodeled_lines': 0,
              'coverage': ('declared IOS XE local IPv4 observation subset; exact names; '
                           'no IPv6, default-VRF, address inventory or unique-owner inference')}
    current = None
    seen = {}
    address_lines = 0
    helper_continuation = False

    def issue(number, code, description):
        result['unparsed_count'] += 1
        if len(result['unparsed_lines']) < MAX_DIAGNOSTICS:
            result['unparsed_lines'].append(f'Line {number}: {description}'[:512])
        if current is not None:
            current['complete'] = False
            if code not in current['diagnostics'] and len(current['diagnostics']) < MAX_ROW_DIAGNOSTICS:
                current['diagnostics'].append(code)

    def reject_all(number, reason):
        issue(number, reason, reason.replace('_', ' '))
        result.update(rows=[], recognized=False, budget_exceeded=reason)
        return result

    def conflict(field, number, code):
        if field not in current['conflicting_fields']:
            current['conflicting_fields'].append(field)
        if field == 'addresses':
            current['addresses'] = []
        elif field in ('routing_context', 'tunnel_context'):
            current[field] = {'state': 'conflicting', 'name': None}
        elif field == 'unnumbered':
            current[field] = {'state': 'conflicting', 'borrowed_address': None}
        issue(number, code, code.replace('_', ' '))

    def finish(last):
        nonlocal current
        if current is None:
            return
        current['source_span']['end_line'] = last
        if current['addresses'] and current['ip_processing'] == 'disabled':
            conflict('addresses', last, 'disabled_with_numbered_address')
        if current['addresses'] and current['unnumbered']['state'] != 'unobserved':
            conflict('addresses', last, 'numbered_and_unnumbered_conflict')
        result['rows'].append(current)
        current = None

    def barrier(number, description):
        issue(number, 'ownership_boundary', description)
        finish(number - 1)

    if len(text) > MAX_TEXT_CHARS:
        return reject_all(1, 'text_budget_exceeded')
    lines = text.split('\n')
    if text.endswith('\n'):
        lines.pop()
    if len(lines) > MAX_LINES:
        return reject_all(1, 'line_budget_exceeded')

    for number, raw in enumerate(lines, 1):
        line = raw[:-1] if raw.endswith('\r') else raw
        if len(line) > MAX_LINE_CHARS:
            return reject_all(number, 'raw_line_budget_exceeded')
        if _unsafe(line):
            helper_continuation = False
            barrier(number, 'Unsupported control character; record ownership ended')
            continue
        if not line.strip(' \t'):
            helper_continuation = False
            continue
        body = line.strip(' \t')
        header = _HEADER.fullmatch(line.rstrip(' ')) if not line.startswith((' ', '\t')) else None
        if header and any('0' <= c <= '9' for c in header['name']):
            finish(number - 1)
            if len(result['rows']) >= MAX_RECORDS:
                return reject_all(number, 'record_budget_exceeded')
            current = {'interface': header['name'], 'interface_raw': header['name'],
                       'oper_state_raw': header['oper'], 'protocol_state_raw': header['protocol'],
                       'addresses': [], 'routing_context': {'state': 'unknown', 'name': None},
                       'tunnel_context': {'state': 'unknown', 'name': None},
                       'unnumbered': {'state': 'unobserved', 'borrowed_address': None},
                       'ip_processing': 'unobserved', 'complete': True,
                       'conflicting_fields': [], 'diagnostics': [],
                       'source_span': {'start_line': number, 'end_line': number}}
            if header['name'] in seen:
                prior = seen[header['name']]
                prior.update(duplicate_interface=True, complete=False)
                if ('duplicate_interface' not in prior['diagnostics']
                        and len(prior['diagnostics']) < MAX_ROW_DIAGNOSTICS):
                    prior['diagnostics'].append('duplicate_interface')
                current['duplicate_interface'] = True
                issue(number, 'duplicate_interface', 'Duplicate exact interface name; no preferred record')
            else:
                seen[header['name']] = current
            helper_continuation = False
            continue
        if not line.startswith((' ', '\t')):
            helper_continuation = False
            barrier(number, 'Unsupported or malformed interface boundary')
            continue
        if current is None:
            issue(number, 'outside_record', 'Field outside a valid interface record')
            continue

        match = _ADDRESS.fullmatch(body)
        if match:
            helper_continuation = False
            address_lines += 1
            current.setdefault('address_line_count', 0)
            current['address_line_count'] += 1
            if address_lines > MAX_TOTAL_ADDRESSES:
                return reject_all(number, 'total_address_budget_exceeded')
            if current['address_line_count'] > MAX_ADDRESSES_PER_RECORD:
                return reject_all(number, 'record_address_budget_exceeded')
            try:
                address = _ipv4(match['address'])
                prefix = int(match['prefix']) if match['prefix'] is not None else _prefix(match['mask'])
                if not 0 <= prefix <= 32:
                    raise ValueError('invalid prefix')
                network = str(ipaddress.IPv4Network((address, prefix), strict=False))
            except ValueError:
                conflict('addresses', number, 'invalid_ipv4_address_or_mask')
                continue
            if 'addresses' in current['conflicting_fields']:
                continue
            role = 'primary' if match['label'] == 'Internet address is' else 'secondary'
            if (any(a['address'] == str(address) for a in current['addresses'])
                    or role == 'primary' and any(a['role'] == 'primary' for a in current['addresses'])):
                conflict('addresses', number, 'duplicate_or_conflicting_numbered_address')
                continue
            current['addresses'].append({'family': 4, 'address': str(address), 'prefix_length': prefix,
                                         'role': role, 'network': network, 'source_line': number})
            continue
        if body.startswith(('Internet address', 'Secondary address')):
            helper_continuation = False
            conflict('addresses', number, 'unsupported_numbered_address_form')
            continue
        match = _VRF.fullmatch(body)
        if match:
            helper_continuation = False
            key = 'tunnel_context' if match['tunnel'] else 'routing_context'
            context = current[key]
            if context['state'] == 'conflicting':
                continue
            if context['state'] == 'observed' and context['name'] != match['name']:
                conflict(key, number, 'conflicting_' + key)
            elif context['state'] == 'unknown':
                current[key] = {'state': 'observed', 'name': match['name'], 'source_line': number}
            continue
        if re.match(r'(?:Tunnel +)?VPN\b', body, re.I | re.A):
            helper_continuation = False
            key = 'tunnel_context' if body.lower().startswith('tunnel ') else 'routing_context'
            conflict(key, number, 'unsupported_' + key)
            continue
        match = _UNNUMBERED.fullmatch(body)
        if match:
            helper_continuation = False
            try:
                address = str(_ipv4(match['address']))
            except ValueError:
                conflict('unnumbered', number, 'invalid_unnumbered_reference')
                continue
            value = current['unnumbered']
            if value['state'] == 'conflicting':
                continue
            if value['state'] == 'observed' and value['borrowed_address'] != address:
                conflict('unnumbered', number, 'conflicting_unnumbered_reference')
            elif value['state'] == 'unobserved':
                current['unnumbered'] = {'state': 'observed', 'borrowed_address': address,
                                         'source_line': number}
            continue
        if body.startswith('Interface is unnumbered'):
            helper_continuation = False
            conflict('unnumbered', number, 'unsupported_unnumbered_form')
            continue
        if _DISABLED.fullmatch(body):
            helper_continuation = False
            current['ip_processing'] = 'disabled'
            current.setdefault('ip_processing_source_line', number)
            continue
        if _MTU.fullmatch(body) or _ACL.fullmatch(body):
            helper_continuation = False
            result['known_unmodeled_lines'] += 1
            continue
        helper = _HELPER.fullmatch(body)
        try:
            if helper:
                _ipv4(helper['address'])
            elif helper_continuation:
                _ipv4(body)
            else:
                raise ValueError('not helper')
        except ValueError:
            helper_continuation = False
        else:
            helper_continuation = True
            result['known_unmodeled_lines'] += 1
            continue
        barrier(number, 'Unsupported IP interface line; record ownership ended')
    finish(len(lines))
    result['recognized'] = bool(result['rows'])
    if not result['rows'] and not result['unparsed_count']:
        issue(1, 'no_supported_records', 'No supported interface record; empty inventory is not established')
    return result
