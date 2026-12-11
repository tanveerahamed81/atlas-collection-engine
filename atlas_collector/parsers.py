"""Original parsers with explicit IOS XE and IOS XR dispatch.

Rows retain provenance at the calling command record. Unparsed lines are
reported, and unknown output is never silently reported as an empty table.
"""
from __future__ import annotations
import ipaddress
import re
from .contracts import CollectionError, Neighbor, RouteContext
from .scope import canonical_address


def canonical_interface(value: str) -> str:
    prefixes = (('TwentyFiveGigE', 'TwentyFiveGigE'), ('FortyGigabitEthernet', 'FortyGigabitEthernet'),
                ('HundredGigE', 'HundredGigE'), ('TenGigabitEthernet', 'TenGigabitEthernet'),
                ('GigabitEthernet', 'GigabitEthernet'), ('FastEthernet', 'FastEthernet'),
                ('Port-channel', 'Port-channel'), ('Vlan', 'Vlan'), ('Loopback', 'Loopback'),
                ('Twe', 'TwentyFiveGigE'), ('Te', 'TenGigabitEthernet'), ('Gi', 'GigabitEthernet'),
                ('Fa', 'FastEthernet'), ('Po', 'Port-channel'), ('Vl', 'Vlan'), ('Lo', 'Loopback'))
    for short, full in prefixes:
        if re.match(r'^' + re.escape(short) + r'\d', value, re.I):
            return full + value[len(short):]
    return value


def canonical_mac(value: str) -> str | None:
    raw = re.sub(r'[.:-]', '', value).lower()
    if not re.fullmatch(r'[0-9a-f]{12}', raw):
        return None
    return ':'.join(raw[i:i + 2] for i in range(0, 12, 2))


def parse_arp(text: str) -> dict:
    rows, ignored, recognized = [], [], False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith('Protocol') and 'Address' in line:
            recognized = True
            continue
        parts = line.split()
        if len(parts) >= 6 and parts[0] == 'Internet':
            try:
                address = str(ipaddress.IPv4Address(parts[1]))
            except ValueError:
                ignored.append(line)
                continue
            mac = canonical_mac(parts[3])
            if mac:
                rows.append({'ip': address, 'mac': mac, 'interface': canonical_interface(parts[5]),
                             'age_minutes': int(parts[2]) if parts[2].isdigit() else None,
                             'age_raw': parts[2]})
                recognized = True
                continue
            if parts[3].lower() == 'incomplete':
                rows.append({'ip': address, 'mac': None, 'interface': canonical_interface(parts[5]),
                             'state': 'incomplete', 'age_raw': parts[2]})
                recognized = True
                continue
        ignored.append(line)
    return {'rows': rows, 'recognized': recognized, 'unparsed_lines': [v[:512] for v in ignored[:100]], 'unparsed_count': len(ignored)}


def parse_mac(text: str) -> dict:
    rows, ignored, recognized = [], [], False
    declared_count = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if 'Mac Address Table' in line or ('Vlan' in line and 'Mac Address' in line):
            recognized = True
            continue
        if line.startswith('Total Mac Addresses'):
            value = line.rsplit(':', 1)[-1].strip()
            if value.isdigit():
                declared_count = int(value)
            else:
                ignored.append(line)
            continue
        if re.fullmatch(r'[-+\s]+', line):
            continue
        parts = line.lstrip('* ').split()
        if len(parts) >= 4 and parts[0].isdigit():
            mac = canonical_mac(parts[1])
            vlan = int(parts[0])
            if mac and 1 <= vlan <= 4094:
                rows.append({'vlan': vlan, 'mac': mac, 'type': parts[2].lower(),
                             'interfaces': [canonical_interface(v.strip()) for v in ''.join(parts[3:]).split(',') if v.strip()]})
                recognized = True
                continue
        ignored.append(line)
    if declared_count is not None:
        if declared_count != len(rows):
            ignored.append(f'MAC count mismatch: declared {declared_count}, parsed {len(rows)}')
        elif declared_count == 0 and not ignored:
            recognized = True
    return {'rows': rows, 'recognized': recognized, 'unparsed_lines': [v[:512] for v in ignored[:100]], 'unparsed_count': len(ignored)}


def parse_lldp(text: str) -> dict:
    rows, current, ignored, recognized = [], {}, [], False
    declared_count = None
    def flush():
        nonlocal current, recognized
        if current and 'local_port' in current and 'remote_port' in current:
            current.setdefault('management_addresses', [])
            rows.append(current)
            recognized = True
        elif current:
            ignored.append('Incomplete LLDP neighbor record')
        current = {}
    in_management = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('Local Intf:') or line.startswith('Local Interface:'):
            flush()
            current['local_port'] = canonical_interface(line.split(':', 1)[1].strip())
            in_management = False
        elif line.startswith('Port id:'):
            current['remote_port'] = canonical_interface(line.split(':', 1)[1].strip())
        elif line.startswith('System Name:'):
            current['remote_name'] = line.split(':', 1)[1].strip() or None
        elif line.startswith('Chassis id:'):
            current['chassis_id'] = line.split(':', 1)[1].strip()
        elif line.startswith('Management Addresses:'):
            in_management = True
        elif in_management and re.match(r'^(?:IP|IPv4|IPv6):', line):
            try:
                value = canonical_address(line.split(':', 1)[1].strip())
                current.setdefault('management_addresses', []).append(value)
            except Exception:
                ignored.append(line)
        elif line.startswith('Total entries displayed:'):
            value = line.split(':', 1)[1].strip()
            if value.isdigit():
                declared_count = int(value)
            else:
                ignored.append(line)
        elif re.fullmatch(r'[-=]+', line):
            in_management = False
        else:
            in_management = False
            # These fields are known but not interpreted in this collection slice.
            if not line.startswith(('System Description:', 'Time remaining:', 'System Capabilities:', 'Enabled Capabilities:', 'Port Description:', 'MED Information:', 'Auto Negotiation:', 'Physical media capabilities:', 'Media Attachment Unit type:', 'Vlan ID:', 'Peer Source MAC:')):
                ignored.append(line)
    flush()
    if declared_count is not None:
        if declared_count != len(rows):
            ignored.append(f'LLDP count mismatch: declared {declared_count}, parsed {len(rows)}')
        elif declared_count == 0 and not ignored:
            recognized = True
    return {'rows': rows, 'recognized': recognized, 'unparsed_lines': [v[:512] for v in ignored[:100]], 'unparsed_count': len(ignored)}


def parse(kind: str, text: str, *, context: RouteContext | None = None) -> dict:
    from .interfaces import parse_interfaces
    from .ip_interfaces import parse_ip_interfaces
    from .cdp import parse_cdp
    from .inventory import parse_inventory
    from .switchport import parse_switchport
    from .vlans import parse_vlans
    from .vrfs import parse_vrfs
    from .routes import parse_routes
    from .xr_neighbors import parse_xr_lldp, parse_xr_cdp
    from .xr_interfaces import parse_xr_interfaces
    from .xr_support import parse_xr_inventory
    if kind == 'routes':
        return parse_routes(text, context=context)
    if context is not None:
        raise CollectionError('context_requires_route_parser')
    return {'arp': parse_arp, 'mac': parse_mac, 'lldp': parse_lldp,
            'interfaces': parse_interfaces, 'ip_interfaces': parse_ip_interfaces, 'cdp': parse_cdp,
            'inventory': parse_inventory, 'switchport': parse_switchport,
            'vlans': parse_vlans, 'vrfs': parse_vrfs,
            'xr_lldp': parse_xr_lldp, 'xr_cdp': parse_xr_cdp,
            'xr_interfaces': parse_xr_interfaces, 'xr_inventory': parse_xr_inventory}[kind](text)


def neighbors_from_lldp(parsed: dict, *, limit=1000) -> list[Neighbor]:
    neighbors, seen = [], set()
    for row in parsed['rows']:
        for address in row['management_addresses']:
            if address not in seen:
                seen.add(address)
                neighbors.append(Neighbor(address, 'lldp', 'lldp', row.get('remote_name'), row.get('local_port'), row.get('remote_port')))
                if len(neighbors) >= limit:
                    return neighbors
    return neighbors
