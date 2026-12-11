"""Pure, original projection of accepted neighbor observations.

This policy matches canonical collection addresses and exact already-parsed port
names. It does not reproduce appliance SQL or guess names, addresses, physical
links, forwarding, interface state or simultaneous observation times. Callers
must supply the accepted report envelope: snapshot.id, and devices whose state
matches their complete/partial outcome, snapshot_id, canonical address and
attempt. Collection status is never changed by this analysis.

ObservationIndex validates capture metadata and recorded row spans; it does not
read raw files or attest their contents. Legacy IOS XE LLDP rows carry only a
command reference and row index because that parser records no row span. This
module performs no file access, network access, command or parser execution.

The endpoint policy withholds every incident pair when any exact endpoint has
more than one observed counterpart, including converging advertisements. This
deliberately conservative rule can withhold legitimate shared-medium evidence.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
import json
import re

from .contracts import CollectionError, Fingerprint
from .profiles import resolve_plan
from .provenance import Observation, ObservationIndex
from .scope import canonical_address

MAX_DEVICES = 512
MAX_ROWS_PER_INPUT = 4096
MAX_NEIGHBOR_ROWS = 8192
MAX_INTERFACE_ROWS = 32768
MAX_ADDRESSES = 32
MAX_TEXT = 512
MAX_DIAGNOSTICS = 100
_ID = re.compile(r'[0-9a-f]{32}')
_CODE = re.compile(r'[a-z][a-z0-9_]{0,127}')
_KEYS = ('interfaces', 'cdp', 'lldp')


def _text(value):
    return (type(value) is str and 0 < len(value) <= MAX_TEXT
            and value == value.strip()
            and all(ord(char) >= 32 and ord(char) != 127 for char in value))


def _address(value):
    if not _text(value):
        return None
    try:
        return canonical_address(value)
    except (CollectionError, ValueError, TypeError):
        return None


def _safe_reason(value):
    return value if type(value) is str and _CODE.fullmatch(value) else 'invalid_observation_metadata'


def _rejected(key, reason):
    return Observation(key, 'invalid', reason, diagnostics=(reason,))


def _omission_reason(device, key):
    """Do not use HTML-budget placeholders as original command bodies."""
    records = device.get('commands')
    if type(records) is not list or len(records) > 128:
        return None  # ObservationIndex reports the malformed command container.
    for record in records:
        if type(record) is not dict or record.get('key') != key:
            continue
        attempts = record.get('attempts')
        if type(attempts) is not list or len(attempts) > 8:
            continue
        for attempt in attempts:
            if type(attempt) is not dict or 'inline_omitted' not in attempt:
                continue
            if type(attempt['inline_omitted']) is not bool:
                return 'invalid_inline_omitted_flag'
            if attempt['inline_omitted']:
                return 'inline_capture_omitted'
    return None


def _observation(index, device, spec, identity_issue):
    if identity_issue:
        return _rejected(spec.key, 'identity_' + identity_issue)
    observation = index.get(spec.key, commands=spec.alternatives, parser=spec.parser,
                            max_rows=MAX_ROWS_PER_INPUT)
    omission = _omission_reason(device, spec.key)
    if omission:
        return _rejected(spec.key, omission)
    # A malformed status must not expand diagnostics with arbitrary input text.
    if (_safe_reason(observation.reason) != observation.reason
            or (observation.command_status is not None
                and (not _text(observation.command_status)
                     or len(observation.command_status) > 64))):
        return _rejected(spec.key, 'invalid_command_status')
    return observation


def _source(observation, ordinal, *, legacy_lldp=False):
    row = observation.rows[ordinal]
    if (legacy_lldp and 'source_span' not in row and 'source_lines' not in row
            and observation.capture is not None):
        return {**observation.capture, 'row_index': ordinal, 'line_basis': 'not_recorded'}
    return observation.source(ordinal)


def _conflicts(row):
    """Return one bounded invalidity reason, never a preferred conflicting value."""
    for key in ('conflicting_fields', 'conflicting_counters'):
        if key not in row:
            continue
        values = row[key]
        if (type(values) is not list or len(values) > 64
                or any(not _text(value) for value in values)):
            return 'invalid_conflict_metadata'
        if values:
            return 'conflicting_fields'
    if 'complete' in row and type(row['complete']) is not bool:
        return 'invalid_complete_flag'
    if row.get('complete') is False:
        return 'incomplete_row'
    return None


def _addresses(row, protocol):
    keys = ('management_addresses',) if protocol == 'lldp' else ('entry_addresses', 'management_addresses')
    values, count = set(), 0
    for key in keys:
        addresses = row.get(key)
        if type(addresses) is not list:
            return [], 'invalid_advertised_addresses'
        count += len(addresses)
        if count > MAX_ADDRESSES:
            return [], 'advertised_address_budget'
        for address in addresses:
            canonical = _address(address)
            if canonical is None:
                return [], 'invalid_advertised_addresses'
            values.add(canonical)
    return sorted(values), None


def _preflight(report):
    if type(report) is not dict or type(report.get('snapshot')) is not dict:
        return None, [], {}, 'invalid_report_container'
    sid = report['snapshot'].get('id')
    if type(sid) is not str or _ID.fullmatch(sid) is None:
        return None, [], {}, 'invalid_snapshot_id'
    devices = report.get('devices')
    if type(devices) is not list:
        return sid, [], {}, 'invalid_devices_container'
    if len(devices) > MAX_DEVICES:
        return sid, [], {}, 'device_budget_exceeded'
    totals = {'input_neighbor_rows': 0, 'input_interface_rows': 0}
    for device in devices:
        if type(device) is not dict:
            return sid, [], totals, 'invalid_device_record'
        facts = device.get('facts')
        if facts is None:
            continue  # Failed queue tasks have no accepted facts container.
        if type(facts) is not dict:
            return sid, [], totals, 'invalid_facts_container'
        for key in _KEYS:
            if key not in facts:
                continue
            fact = facts[key]
            if type(fact) is not dict or type(fact.get('rows')) is not list:
                return sid, [], totals, 'invalid_observation_container'
            size = len(fact['rows'])
            if size > MAX_ROWS_PER_INPUT:
                return sid, [], totals, 'observation_row_budget_exceeded'
            total = 'input_interface_rows' if key == 'interfaces' else 'input_neighbor_rows'
            totals[total] += size
            limit = MAX_INTERFACE_ROWS if key == 'interfaces' else MAX_NEIGHBOR_ROWS
            if totals[total] > limit:
                return sid, [], totals, total + '_budget_exceeded'
    return sid, devices, totals, None


def derive_topology(report: dict) -> dict:
    """Return a deterministic bounded neighbor projection without modifying input.

A resolved row is an attributed candidate, not a physical-link assertion.
Missing/partial dependencies never authorize a match. All collection-address
records participate in ambiguity checks, including unsupported and failed ones.
A global budget failure returns no accepted prefix. Diagnostics are sampled to
100 entries while diagnostic_count and reason_counts retain their totals.
"""
    result = {
        'schema': 'atlas-neighbor-projection-v1',
        'policy': 'atlas_exact_collection_address_and_port_v1',
        'execution': 'post_collection', 'network_commands_added': 0,
        'evidence_basis': 'accepted_report_observations',
        'physical_link_certified': False,
        'coverage': 'Selected observations only; no network completeness, live-state or simultaneity claim.',
        'status': 'blocked', 'reason': 'invalid_report_container', 'snapshot_id': None,
        'rows': [], 'links': [], 'devices': [], 'diagnostics': [], 'reason_counts': {},
        'counts': {'devices': 0, 'eligible_devices': 0, 'neighbor_rows': 0,
                   'resolved_rows': 0, 'unresolved_rows': 0, 'conflicting_rows': 0,
                   'links': 0, 'reciprocal_links': 0, 'one_sided_links': 0,
                   'diagnostic_count': 0, 'input_neighbor_rows': 0, 'input_interface_rows': 0},
        'limits': {'devices': MAX_DEVICES, 'rows_per_input': MAX_ROWS_PER_INPUT,
                   'neighbor_rows': MAX_NEIGHBOR_ROWS, 'interface_rows': MAX_INTERFACE_ROWS,
                   'addresses_per_row': MAX_ADDRESSES, 'text_characters': MAX_TEXT,
                   'diagnostics': MAX_DIAGNOSTICS},
    }
    reasons = Counter()

    def note(code, *, address=None, dependency=None, row_index=None, detail=None):
        reasons[code] += 1
        result['counts']['diagnostic_count'] += 1
        if len(result['diagnostics']) < MAX_DIAGNOSTICS:
            diagnostic = {'code': code}
            for key, value in (('address', address), ('dependency', dependency),
                               ('row_index', row_index), ('detail', detail)):
                if value is not None:
                    diagnostic[key] = value
            result['diagnostics'].append(diagnostic)

    sid, records, totals, failure = _preflight(report)
    result['snapshot_id'] = sid
    result['counts'].update(totals)
    if failure:
        result['reason'] = failure
        note(failure)
        result['reason_counts'] = dict(sorted(reasons.items()))
        return result
    result['counts']['devices'] = len(records)

    # Index address literals before eligibility. Noncanonical spellings remain
    # in this ambiguity index, but cannot themselves authorize an endpoint.
    groups, contexts = {}, []
    for ordinal, device in enumerate(records):
        address = _address(device.get('address'))
        if address is not None:
            groups.setdefault(address, []).append(ordinal)
        summary = {'record_index': ordinal, 'address': address, 'platform': None,
                   'state': 'invalid', 'reason': 'invalid_collection_address', 'dependencies': []}
        result['devices'].append(summary)
        contexts.append({'device': device, 'summary': summary, 'observations': {},
                         'interfaces': {}, 'eligible': False})

    for ordinal, context in enumerate(contexts):
        device, summary = context['device'], context['summary']
        address = summary['address']
        reason = None
        if address is None:
            reason = 'invalid_collection_address'
        elif len(groups[address]) != 1:
            summary['state'] = 'ambiguous'
            reason = 'duplicate_collection_address'
        elif address != device['address']:
            reason = 'noncanonical_collection_address'
        elif device.get('snapshot_id') != sid:
            reason = 'device_snapshot_mismatch'
        elif type(device.get('attempt')) is not int or not 1 <= device['attempt'] <= 5:
            reason = 'invalid_device_attempt'
        elif (device.get('outcome') not in ('complete', 'partial')
              or device.get('state') != device.get('outcome')):
            summary['state'] = 'unavailable'
            reason = 'collection_not_accepted'
        identity = device.get('fingerprint')
        if reason is None:
            if (type(identity) is not dict or identity.get('confidence') != 'signature'
                    or any(not _text(identity.get(key)) for key in ('vendor', 'os', 'version'))):
                reason = 'invalid_collection_identity'
            else:
                summary['platform'] = identity['os']
                try:
                    plan = resolve_plan(Fingerprint(vendor=identity['vendor'], os=identity['os'],
                                                    version=identity['version']))
                except CollectionError:
                    summary['state'] = 'unsupported'
                    reason = 'profile_not_qualified'
        if reason is not None:
            summary['reason'] = reason
            note(reason, address=address)
            continue
        index = ObservationIndex(device, snapshot_id=sid, address=address,
                                 device_attempt=device['attempt'])
        identity_issue = _omission_reason(device, 'identity')
        for spec in plan:
            if spec.key in _KEYS:
                observation = _observation(index, device, spec, identity_issue)
                context['observations'][spec.key] = observation
                summary['dependencies'].append(observation.summary('required'))
                if observation.state != 'observed':
                    note('dependency_' + observation.state, address=address,
                         dependency=spec.key, detail=observation.reason)
        observations = context['observations']
        # These reasons concern the entire index, including its identity gate.
        identity_failures = {'identity_not_attributed', 'invalid_or_excessive_command_records',
                             'invalid_command_record', 'invalid_command_key'}
        bad_index = next((value.reason for value in observations.values()
                          if value.reason in identity_failures
                          or value.reason.startswith('identity_')), None)
        if bad_index:
            summary.update(state='invalid', reason=bad_index)
            note('identity_not_attributed', address=address, detail=bad_index)
            continue
        summary.update(state='eligible', reason='accepted_collection_identity')
        context['eligible'] = True
        result['counts']['eligible_devices'] += 1
        interfaces = observations['interfaces']
        if interfaces.state != 'observed':
            continue
        names = {}
        for row_index, row in enumerate(interfaces.rows):
            name = row.get('interface')
            if not _text(name):
                note('invalid_interface_name', address=address, dependency='interfaces', row_index=row_index)
                continue
            names.setdefault(name, []).append(row_index)
        for name, ordinals in names.items():
            source, invalidity = None, None
            if len(ordinals) != 1:
                invalidity = 'ambiguous_interface_name'
            else:
                row_index = ordinals[0]
                row = interfaces.rows[row_index]
                if 'duplicate_interface' in row and type(row['duplicate_interface']) is not bool:
                    invalidity = 'invalid_duplicate_interface_flag'
                elif row.get('duplicate_interface') is True:
                    invalidity = 'ambiguous_interface_name'
                else:
                    invalidity = _conflicts(row)
                if invalidity is None:
                    try:
                        source = interfaces.source(row_index)
                    except CollectionError as exc:
                        invalidity = _safe_reason(exc.reason)
            context['interfaces'][name] = {'source': source, 'reason': invalidity}
            if invalidity:
                note('invalid_interface_endpoint', address=address, dependency='interfaces', detail=invalidity)

    def endpoint(context, name, side):
        observation = context['observations']['interfaces']
        if observation.state != 'observed':
            return None, side + '_interfaces_' + observation.state
        item = context['interfaces'].get(name)
        if item is None:
            return None, side + '_interface_not_observed'
        if item['reason']:
            code = ('ambiguous_' + side + '_interface' if item['reason'] == 'ambiguous_interface_name'
                    else 'invalid_' + side + '_interface')
            return None, code
        return deepcopy(item['source']), None

    for context in contexts:
        if not context['eligible']:
            continue
        address, platform = context['summary']['address'], context['summary']['platform']
        for protocol in ('cdp', 'lldp'):
            observation = context['observations'][protocol]
            for ordinal, neighbor in enumerate(observation.rows):
                local, remote = neighbor.get('local_port'), neighbor.get('remote_port')
                addresses, address_problem = _addresses(neighbor, protocol)
                row = {
                    'id': f'neighbor:{address}:{protocol}:{ordinal}', 'protocol': protocol,
                    'row_index': ordinal,
                    'local': {'address': address, 'interface': local if _text(local) else None},
                    'remote': {'address': None, 'interface': remote if _text(remote) else None},
                    'advertised_addresses': addresses,
                    'unmatched_addresses': [value for value in addresses if value not in groups],
                    'state': 'unresolved', 'reason': 'neighbor_source_unavailable',
                    'sources': {'neighbor': None, 'local_interface': None, 'remote_interface': None},
                }
                problem = None
                try:
                    row['sources']['neighbor'] = _source(observation, ordinal,
                        legacy_lldp=platform == 'iosxe' and protocol == 'lldp')
                except CollectionError as exc:
                    problem = _safe_reason(exc.reason)
                if problem is None and observation.state != 'observed':
                    problem = 'neighbor_input_' + observation.state
                if problem is None:
                    problem = _conflicts(neighbor)
                if problem is None and 'addresses_withheld' in neighbor:
                    if type(neighbor['addresses_withheld']) is not bool:
                        problem = 'invalid_addresses_withheld_flag'
                    elif neighbor['addresses_withheld']:
                        problem = 'advertised_addresses_withheld'
                if problem is None:
                    problem = address_problem
                if problem is None and not _text(local):
                    problem = 'invalid_local_port'
                if problem is None and not _text(remote):
                    problem = 'invalid_remote_port'
                if problem is None:
                    row['sources']['local_interface'], problem = endpoint(context, local, 'local')
                matched = [value for value in addresses if value in groups]
                if len(matched) == 1:
                    row['remote']['address'] = matched[0]
                if problem is None:
                    if not addresses:
                        problem = 'no_advertised_addresses'
                    elif any(len(groups[value]) != 1 for value in matched):
                        problem = 'ambiguous_collection_address'
                    elif len(matched) > 1:
                        problem = 'ambiguous_remote_device'
                    elif not matched:
                        problem = 'remote_not_collected'
                    elif matched[0] == address:
                        problem = 'self_neighbor'
                    else:
                        peer = contexts[groups[matched[0]][0]]
                        if not peer['eligible']:
                            problem = 'remote_collection_not_eligible'
                        else:
                            row['sources']['remote_interface'], problem = endpoint(peer, remote, 'remote')
                if problem is None:
                    row.update(state='resolved', reason='exact_collection_address_and_interfaces')
                else:
                    row['reason'] = problem
                    note(problem, address=address, dependency=protocol, row_index=ordinal)
                result['rows'].append(row)

    def point(value):
        return value['address'], value['interface']

    # Distinct protocols and repeated rows do not create another direction.
    # Count counterparts at both endpoints. Converging one-sided claims are
    # conflicting too; an absent reverse advertisement cannot select a winner.
    peers = {}
    for row in result['rows']:
        if row['state'] == 'resolved':
            local, remote = point(row['local']), point(row['remote'])
            peers.setdefault(local, set()).add(remote)
            peers.setdefault(remote, set()).add(local)
    conflicting = {local for local, remotes in peers.items() if len(remotes) > 1}
    pairs = {}
    for row in result['rows']:
        if row['state'] != 'resolved':
            continue
        local, remote = point(row['local']), point(row['remote'])
        if local in conflicting or remote in conflicting:
            row.update(state='conflicting', reason='endpoint_conflict')
            note('endpoint_conflict', address=row['local']['address'],
                 dependency=row['protocol'], row_index=row['row_index'])
            continue
        key = tuple(sorted((local, remote)))
        pairs.setdefault(key, []).append(row)
    result['rows'].sort(key=lambda row: (row['local']['address'], row['protocol'], row['row_index']))
    for key, rows in sorted(pairs.items()):
        endpoints = [{'address': address, 'interface': interface} for address, interface in key]
        identity = hashlib.sha256(json.dumps(endpoints, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        directions = len({point(row['local']) for row in rows})
        result['links'].append({'id': 'link:' + identity, 'endpoints': endpoints,
                                'direction_count': directions,
                                'evidence': 'reciprocal' if directions == 2 else 'one_sided',
                                'observation_ids': sorted(row['id'] for row in rows)})
    counts = result['counts']
    counts['neighbor_rows'] = len(result['rows'])
    for state in ('resolved', 'unresolved', 'conflicting'):
        counts[state + '_rows'] = sum(row['state'] == state for row in result['rows'])
    counts['links'] = len(result['links'])
    for evidence in ('reciprocal', 'one_sided'):
        counts[evidence + '_links'] = sum(link['evidence'] == evidence for link in result['links'])
    if not counts['eligible_devices']:
        result.update(status='blocked', reason='no_eligible_devices')
    elif counts['diagnostic_count']:
        result.update(status='partial', reason='dependencies_or_observations_unresolved')
    else:
        result.update(status='complete', reason='selected_observations_resolved')
    result['reason_counts'] = dict(sorted(reasons.items()))
    return result
