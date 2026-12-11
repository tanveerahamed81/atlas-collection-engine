"""Evidence-linked platform detection and conservative collection plans.

This registry is original code. Recognizing a device is separate from qualifying
its commands. Probe order is bounded; an unrecognized output stops collection.
"""
from __future__ import annotations
import re
from .contracts import CollectionError, CommandSpec, Fingerprint, InventorySource, RouteContext

FINGERPRINT_EVIDENCE = ('SRC-C16', 'SRC-showVersion', 'REA-identification')


def fingerprint(text: str) -> Fingerprint:
    signatures = [
        ('iosxe', r'Cisco IOS XE Software,\s*Version\s+([^\s,]+)'),
        ('iosxr', r'Cisco IOS XR Software,\s*Version\s+([^\s,]+)'),
        ('nxos', r'(?:NXOS|NX-OS)(?:\s+software)?\s*(?::\s*)?(?:version|Version)\s+([^\s,]+)'),
        ('ios', r'Cisco IOS Software[^\n]*?Version\s+([^\s,]+)'),
    ]
    detected = []
    for os_name, pattern in signatures:
        # Repeated identical banners add no independent identity. Conflicting
        # versions of one family are ambiguous, just like conflicting families.
        # Never let the first banner authorize a profile while hiding a later one.
        for match in re.finditer(pattern, text, re.I):
            candidate = (os_name, match.group(1))
            if candidate not in detected:
                detected.append(candidate)
    # IOS XE output often includes a secondary IOSd version banner.
    if any(v[0] == 'iosxe' for v in detected):
        detected = [v for v in detected if v[0] != 'ios']
    if len(detected) != 1:
        return Fingerprint(confidence='ambiguous' if detected else 'unknown', evidence=FINGERPRINT_EVIDENCE)
    os_name, version = detected[0]
    if os_name == 'nxos' and not re.search(r'Cisco|Nexus', text, re.I):
        return Fingerprint(confidence='unknown', evidence=FINGERPRINT_EVIDENCE)
    model_match = re.search(r'(?im)^\s*(?:Model [Nn]umber\s*:\s*|[Cc]isco\s+)(C\d[A-Za-z0-9/+_-]*|N\d[A-Za-z0-9/+_-]*|ASR[A-Za-z0-9/+_-]*|ISR[A-Za-z0-9/+_-]*)', text)
    return Fingerprint('cisco', os_name, version,
                       model_match.group(1) if model_match else None,
                       'signature', FINGERPRINT_EVIDENCE)


IOSXE = (
    CommandSpec('arp', ('show ip arp',), ('identity',), 'arp', evidence=('SRC-CMD02', 'SRC-C47')),
    CommandSpec('mac', ('show mac-address', 'show mac address-table'), ('identity',), 'mac', evidence=('SRC-CMD07', 'SRC-C12', 'SRC-C47')),
    CommandSpec('lldp', ('show lldp neighbors detail',), ('identity',), 'lldp', evidence=('SRC-CMD10', 'SRC-C47')),
    CommandSpec('interfaces', ('show interfaces',), ('identity',), 'interfaces', evidence=('SRC-IF01', 'SRC-IF03', 'SRC-IF04')),
    CommandSpec('ip_interfaces', ('show ip interface',), ('identity',), 'ip_interfaces',
                evidence=('L3ID110-S01', 'L3ID110-S02', 'L3ID110-S03', 'L3ID110-S04', 'L3ID110-S05')),
    CommandSpec('cdp', ('show cdp neighbors detail',), ('identity',), 'cdp', evidence=('SRC-CDP01', 'SRC-CDP02', 'SRC-CDP03')),
    CommandSpec('inventory', ('show inventory',), ('identity',), 'inventory', evidence=('SRC-INV01', 'SRC-INV02', 'SRC-INV03', 'SRC-INV04')),
    CommandSpec('switchport', ('show interface switchport',), ('identity',), 'switchport', evidence=('SRC-SWP01', 'SRC-SWP02', 'SRC-SWP03', 'SRC-SWP04', 'SRC-SWP05')),
    CommandSpec('vlans', ('show vlan brief', 'show vlan-switch brief'), ('identity',), 'vlans', evidence=('SRC-VLAN01', 'SRC-VLAN02', 'SRC-VLAN03')),
    CommandSpec('vrfs', ('show vrf detail', 'show ip vrf detail'), ('identity',), 'vrfs', evidence=('SRC-VRF01', 'SRC-VRF02', 'SRC-VRF03', 'SRC-VRF04')),
    CommandSpec('routes', ('show ip route',), ('identity',), 'routes', evidence=('SRC-RTE01', 'SRC-RTE02', 'SRC-RTE03')),
)

# Separate dispatch and grammars. The non-admin inventory alternative is a
# deliberate bounded subset of SRC-XRPROF04; it does not assert serial equivalence
# to the recovered administrative command.
IOSXR = (
    CommandSpec('lldp', ('show lldp neighbors detail',), ('identity',), 'xr_lldp',
                evidence=('SRC-XRPROF10', 'SRC-XRN01')),
    CommandSpec('cdp', ('show cdp neighbors detail',), ('identity',), 'xr_cdp',
                evidence=('SRC-XRPROF09', 'SRC-XRN02')),
    CommandSpec('interfaces', ('show interface',), ('identity',), 'xr_interfaces',
                evidence=('SRC-XRIF01', 'SRC-XRIF02', 'SRC-XRIF03', 'SRC-XRIF04')),
    CommandSpec('inventory', ('show inventory all',), ('identity',), 'xr_inventory',
                evidence=('SRC-XRPROF04', 'SRC-XRPROF05', 'SRC-XRPROF06')),
)
XR_PARSER_COMMANDS = {spec.parser: spec.alternatives for spec in IOSXR}


def resolve_plan(identity: Fingerprint) -> tuple[CommandSpec, ...]:
    if identity.vendor != 'cisco' or identity.os not in ('iosxe', 'iosxr') or not identity.version:
        raise CollectionError('platform_not_qualified')
    if identity.os == 'iosxr':
        # Major 7 and this explicit version syntax are Atlas admission policy.
        # They are not a statement that every XR7 model/release is qualified.
        if not re.fullmatch(r'7\.[0-9]+\.[0-9]+(?:[._+-][A-Za-z0-9]+)*', identity.version):
            raise CollectionError('version_not_qualified')
        return IOSXR
    # Intentional conservative implementation boundary, not inferred vendor support.
    major = re.fullmatch(r'(\d+)\.\d+\.\d+(?:[a-z]\d*)?(?:[._+-][A-Za-z0-9]+)*', identity.version)
    if not major or int(major.group(1)) not in (16, 17):
        raise CollectionError('version_not_qualified')
    return IOSXE


def order_plan(specs: tuple[CommandSpec, ...], *, satisfied=('identity',)) -> tuple[CommandSpec, ...]:
    """Stable topological order; fail before issuing any command for invalid DAGs."""
    keys = [s.key for s in specs]
    if len(set(keys)) != len(keys) or set(keys).intersection(satisfied):
        raise CollectionError('duplicate_command_key')
    available, result, remaining = set(satisfied), [], list(specs)
    all_keys = set(keys) | available
    if any(set(s.requires) - all_keys for s in specs):
        raise CollectionError('missing_dependency')
    while remaining:
        ready = [s for s in remaining if set(s.requires) <= available]
        if not ready:
            raise CollectionError('dependency_cycle')
        for spec in ready:
            if not spec.alternatives:
                raise CollectionError('empty_command_alternatives')
            if spec.context is not None:
                if type(spec.context) is not RouteContext:
                    raise CollectionError('invalid_route_context')
                spec.context.__post_init__()
                if (spec.parser != 'routes' or spec.alternatives != (spec.context.command,)
                        or spec.context.routing_table != 'vrf'
                        or type(spec.inventory_source) is not InventorySource
                        or not {'identity', 'vrfs'} <= set(spec.requires)):
                    raise CollectionError('invalid_vrf_route_spec')
                spec.inventory_source.__post_init__()
            elif spec.inventory_source is not None:
                raise CollectionError('invalid_vrf_route_spec')
            elif spec.parser == 'routes' and spec.alternatives != ('show ip route',):
                # A context-free route parser is bound solely to the default
                # literal. A profile cannot label a named response as default.
                raise CollectionError('route_command_context_required')
            if spec.parser in XR_PARSER_COMMANDS and spec.alternatives != XR_PARSER_COMMANDS[spec.parser]:
                raise CollectionError('xr_command_parser_mismatch')
            if spec.parser == 'ip_interfaces' and spec.alternatives != ('show ip interface',):
                raise CollectionError('ip_interfaces_command_parser_mismatch')
            for command in spec.alternatives:
                # Profiles are code-reviewed literals; forbid interactive/control input.
                if not command.startswith('show ') or any(ord(c) < 32 for c in command) or any(c in command for c in ';|&`'):
                    raise CollectionError('unsafe_profile_command')
            result.append(spec)
            available.add(spec.key)
            remaining.remove(spec)
    return tuple(result)


def capabilities() -> dict:
    return {
        'iosxe': {'vendor': 'cisco', 'versions': '16.x and 17.x (conservative policy)',
                  'qualification': 'synthetic replay and local SSH emulator; device lab pending',
                  'session_preparation': ['terminal length 0'],
                  'preparation_policy': 'qualified identity first; exact command allowlist; framed empty body accepts paging setup',
                  'switchport_policy': 'separate observed operational mode and encapsulation; no configured-mode or port-membership inference',
                  'vlan_policy': 'IDs 1..4094; observed name/status only; no VLAN-to-port membership claim',
                  'vrf_policy': 'inventory observations; explicit opt-in may plan bounded validated named IPv4 commands; names never become discovery targets',
                  'route_policy': 'default IPv4 plus explicitly enabled named IPv4 observations; separate immutable contexts and inventory provenance; no forwarding proof',
                  'relationship_policy': 'post-collection exact unique collection-address and observed-port matching; conflicts withheld; reciprocal evidence does not certify physical topology',
                  'local_address_policy': 'dedicated show ip interface observation; numbered IPv4 addresses retain interface, primary/secondary role, prefix and observed or unknown VRF; unnumbered references stay separate; no topology or discovery promotion',
                  'named_vrf_routes': {'enabled_by_default': False, 'default_limit': 16, 'maximum_limit': 64,
                                       'command': 'show ip route vrf <validated observed name>',
                                       'inventory_policy': 'successful fully supported inventory required; duplicate/casefold-colliding names withheld'},
                  'commands': ['show version'] + [c for s in IOSXE for c in s.alternatives]},
        'ios': {'qualification': 'fingerprint only; no collection profile'},
        'iosxr': {'vendor': 'cisco', 'versions': '7.x with documented version syntax (Atlas policy)',
                  'qualification': 'authored replay and local SSH emulator; device lab pending',
                  'session_preparation': ['terminal length 0'],
                  'preparation_policy': 'qualified identity first; single supported timestamp acknowledgement',
                  'commands': ['show version'] + [c for s in IOSXR for c in s.alternatives],
                  'observations': ['lldp', 'cdp', 'interfaces', 'inventory'],
                  'inventory_policy': 'non-admin show inventory all; preserve observed serials without coverage-checker equivalence',
                  'neighbor_policy': 'XR-specific framing; only admitted LLDP management and CDP entry addresses can expand discovery',
                  'relationship_policy': 'post-collection exact unique collection-address and observed-port matching; no cross-platform interface alias guessing or physical-link certification',
                  'named_vrf_routes': {'supported': False, 'enabled_request': 'blocked; device remains partial'},
                  'not_implemented': ['arp', 'mac', 'vlans', 'switchport', 'vrfs', 'routes', 'admin mode']},
        'nxos': {'qualification': 'fingerprint only; no collection profile'},
        'aci': {'qualification': 'not implemented'},
        'ftd': {'qualification': 'not implemented'},
    }
