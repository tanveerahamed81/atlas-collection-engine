"""Independent, bounded observations from one commanded IOS XE IPv4 RIB.

The caller binds the exact default or named-VRF command before parsing. Output
never selects a namespace or a new command. This does not resolve forwarding,
discover peers, or synthesize routes from gateway summaries. Explicit local
routes are retained. Missing fields stay None; an incomplete path cannot become
an empty complete route.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from ipaddress import IPv4Address, IPv4Network
import re

from .contracts import CollectionError, RouteContext
from .parsers import canonical_interface


_MAX_INPUT_CHARACTERS = 2_000_000
_MAX_LINES = 50_000
_MAX_ROWS = 4096
_MAX_HOPS = 64
_MAX_LINE = 4096
_CONTEXT = {'address_family': 'ipv4', 'routing_table': 'default', 'vrf': None,
            'command': 'show ip route'}
_PROTOCOLS = {'C': 'connected', 'L': 'local', 'S': 'static', 'R': 'rip',
              'B': 'bgp', 'D': 'eigrp', 'O': 'ospf', 'i': 'isis',
              'l': 'lisp', 'm': 'omp'}
_DETAILS = {'D': {'EX'}, 'O': {'IA', 'N1', 'N2', 'E1', 'E2'},
            'i': {'L1', 'L2', 'ia', 'su'}}
_IP_TOKEN = r'[0-9]+(?:\.[0-9]+){3}'
_HEADING = re.compile(
    r'^(?P<code>[A-Za-z][A-Za-z0-9*+%]*)(?: +(?P<detail>[A-Za-z][A-Za-z0-9+]*))? +'
    r'(?P<prefix>' + _IP_TOKEN + r'(?:/[0-9]+)?)(?: +(?P<mask>' + _IP_TOKEN + r'))?'
    r'(?: +(?P<body>.*))?$')
_SUBNET = re.compile(
    r'^(?P<network>' + _IP_TOKEN + r')(?:/(?P<length>[0-9]+)| +(?P<mask>' + _IP_TOKEN + r'))?'
    r' +is +(?P<variable>variably +)?subnetted, +[0-9]+ +subnets?'
    r'(?:, +[0-9]+ +masks?)?$')
_DISTANCE = re.compile(r'^\[([0-9]{1,3})/([0-9]{1,10})\] *(.*)$')
_AGE = re.compile(r'(?:[0-9]{1,2}:[0-5][0-9]:[0-5][0-9]|[0-9]{1,6}[wdhy](?:[0-9]{1,6}[wdhy])?)')
_VRF_NAME = re.compile(r'[A-Za-z0-9_:.@/-]{1,64}')
_INTERFACE = re.compile(
    r'(?:GigabitEthernet|Gi|TenGigabitEthernet|Te|TwentyFiveGigE|Twe|'
    r'FortyGigabitEthernet|FortyGigE|Fo|HundredGigabitEthernet|HundredGigE|Hu|'
    r'TwoHundredGigE|FourHundredGigE|FastEthernet|Fa|Ethernet|Eth|Et|'
    r'Loopback|Lo|Vlan|Vl|Port-channel|Po|Tunnel|Tu|Null|Serial|Se|'
    r'Dialer|Di|BDI|BVI|Virtual-Access|Virtual-Template|Vi|Cellular|Ce)'
    r'[0-9]+(?:[/:.][0-9]+)*', re.I)
_CONTEXT_HEADER = re.compile(
    r'^(?:Routing\s+Table\b|VRF\b|IP(?:v[46])?\s+(?:Route|Routing)\s+Table\b|'
    r'IPv6\b|Address\s+Family\b)', re.I)
_NAMED_CONTEXT_HEADER = re.compile(r'Routing Table: ([A-Za-z0-9][A-Za-z0-9_.:-]{0,63})')
_GATEWAY = re.compile(
    r'^Gateway of last resort is (?P<address>' + _IP_TOKEN + r') to network '
    r'(?P<destination>' + _IP_TOKEN + r'(?:/[0-9]+)?)$')
_DEFAULT_GATEWAY = re.compile(r'^Default gateway is (?P<address>' + _IP_TOKEN + r')$')
_LEGEND_LINE = re.compile(r'^(?:[A-Za-z0-9*+%?]+ +- +[^,]+)(?:, +[A-Za-z0-9*+%?]+ +- +[^,]+)*$')


def _ip(value: str) -> str:
    if len(value) > 15:
        raise ValueError('IPv4 address exceeds the supported length')
    return str(IPv4Address(value))


def _length(value: str, dotted: bool = False) -> int:
    if dotted:
        bits = int(IPv4Address(_ip(value)))
        inverse = bits ^ 0xffffffff
        if inverse & (inverse + 1):
            raise ValueError('Subnet mask is not contiguous')
        return bits.bit_count()
    if not re.fullmatch(r'[0-9]{1,2}', value) or int(value) > 32:
        raise ValueError('Prefix length is outside 0..32')
    return int(value)


def _vrf_prefix(value: str) -> tuple[str | None, str]:
    """Consume one explicit next-hop context; never change the route table."""
    if not value.startswith('('):
        return None, value
    closing = value.find(')')
    if closing == -1:
        raise ValueError('Unclosed next-hop VRF annotation')
    label = value[1:closing]
    prefix = 'nexthop in vrf '
    if label.startswith(prefix):
        label = label[len(prefix):]
    if not _VRF_NAME.fullmatch(label):
        raise ValueError('Unsupported next-hop VRF name')
    return label, value[closing + 1:].strip()


def _hop(body: str, raw: str, number: int) -> dict:
    """Parse a self-contained path; no distance, metric or IP is inherited."""
    result = {'address': None, 'interface': None, 'interface_raw': None,
              'administrative_distance': None, 'metric': None, 'age_raw': None,
              'next_hop_vrf': None, 'kind': None,
              'source_span': {'start_line': number, 'end_line': number},
              'raw_lines': [raw]}
    distance = _DISTANCE.fullmatch(body)
    if distance:
        ad, metric = int(distance[1]), int(distance[2])
        if ad > 255 or metric > 0xffffffff:
            raise ValueError('Route distance or metric exceeds its supported range')
        result['administrative_distance'], result['metric'] = ad, metric
        rest = distance[3]
        if rest.startswith('via '):
            address, separator, rest = rest[4:].partition(' ')
            # The comma may immediately follow the address.
            if ',' in address:
                address, _, attached = address.partition(',')
                rest = ',' + attached + ((' ' + rest) if separator else '')
            result['address'] = _ip(address)
            result['kind'] = 'via'
            result['next_hop_vrf'], rest = _vrf_prefix(rest.strip())
        elif rest.startswith(','):
            result['kind'] = 'interface'
        else:
            raise ValueError('Distance/metric path lacks a supported via or interface clause')
    else:
        clauses = {'is directly connected': 'connected', 'is a summary': 'summary'}
        clause = next((p for p in clauses if body.startswith(p)), None)
        if clause is None:
            raise ValueError('Unsupported or malformed route path')
        result['kind'] = clauses[clause]
        rest = body[len(clause):].strip()
        result['next_hop_vrf'], rest = _vrf_prefix(rest)

    if rest and not rest.startswith(','):
        raise ValueError('Unsupported text after the route path')
    fields = [x.strip() for x in rest[1:].split(',')] if rest else []
    if any(not x for x in fields) or len(fields) > 2:
        raise ValueError('Unsupported route path field count')

    if fields and _AGE.fullmatch(fields[0]):
        result['age_raw'] = fields.pop(0)
    if fields:
        if len(fields) != 1:
            raise ValueError('Unknown route age or trailing path fields')
        interface = fields[0]
        # Recovered direct/summary forms can put a VRF after the interface.
        if result['kind'] in ('connected', 'summary') and ' (' in interface:
            interface, _, suffix = interface.partition(' (')
            vrf, remainder = _vrf_prefix('(' + suffix)
            if remainder or result['next_hop_vrf'] is not None:
                raise ValueError('Conflicting next-hop VRF annotations')
            result['next_hop_vrf'] = vrf
        if len(interface) > 128 or not _INTERFACE.fullmatch(interface):
            raise ValueError('Unsupported route interface token')
        result['interface_raw'] = interface
        result['interface'] = canonical_interface(interface)
    if result['kind'] != 'via' and result['interface'] is None:
        raise ValueError('Direct, summary or interface path lacks an interface')
    return result


def parse_routes(text: str, *, context: RouteContext | None = None) -> dict:
    """Parse one command-bound IPv4 RIB with explicit context and bounds.

    A bare prefix obtains a mask only from an adjacent, explicitly masked,
    non-variable subnet heading. That heading's slash describes its children,
    not a containing supernet. Blank lines, malformed records and unknown text
    clear mask and continuation ownership. Any table/VRF/address-family header
    fences the rest of default-command output, including a VRF named default.
    Oversize or control-bearing lines also fence the rest: their context cannot
    be trusted. Ordinary CRLF separators remain supported and raw CR is kept.

    A named context must be a validated RouteContext for the exact planned
    command. Headerless rows carry that requested context with a planned-command
    provenance basis; the body does not independently prove the namespace.
    One exact "Routing Table: <name>" heading may precede any route, prefix,
    path or gateway data, with case-sensitive agreement to the bound name.
    Its raw text is retained as concordant output, never as a context authority.
    Duplicate, late, mismatched or unsupported context headings fence the rest.
    Otherwise unclassified text fences named output, since it could conceal
    an unrecognized or wrapped context heading. Recognized legend, gateway,
    subnet, route and path forms retain their bounded diagnostic behavior.

    Valid paths survive a malformed sibling with complete=False. A route with
    no valid path is omitted. Identical and conflicting duplicates remain
    separate observations and produce diagnostics. Once a retained identity
    group conflicts, every earlier and later member carries that conflict;
    input order must not select an apparently unconflicted duplicate. Omitted
    paths do not establish new facts. No empty-success grammar is claimed;
    recognized requires at least one usable route observation.
    """
    if context is None:
        requested_context = dict(_CONTEXT)
    else:
        if type(context) is not RouteContext:
            raise CollectionError('invalid_route_context')
        # Revalidate a fresh immutable snapshot, including against deliberate
        # bypasses of frozen dataclass assignment at a caller boundary.
        requested_context = asdict(RouteContext(
            context.address_family, context.routing_table, context.vrf, context.command))
    named_context = requested_context['routing_table'] == 'vrf'
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    current: dict | None = None
    inherited_mask: int | None = None
    mask_span: dict | None = None
    blocked_context = False
    fenced_from_line: int | None = None
    observed_context: dict | None = None
    route_data_seen = False
    legend = False
    gateways: list[dict] = []
    prefix_groups: dict[str, dict] = {}

    def note(message: str, number: int) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            diagnostics.append(f'Line {number}: {message}'[:512])

    def provenance() -> dict:
        return {'basis': 'planned_command', 'observed_context': deepcopy(observed_context)}

    def envelope() -> dict:
        result = {'rows': rows, 'recognized': bool(rows), 'context': dict(requested_context),
                  'gateway_observations': gateways, 'unparsed_lines': diagnostics,
                  'unparsed_count': diagnostic_count}
        if named_context:
            result['context_provenance'] = {**provenance(), 'fenced_from_line': fenced_from_line}
        return result

    def signature(row: dict) -> tuple:
        return (row['protocol_code'], row['protocol_detail'], row['candidate_default'],
                tuple((p['kind'], p['address'], p['interface'],
                       p['administrative_distance'], p['metric'], p['next_hop_vrf'])
                      for p in row['next_hops']))

    def finish(incomplete: bool = False) -> None:
        nonlocal current
        if current is None:
            return
        if incomplete:
            current['complete'] = False
        if not current['next_hops']:
            note('Incomplete route: no valid adjacent path', current['source_span']['start_line'])
        else:
            group = prefix_groups.get(current['prefix'])
            if group is not None:
                group['rows'][0]['duplicate_prefix'] = current['duplicate_prefix'] = True
                note('Duplicate route prefix retained: ' + current['prefix'],
                     current['source_span']['start_line'])
                if not group['conflict'] and group['signature'] != signature(current):
                    # Only the first contradiction needs a walk over the
                    # earlier members. Future members inherit the group flag.
                    group['conflict'] = True
                    for old in group['rows']:
                        old['conflicting_observation'] = True
                if group['conflict']:
                    current['conflicting_observation'] = True
                    note('Conflicting route observations retained: ' + current['prefix'],
                         current['source_span']['start_line'])
                group['rows'].append(current)
            else:
                prefix_groups[current['prefix']] = {
                    'rows': [current], 'signature': signature(current), 'conflict': False}
            rows.append(current)
        current = None

    def barrier(number: int, message: str) -> None:
        nonlocal inherited_mask, mask_span, legend
        finish(incomplete=True)
        inherited_mask = mask_span = None
        legend = False
        note(message, number)

    def fence(number: int, message: str) -> None:
        nonlocal blocked_context, fenced_from_line
        barrier(number, message)
        blocked_context = True
        if fenced_from_line is None:
            fenced_from_line = number

    def add_path(body: str, raw: str, number: int) -> None:
        assert current is not None
        if len(current['next_hops']) >= _MAX_HOPS:
            current['complete'] = False
            note('Route path limit 64 reached; further paths omitted', number)
            return
        path = _hop(body, raw, number)
        identity = ('kind', 'address', 'interface', 'next_hop_vrf')
        matches = [old for old in current['next_hops']
                   if all(old[k] == path[k] for k in identity)]
        if matches:
            # A first-match comparison loses earlier equal duplicates when a
            # later observation contradicts them. The path budget bounds this
            # group scan to at most 63 retained observations.
            conflict = any(old.get('conflicting_observation') or
                           any(old[k] != path[k] for k in ('administrative_distance', 'metric'))
                           for old in matches)
            for member in (*matches, path):
                member['duplicate_path'] = True
                if conflict:
                    member['conflicting_observation'] = True
            current['complete'] = False
            note('Duplicate next-hop identity retained', number)
            if conflict:
                note('Conflicting distance/metric for next-hop identity', number)
        current['next_hops'].append(path)
        if number != current['source_span']['start_line']:
            current['raw_lines'].append(raw)
        current['source_span']['end_line'] = number

    if len(text) > _MAX_INPUT_CHARACTERS:
        note('Route input exceeds 2000000 characters; entire input omitted', 1)
        return envelope()
    # Split only actual LF records. Python splitlines() would erase VT/FF and
    # other control separators that could conceal a change of routing context.
    lines = text.split('\n')
    if len(lines) > _MAX_LINES:
        note('Route input exceeds 50000 lines; entire input omitted', 1)
        return envelope()

    for number, raw in enumerate(lines, 1):
        # Inspect lines before strip(): control-only and overlong
        # whitespace lines must not look like harmless record separators.
        checked = raw[:-1] if raw.endswith('\r') else raw
        if len(raw) > _MAX_LINE or any(ord(c) < 32 or ord(c) == 127 for c in checked):
            fence(number, 'Unsupported route line length or control character; subsequent context unknown')
            continue
        if named_context and not checked.isascii():
            fence(number, 'Non-ASCII named-VRF route line; subsequent context unknown')
            continue
        line = raw.strip()
        if not line:
            finish()
            inherited_mask = mask_span = None
            legend = False
            continue
        if _CONTEXT_HEADER.match(line):
            # Cisco's exact single-table heading is concordant only when it
            # precedes all route data and agrees with the planned command.
            # No later heading, including a matching one, can clear a fence.
            heading = _NAMED_CONTEXT_HEADER.fullmatch(checked) if named_context else None
            if (heading and not blocked_context and observed_context is None
                    and not route_data_seen and heading[1] == requested_context['vrf']):
                finish()
                inherited_mask = mask_span = None
                legend = False
                observed_context = {
                    'routing_table': 'vrf', 'vrf': heading[1],
                    'source_span': {'start_line': number, 'end_line': number},
                    'raw_lines': [raw],
                }
                continue
            scope = 'named-VRF' if named_context else 'default'
            fence(number, f'Unexpected table/VRF/address-family header in {scope} IPv4 output: ' + line)
            continue
        if blocked_context:
            note('Line fenced by an unexpected routing context: ' + line, number)
            continue
        if line.startswith('Codes:'):
            finish()
            inherited_mask = mask_span = None
            legend = True
            if not _LEGEND_LINE.fullmatch(line[6:].strip()):
                note('Unsupported route code legend: ' + line, number)
            continue
        if legend and raw[:1].isspace() and _LEGEND_LINE.fullmatch(line):
            continue
        legend = False

        gateway_match = _GATEWAY.fullmatch(line) or _DEFAULT_GATEWAY.fullmatch(line)
        if gateway_match or line == 'Gateway of last resort is not set':
            route_data_seen = True
            finish()
            inherited_mask = mask_span = None
            try:
                gateway = {'state': 'unset', 'address': None, 'destination_raw': None,
                           'source_span': {'start_line': number, 'end_line': number},
                           'raw_lines': [raw]}
                if gateway_match:
                    gateway['state'] = 'set'
                    gateway['address'] = _ip(gateway_match['address'])
                    destination = gateway_match.groupdict().get('destination')
                    if destination:
                        if '/' in destination:
                            ip, slash = destination.split('/')
                            IPv4Network(f'{_ip(ip)}/{_length(slash)}', strict=True)
                        else:
                            _ip(destination)
                    gateway['destination_raw'] = destination
                if len(gateways) < 16:
                    if gateways:
                        note('Repeated gateway summary retained; no route inferred', number)
                    gateways.append(gateway)
                else:
                    note('Gateway summary limit 16 reached; further summaries omitted', number)
            except ValueError as exc:
                note('Malformed gateway summary: ' + str(exc), number)
            continue

        subnet = _SUBNET.fullmatch(line)
        if subnet:
            route_data_seen = True
            finish()
            inherited_mask = mask_span = None
            try:
                _ip(subnet['network'])
                mask = (_length(subnet['length']) if subnet['length'] is not None else
                        _length(subnet['mask'], True) if subnet['mask'] is not None else None)
                if not subnet['variable'] and mask is not None:
                    inherited_mask = mask
                    mask_span = {'start_line': number, 'end_line': number}
                elif not subnet['variable']:
                    note('Subnet heading provides no explicit child mask', number)
            except ValueError as exc:
                note('Malformed subnet heading: ' + str(exc), number)
            continue

        heading = _HEADING.fullmatch(line)
        if heading:
            route_data_seen = True
            finish()
            if len(rows) >= _MAX_ROWS:
                note('Route record limit 4096 reached; remaining input omitted', number)
                break
            try:
                code_text = heading['code']
                code = code_text[0]
                rest = code_text[1:]
                candidate = '*' in rest
                if rest.count('*') > 1:
                    raise ValueError('Repeated candidate-default marker')
                detail = rest.replace('*', '') or heading['detail']
                if rest.replace('*', '') and heading['detail']:
                    raise ValueError('Conflicting route protocol details')
                if code not in _PROTOCOLS or (detail and detail not in _DETAILS.get(code, set())):
                    raise ValueError('Unsupported route protocol or subtype')
                prefix_raw = heading['prefix']
                if '/' in prefix_raw:
                    ip, slash = prefix_raw.split('/')
                    mask = _length(slash)
                    if heading['mask']:
                        raise ValueError('Both slash and dotted masks supplied')
                    mask_source = 'explicit'
                else:
                    ip = prefix_raw
                    if heading['mask']:
                        mask = _length(heading['mask'], True)
                        prefix_raw += ' ' + heading['mask']
                        mask_source = 'explicit'
                    else:
                        mask = inherited_mask
                        mask_source = 'subnet_header'
                        if mask is None:
                            raise ValueError('Route has no explicit or active subnet-header mask')
                network = IPv4Network(f'{_ip(ip)}/{mask}', strict=True)
                current = {'address_family': requested_context['address_family'],
                           'routing_table': requested_context['routing_table'],
                           'vrf': requested_context['vrf'],
                           'prefix': str(network), 'prefix_raw': prefix_raw,
                           'prefix_length': mask, 'mask_source': mask_source,
                           'protocol': _PROTOCOLS[code], 'protocol_code': code,
                           'protocol_detail': detail, 'candidate_default': candidate,
                           'next_hops': [], 'complete': True,
                           'source_span': {'start_line': number, 'end_line': number},
                           'raw_lines': [raw]}
                if named_context:
                    current['command'] = requested_context['command']
                    current['context_provenance'] = provenance()
                if mask_source == 'subnet_header':
                    current['mask_source_span'] = dict(mask_span)
                if heading['body']:
                    add_path(heading['body'], raw, number)
            except ValueError as exc:
                barrier(number, 'Malformed or unsupported route: ' + str(exc))
            continue

        if raw[:1].isspace() and (line.startswith('[') or line.startswith('is ')):
            route_data_seen = True
            if current is None:
                barrier(number, 'Orphan route continuation: ' + line)
            else:
                try:
                    add_path(line, raw, number)
                except ValueError as exc:
                    barrier(number, 'Malformed route continuation: ' + str(exc))
            continue
        if named_context:
            fence(number, 'Unsupported named-VRF route output; subsequent context unknown: ' + line)
        else:
            barrier(number, 'Unsupported route output: ' + line)

    finish()
    if not rows and diagnostic_count == 0:
        scope = 'named-VRF' if named_context else 'default'
        note(f'No complete {scope} IPv4 route record established; empty state is unknown', 1)
    return envelope()
