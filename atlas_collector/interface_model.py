"""Original IOS XE interface projection with explicit dependency outcomes.

The recovered L2 task establishes required interfaces, optional switchport and
an exact normalized-name join. This implementation keeps attributed inputs and
ambiguities visible. It does not adopt successful empty defaults, first-match
deduplication, string coercion or VLAN inference from names. The source contract
is documented by the EXEC-L2-* claims in the v0.8 reconstruction receipt.
"""
from __future__ import annotations

import re

from .contracts import CollectionError, Fingerprint
from .profiles import resolve_plan
from .provenance import ObservationIndex


_MAX_ROWS = 4096
_MAX_DIAGNOSTICS = 100
_MAX_ROW_DIAGNOSTICS = 32
_MAX_CANDIDATE_SOURCES = 16
_MAX_TEXT = 512
_MAX_TOTAL_VLAN_IDS = 1_048_576
_U64 = 2 ** 64 - 1
_NAME = re.compile(r'[A-Za-z][A-Za-z0-9./:_-]*\d[A-Za-z0-9./:_-]*')
_STATES = ('up', 'down', 'unknown')
_BASE_TEXT = ('oper_state_raw', 'protocol_state_raw', 'protocol_reason',
              'description', 'hardware', 'mac', 'media_raw')
_BASE_NUMBERS = ('mtu_bytes', 'bandwidth_kbps', 'delay_usec', 'speed_bps')
_COUNTERS = ('input_packets', 'input_bytes', 'output_packets', 'output_bytes',
             'input_errors', 'input_crc_errors', 'input_frame_errors',
             'input_overruns', 'input_ignored', 'output_errors', 'collisions',
             'interface_resets')
_MODES = ('access', 'trunk', 'down', 'pvlan-host', 'pvlan-host-trunk',
          'pvlan-prom', 'pvlan-prom-trunk', 'tunnel', 'dot1q-tunnel',
          'fabricpath', 'fex-fabric', 'vntag', 'general', 'unknown')


def _uint(value, maximum=_U64):
    return type(value) is int and 0 <= value <= maximum


def _name(value):
    return type(value) is str and len(value) <= 128 and _NAME.fullmatch(value) is not None


def _conflicts(row, key, note):
    values = row.get(key, [])
    if (type(values) is not list or len(values) > 64
            or any(type(v) is not str or not v or len(v) > 64 for v in values)):
        note('invalid_' + key)
        return None
    return set(values)


def _base_fields(row, note):
    conflicts = _conflicts(row, 'conflicting_fields', note)
    counter_conflicts = _conflicts(row, 'conflicting_counters', note)
    if conflicts is None or counter_conflicts is None:
        return None
    result = {}
    for field in ('oper_state', 'protocol_state'):
        if field in conflicts:
            continue
        value = row.get(field)
        if type(value) is str and value in _STATES:
            result[field] = value
            if value == 'unknown':
                note('unknown_' + field)
        else:
            note('invalid_' + field)
    for field in _BASE_TEXT:
        if field not in row or field in conflicts or field.removesuffix('_raw') in conflicts:
            continue
        value = row[field]
        if type(value) is str and len(value) <= _MAX_TEXT:
            result[field] = value
        else:
            note('invalid_' + field)
    for field in _BASE_NUMBERS:
        if field in row and field not in conflicts:
            if _uint(row[field]):
                result[field] = row[field]
            else:
                note('invalid_' + field)
    if 'duplex' in row and 'duplex' not in conflicts:
        if type(row['duplex']) is str and row['duplex'] in ('full', 'half', 'auto'):
            result['duplex'] = row['duplex']
        else:
            note('invalid_duplex')
    if 'admin_state' in row and 'admin_state' not in conflicts:
        if (row['admin_state'] == 'down' and result.get('oper_state') == 'down'
                and result.get('oper_state_raw', '').strip().lower() == 'administratively down'):
            result['admin_state'] = 'down'
        else:
            note('unestablished_admin_state')
    counters = row.get('counters', {})
    result['counters'] = {}
    if type(counters) is not dict:
        note('invalid_counters')
    elif 'counters' not in conflicts:
        for field in _COUNTERS:
            if field in counters and field not in counter_conflicts:
                if _uint(counters[field]):
                    result['counters'][field] = counters[field]
                else:
                    note('invalid_counter_' + field)
    if 'output_drops' in row and 'output_drops' not in conflicts:
        drops = row['output_drops']
        if type(drops) is dict and _uint(drops.get('value')) and drops.get('unit') == 'unknown':
            result['output_drops'] = {'value': drops['value'], 'unit': 'unknown'}
        else:
            note('invalid_output_drops')
    for field in sorted(conflicts):
        note('conflicting_field_' + field)
    for field in sorted(counter_conflicts):
        note('conflicting_counter_' + field)
    return result


def _switchport_fields(row, note, budget):
    conflicts = _conflicts(row, 'conflicting_fields', note)
    if conflicts is None:
        return None
    result = {}
    # Keep raw command text in the capture. This bounded projection contains
    # normalized values and source references, not a second raw text copy.
    for field in ('operational_mode', 'encapsulation', 'encapsulation_source'):
        if field not in row or field in conflicts:
            continue
        value = row[field]
        valid = value is None
        if type(value) is str and len(value) <= _MAX_TEXT:
            valid = ((field == 'operational_mode' and value in _MODES)
                     or (field == 'encapsulation' and re.fullmatch(r'[a-z][a-z0-9_]*', value) is not None)
                     or (field == 'encapsulation_source' and value in ('administrative', 'operational')))
        if valid:
            result[field] = value
            if value == 'unknown':
                note('unknown_' + field)
        else:
            note('invalid_' + field)
    # The parser exposes a chosen encapsulation plus its label. A conflict in
    # that label's original field also invalidates the chosen value.
    if (result.get('encapsulation_source') or '') + '_encapsulation' in conflicts:
        result.pop('encapsulation', None)
    if result.get('encapsulation') is not None and result.get('encapsulation_source') is None:
        result.pop('encapsulation', None)
        note('unattributed_encapsulation')
    for field in ('access_vlan', 'native_vlan', 'voice_vlan'):
        if field in row and field not in conflicts:
            value = row[field]
            if value is None or (_uint(value, 4094) and value > 0):
                result[field] = value
            else:
                note('invalid_' + field)
    if 'trunk_allowed_vlans' in row and 'trunk_allowed_vlans' not in conflicts:
        trunk = row['trunk_allowed_vlans']
        valid = type(trunk) is dict
        if valid:
            state, ids, complete = (trunk.get(key) for key in ('state', 'ids', 'complete'))
            valid = type(state) is str and type(complete) is bool
            if valid and state in ('unobserved', 'unknown'):
                valid = ids is None and not complete
            elif valid and state == 'all':
                valid = ids is None and complete
            elif valid and state == 'none':
                valid = type(ids) is list and len(ids) == 0 and complete
            elif valid and state == 'explicit':
                valid = (type(ids) is list and 1 <= len(ids) <= 4094 and complete
                         and all(_uint(v, 4094) and v > 0 for v in ids)
                         and all(ids[i] < ids[i + 1] for i in range(len(ids) - 1)))
            else:
                valid = False
        if valid and ids is not None and budget[0] + len(ids) > _MAX_TOTAL_VLAN_IDS:
            note('vlan_id_budget_exceeded')
        elif valid:
            result['trunk_allowed_vlans'] = {'state': state, 'ids': list(ids) if ids is not None else None,
                                             'complete': complete}
            budget[0] += len(ids) if ids is not None else 0
            if state == 'unknown':
                note('unknown_trunk_allowed_vlans')
        else:
            note('invalid_trunk_allowed_vlans')
    for field in sorted(conflicts):
        note('conflicting_field_' + field)
    if not result:
        note('no_supported_switchport_fields')
    return result


def derive_interface_model(identity: dict, index: ObservationIndex) -> dict:
    """Project attributed IOS XE observations, without collecting or inferring.

    At most 4096 base and optional records, 100 global diagnostic records, 32
    diagnostic codes per output row, 16 references for ambiguous enrichment,
    512 characters per selected text field, and 1,048,576 copied VLAN IDs are
    admitted. Exceeding a bound never silently produces a complete result.
    Every dictionary/list in the result is newly created, including nested
    counters and VLAN lists. Missing counters remain absent rather than zero.
    """
    result = {'key': 'interface_model', 'model': 'iosxe-interface-model', 'schema_version': 1,
              'status': 'not_applicable', 'reason': 'requires_cisco_iosxe',
              'dependencies': [], 'rows': [], 'diagnostics': [], 'diagnostic_count': 0,
              'provenance': {'method': 'exact-unique-name-join-v1',
                             'source_contract': ['EXEC-L2-DEPS', 'EXEC-L2-JOIN',
                                                 'EXEC-L2-DUPLICATES', 'EXEC-L2-VALIDATION'],
                             'scope': 'declared observed interface and switchport subset'}}
    if type(identity) is not dict or identity.get('vendor') != 'cisco' or identity.get('os') != 'iosxe':
        return result
    version = identity.get('version')
    if (identity.get('confidence') != 'signature' or type(version) is not str
            or not version or len(version) > 128):
        result['reason'] = 'identity_not_qualified'
        return result
    try:
        # Preserve the existing admission boundary; this does not select or
        # execute a new plan and does not alter the supplied identity.
        resolve_plan(Fingerprint(vendor='cisco', os='iosxe', version=version))
    except CollectionError:
        result['reason'] = 'identity_not_qualified'
        return result
    base = index.get('interfaces', commands=('show interfaces',), parser='interfaces', max_rows=_MAX_ROWS)
    optional = index.get('switchport', commands=('show interface switchport',), parser='switchport', max_rows=_MAX_ROWS)
    result['dependencies'] = [base.summary('required'), optional.summary('optional')]

    def note(code, dependency, *, name=None, row_index=None, row_codes=None):
        result['diagnostic_count'] += 1
        if len(result['diagnostics']) < _MAX_DIAGNOSTICS:
            item = {'code': code, 'dependency': dependency}
            if name is not None:
                item['interface'] = name
            if row_index is not None:
                item['row_index'] = row_index
            result['diagnostics'].append(item)
        if row_codes is not None and len(row_codes) < _MAX_ROW_DIAGNOSTICS:
            row_codes.append(code)

    if not base.usable:
        result.update(status='blocked', reason='required_interfaces_' + base.state)
        note(base.reason, 'interfaces')
        return result
    result.update(status='complete', reason='declared_subset_observed')
    for observation in (base, optional):
        if observation.state != 'observed':
            note(observation.reason, observation.key)
    base_names, optional_names = {}, {}
    for observation, groups in ((base, base_names), (optional, optional_names)):
        for ordinal, row in enumerate(observation.rows):
            name = row.get('interface')
            if _name(name):
                groups.setdefault(name, []).append(ordinal)
            else:
                note('invalid_interface_name', observation.key, row_index=ordinal)
    for name, ordinals in optional_names.items():
        if len(ordinals) > 1:
            note('ambiguous_switchport_name', 'switchport', name=name)

    optional_sources = {}
    for name, ordinals in optional_names.items():
        for ordinal in ordinals:
            try:
                optional_sources[ordinal] = optional.source(ordinal)
            except CollectionError as exc:
                note(exc.reason, 'switchport', name=name, row_index=ordinal)
    budget = [0]
    for ordinal, row in enumerate(base.rows):
        name = row.get('interface')
        if not _name(name):
            continue
        codes = []

        def base_note(code):
            note(code, 'interfaces', name=name, row_index=ordinal, row_codes=codes)

        try:
            base_source = base.source(ordinal)
        except CollectionError as exc:
            base_note(exc.reason)
            continue
        projected = _base_fields(row, base_note)
        if projected is None:
            continue
        switchport = {'state': 'unobserved', 'reason': 'no_exact_match', 'observation': None}
        output = {'interface': name, 'status': 'complete', 'interface_observation': projected,
                  'switchport': switchport, 'sources': {'interfaces': base_source, 'switchport': None},
                  'diagnostics': codes}
        ambiguous_base = (len(base_names[name]) != 1 or row.get('duplicate_interface') is True
                          or 'interface' in row.get('conflicting_fields', []))
        if 'duplicate_interface' in row and type(row['duplicate_interface']) is not bool:
            ambiguous_base = True
            base_note('invalid_duplicate_interface_flag')
        if ambiguous_base:
            base_note('ambiguous_interface_name')
            switchport.update(state='ambiguous', reason='ambiguous_base_interface')
        elif not optional.usable:
            switchport.update(state=optional.state, reason=optional.reason)
        elif name in optional_names:
            candidates = optional_names[name]
            if len(candidates) != 1:
                switchport.update(state='ambiguous', reason='ambiguous_switchport_name',
                                  candidate_count=len(candidates), candidate_sources=[])
                for candidate in candidates[:_MAX_CANDIDATE_SOURCES]:
                    if candidate in optional_sources:
                        switchport['candidate_sources'].append(optional.source(candidate))
                switchport['candidate_sources_omitted'] = len(candidates) - len(switchport['candidate_sources'])
                note('ambiguous_switchport_name', 'switchport', name=name, row_codes=codes)
            else:
                candidate = candidates[0]

                def switchport_note(code):
                    note(code, 'switchport', name=name, row_index=candidate, row_codes=codes)

                try:
                    optional_source = optional.source(candidate)
                except CollectionError as exc:
                    switchport.update(state='invalid', reason=exc.reason)
                    switchport_note(exc.reason)
                else:
                    before = result['diagnostic_count']
                    enrichment = _switchport_fields(optional.rows[candidate], switchport_note, budget)
                    output['sources']['switchport'] = optional_source
                    if enrichment is None:
                        switchport.update(state='invalid', reason='invalid_conflict_metadata')
                    elif 'interface' in optional.rows[candidate].get('conflicting_fields', []):
                        switchport.update(state='ambiguous', reason='conflicting_switchport_interface')
                    else:
                        reason = 'partial_fields' if before != result['diagnostic_count'] else optional.reason
                        switchport.update(state='observed', reason=reason, observation=enrichment)
        if codes or base.state != 'observed' or optional.state != 'observed':
            output['status'] = 'partial'
        result['rows'].append(output)
    if result['diagnostic_count']:
        result.update(status='partial', reason='dependency_or_row_incomplete')
    if base.rows and not result['rows']:
        result.update(status='blocked', reason='no_attributed_interface_rows')
    return result
