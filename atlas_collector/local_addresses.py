"""Pure, attributed IOS XE local IPv4 observations.

This original model retains candidates within their observed interface and
routing context. It never feeds topology or establishes unique device identity.
The L3ID110 source study grounds the command/field families; Atlas deliberately
keeps missing VRF unknown and borrowed unnumbered references separate.
"""
from __future__ import annotations

from collections import Counter
import ipaddress
import re
import unicodedata

from .contracts import CollectionError, Fingerprint
from .profiles import resolve_plan
from .provenance import ObservationIndex


MAX_ROWS = 4096
MAX_ADDRESSES_PER_ROW = 128
MAX_TOTAL_ADDRESSES = 16384
MAX_DIAGNOSTICS = 100
MAX_ROW_DIAGNOSTICS = 32
MAX_TEXT = 128
_NAME = re.compile(r'[A-Za-z][A-Za-z0-9./:_-]{0,127}')
_CODE = re.compile(r'[a-z][a-z0-9_]{0,127}')
_CONFLICT_FIELDS = {'addresses', 'routing_context', 'tunnel_context', 'unnumbered', 'interface'}


def _text(value, *, name=False):
    return (type(value) is str and 0 < len(value) <= MAX_TEXT
            and value == value.strip()
            and not any(c.isspace() or unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') for c in value)
            and (not name or _NAME.fullmatch(value) is not None and any('0' <= c <= '9' for c in value)))


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _ip(value):
    if not _text(value):
        return None
    try:
        parsed = ipaddress.IPv4Address(value)
    except ValueError:
        return None
    return value if str(parsed) == value else None


def _point(source, line):
    span = source['source_span']
    if not _integer(line, span['start_line'], span['end_line']):
        raise CollectionError('invalid_address_field_source_line')
    return {**source, 'source_span': {'start_line': line, 'end_line': line}}


def derive_local_addresses(identity: dict, index: ObservationIndex) -> dict:
    """Return original local-address candidates with bounded attribution.

    A partial command can contribute explicitly partial observed fields. A
    global budget, type or attribution failure contributes no accepted prefix.
    Repeated IPs in distinct named VRFs stay distinct. Equal observed contexts
    are ambiguous; overlap involving unknown context remains unknown scope.
    """
    result = {'key': 'local_addresses', 'model': 'iosxe-local-ipv4-observations', 'schema_version': 1,
              'status': 'not_applicable', 'reason': 'requires_cisco_iosxe',
              'dependencies': [], 'rows': [], 'diagnostics': [], 'diagnostic_count': 0,
              'counts': {'interfaces': 0, 'addresses': 0, 'primary': 0, 'secondary': 0,
                         'unnumbered': 0, 'unknown_context': 0, 'ambiguous_candidates': 0},
              'candidate_only': True, 'eligible_for_correlation': False, 'network_commands_added': 0,
              'limits': {'rows': MAX_ROWS, 'addresses_per_row': MAX_ADDRESSES_PER_ROW,
                         'total_addresses': MAX_TOTAL_ADDRESSES, 'diagnostics': MAX_DIAGNOSTICS},
              'provenance': {'method': 'attributed-local-ipv4-observations-v1',
                             'source_contract': ['L3ID110-S01', 'L3ID110-S02', 'L3ID110-S03'],
                             'scope': ('Observed local IPv4 fields only; no default VRF, complete '
                                       'address inventory, unique device identity or topology enrichment')}}
    if type(identity) is not dict or identity.get('vendor') != 'cisco' or identity.get('os') != 'iosxe':
        return result
    version = identity.get('version')
    if (identity.get('confidence') != 'signature' or type(version) is not str
            or not 0 < len(version) <= 128):
        result['reason'] = 'identity_not_qualified'
        return result
    try:
        resolve_plan(Fingerprint(vendor='cisco', os='iosxe', version=version))
    except CollectionError:
        result['reason'] = 'identity_not_qualified'
        return result
    base = index.get('ip_interfaces', commands=('show ip interface',), parser='ip_interfaces', max_rows=MAX_ROWS)
    result['dependencies'] = [base.summary('required')]
    reason_counts = Counter()

    def note(code, *, ordinal=None, name=None, codes=None):
        reason_counts[code] += 1
        result['diagnostic_count'] += 1
        if len(result['diagnostics']) < MAX_DIAGNOSTICS:
            item = {'code': code, 'dependency': 'ip_interfaces'}
            if ordinal is not None:
                item['row_index'] = ordinal
            if name is not None:
                item['interface'] = name
            result['diagnostics'].append(item)
        if codes is not None and code not in codes and len(codes) < MAX_ROW_DIAGNOSTICS:
            codes.append(code)

    def blocked(reason):
        note(reason)
        result.update(status='blocked', reason=reason, rows=[])
        result['reason_counts'] = dict(sorted(reason_counts.items()))
        return result

    if not base.usable:
        return blocked('required_ip_interfaces_' + (base.state if base.state in ('invalid', 'unavailable') else 'invalid'))
    if not base.rows:
        return blocked('no_local_interface_observations')
    # Whole-input admission is deliberate: a malformed later record must not
    # disappear from the collision denominator while an earlier row survives.
    total = 0
    sources = []
    groups = Counter()
    collision_entries = []
    for ordinal, row in enumerate(base.rows):
        name, addresses = row.get('interface'), row.get('addresses')
        if not _text(name, name=True) or type(addresses) is not list:
            return blocked('invalid_local_address_container')
        if len(addresses) > MAX_ADDRESSES_PER_ROW:
            return blocked('row_address_budget_exceeded')
        if any(type(address) is not dict for address in addresses):
            return blocked('invalid_address_record')
        total += len(addresses)
        if total > MAX_TOTAL_ADDRESSES:
            return blocked('total_address_budget_exceeded')
        try:
            sources.append(base.source(ordinal))
        except CollectionError:
            return blocked('invalid_interface_source_attribution')
        groups[name] += 1
    result.update(status='complete', reason='declared_subset_observed')
    if base.state != 'observed':
        note('partial_ip_interface_parse')

    for ordinal, row in enumerate(base.rows):
        name, source = row['interface'], sources[ordinal]
        codes = []

        def row_note(code):
            note(code, ordinal=ordinal, name=name, codes=codes)

        conflicts = row.get('conflicting_fields', [])
        if (type(conflicts) is not list or len(conflicts) > len(_CONFLICT_FIELDS)
                or any(type(value) is not str or value not in _CONFLICT_FIELDS for value in conflicts)):
            return blocked('invalid_conflict_metadata')
        conflicts = set(conflicts)
        if type(row.get('complete')) is not bool:
            return blocked('invalid_record_completeness')
        diagnostics = row.get('diagnostics', [])
        if (type(diagnostics) is not list or len(diagnostics) > MAX_ROW_DIAGNOSTICS
                or any(type(code) is not str or _CODE.fullmatch(code) is None for code in diagnostics)):
            return blocked('invalid_row_diagnostics')
        if 'duplicate_interface' in row and type(row['duplicate_interface']) is not bool:
            return blocked('invalid_duplicate_interface_flag')
        output = {'interface': name, 'status': 'complete', 'addresses': [],
                  'routing_context': {'state': 'unknown', 'name': None},
                  'tunnel_context': {'state': 'unknown', 'name': None},
                  'unnumbered': {'state': 'unobserved', 'borrowed_address': None},
                  'ip_processing': 'unobserved', 'sources': {'ip_interfaces': source},
                  'candidate_only': True, 'eligible_for_correlation': False, 'diagnostics': codes}
        for code in diagnostics:
            row_note(code)
        for field in sorted(conflicts):
            row_note('conflicting_' + field)
        for key in ('routing_context', 'tunnel_context'):
            context = row.get(key)
            if type(context) is not dict or context.get('state') not in ('observed', 'unknown', 'conflicting'):
                return blocked('invalid_routing_context')
            if key in conflicts or context['state'] == 'conflicting':
                output[key] = {'state': 'conflicting', 'name': None}
                row_note('conflicting_' + key)
            elif context['state'] == 'unknown':
                if context.get('name') is not None or 'source_line' in context:
                    return blocked('invalid_unknown_context')
            elif not _text(context.get('name')):
                return blocked('invalid_context_name')
            else:
                try:
                    context_source = _point(source, context.get('source_line'))
                except CollectionError:
                    return blocked('invalid_context_source_attribution')
                output[key] = {'state': 'observed', 'name': context['name'], 'source': context_source}

        borrowed = row.get('unnumbered')
        if type(borrowed) is not dict or borrowed.get('state') not in ('observed', 'unobserved', 'conflicting'):
            return blocked('invalid_unnumbered_container')
        if 'unnumbered' in conflicts or borrowed['state'] == 'conflicting':
            output['unnumbered'] = {'state': 'conflicting', 'borrowed_address': None}
            row_note('conflicting_unnumbered_reference')
        elif borrowed['state'] == 'unobserved':
            if borrowed.get('borrowed_address') is not None or 'source_line' in borrowed:
                return blocked('invalid_unobserved_unnumbered')
        else:
            address = _ip(borrowed.get('borrowed_address'))
            if address is None:
                return blocked('invalid_unnumbered_address')
            try:
                borrowed_source = _point(source, borrowed.get('source_line'))
            except CollectionError:
                return blocked('invalid_unnumbered_source_attribution')
            output['unnumbered'] = {'state': 'observed', 'borrowed_address': address,
                                     'source': borrowed_source, 'ownership': False}
        processing = row.get('ip_processing')
        if processing not in ('disabled', 'unobserved'):
            return blocked('invalid_ip_processing')
        if processing == 'disabled':
            try:
                output['sources']['ip_processing'] = _point(source, row.get('ip_processing_source_line'))
            except CollectionError:
                return blocked('invalid_disabled_source_attribution')
            output['ip_processing'] = 'disabled'
        elif 'ip_processing_source_line' in row:
            return blocked('invalid_unobserved_disabled_source')
        duplicate = (groups[name] > 1 or row.get('duplicate_interface') is True or 'interface' in conflicts)
        if duplicate:
            row_note('ambiguous_interface_record')
        withheld = (duplicate or 'addresses' in conflicts or processing == 'disabled'
                    or borrowed['state'] != 'unobserved')
        candidates, keys = [], set()
        primary_count = 0
        for candidate in row['addresses']:
            address = _ip(candidate.get('address'))
            prefix, role = candidate.get('prefix_length'), candidate.get('role')
            if (type(candidate.get('family')) is not int or candidate['family'] != 4 or address is None
                    or not _integer(prefix, 0, 32) or role not in ('primary', 'secondary')):
                return blocked('invalid_ipv4_candidate')
            network = str(ipaddress.IPv4Network((address, prefix), strict=False))
            if candidate.get('network') != network:
                return blocked('invalid_ipv4_network')
            try:
                candidate_source = _point(source, candidate.get('source_line'))
            except CollectionError:
                return blocked('invalid_address_source_attribution')
            primary_count += role == 'primary'
            if address in keys or primary_count > 1:
                withheld = True
                row_note('duplicate_or_conflicting_numbered_address')
            keys.add(address)
            candidates.append({'family': 4, 'address': address, 'prefix_length': prefix, 'role': role,
                               'network': network, 'state': 'observed', 'source': candidate_source,
                               'candidate_only': True, 'eligible_for_correlation': False})
        if withheld and candidates:
            row_note('numbered_addresses_withheld')
        elif not withheld:
            output['addresses'] = candidates
        # Withholding an ambiguous interface must not erase a competing
        # observation from another interface's collision denominator. These
        # validated candidates stay private when their own row is withheld.
        collision_entries.extend((output, candidate) for candidate in candidates)
        if base.state != 'observed' or not row['complete'] or codes:
            output['status'] = 'partial'
        result['rows'].append(output)

    occurrences = {}
    for row, address in collision_entries:
        occurrences.setdefault(address['address'], []).append((row, address))
    for entries in occurrences.values():
        if len(entries) < 2:
            continue
        contexts = Counter((row['routing_context']['state'], row['routing_context'].get('name'))
                           for row, _ in entries)
        unknown_count = sum(count for (state, _), count in contexts.items() if state != 'observed')
        for row, address in entries:
            context = row['routing_context']
            known = context['state'] == 'observed'
            same = known and contexts[('observed', context['name'])] > 1
            unknown = not known or unknown_count > 0
            if same or unknown:
                code = 'ambiguous_address_in_context' if same else 'address_scope_overlap_unknown'
                address['state'] = 'ambiguous'
                address['reason'] = code
                row['status'] = 'partial'
                note(code, name=row['interface'], codes=row['diagnostics'])
    for row in result['rows']:
        result['counts']['interfaces'] += 1
        result['counts']['unnumbered'] += row['unnumbered']['state'] == 'observed'
        result['counts']['unknown_context'] += row['routing_context']['state'] != 'observed'
        for address in row['addresses']:
            result['counts']['addresses'] += 1
            result['counts'][address['role']] += 1
            result['counts']['ambiguous_candidates'] += address['state'] == 'ambiguous'
    if result['diagnostic_count'] or any(row['status'] != 'complete' for row in result['rows']):
        result.update(status='partial', reason='partial_or_ambiguous_observations')
    result['reason_counts'] = dict(sorted(reason_counts.items()))
    return result
