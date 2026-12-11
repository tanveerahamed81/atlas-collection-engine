"""Independent outcomes for Atlas's original neighbor projection policy.

Fixtures are authored parser transcripts and synthetic accepted-report envelopes.
They do not execute vendor sources, query devices or reuse production captures.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import unittest
from unittest.mock import patch

from atlas_collector.parsers import parse
from atlas_collector.profiles import fingerprint
from atlas_collector.topology import derive_topology

SID = '1' * 32
A, B, C = '192.0.2.1', '192.0.2.2', '192.0.2.3'
XE_PORT = 'GigabitEthernet1/0/1'
XR_PORT = 'TenGigE0/0/0/1'


def capture(device, key, command, body):
    raw = body.encode()
    sha = hashlib.sha256(raw).hexdigest()
    address, attempt = device['address'], device['attempt']
    token = hashlib.sha256(('authored:' + address).encode()).hexdigest()[:32]
    prefix = f'artifacts/{SID}/{hashlib.sha256(address.encode()).hexdigest()[:24]}/{attempt}-{token}'
    return {'key': key, 'ordinal': 0, 'command': command, 'status': 'success',
            'snapshot_id': SID, 'address': address, 'attempt': attempt,
            'text': body, 'sha256': sha, 'bytes': len(raw),
            'raw_path': f'{prefix}/{key}-0-{sha}.bin'}


def add_parsed(device, key, body):
    xr = device['fingerprint']['os'] == 'iosxr'
    parser = ('xr_' if xr else '') + key
    command = ('show interface' if xr else 'show interfaces') if key == 'interfaces' else f'show {key} neighbors detail'
    value = parse(parser, body)
    status = ('parse_unknown' if not value['recognized'] else
              'partial_parse' if value['unparsed_count'] else 'success')
    device['facts'][key] = value
    record = {'key': key, 'status': status, 'attempts': [capture(device, key, command, body)],
              'parse_diagnostics': {'parser': parser, 'attempt_index': 0,
                                    'recognized': value['recognized'],
                                    'unparsed_count': value['unparsed_count']}}
    device['commands'].append(record)
    return record


def accepted(address, *, xr=False, ports=None, cdp=None, lldp=None):
    identity = f'Cisco IOS {"XR" if xr else "XE"} Software, Version {"7.8.2" if xr else "17.9.4a"}\n'
    device = {'snapshot_id': SID, 'address': address, 'attempt': 1,
              'state': 'complete', 'outcome': 'complete',
              'fingerprint': asdict(fingerprint(identity)), 'commands': [], 'facts': {}}
    device['commands'].append({'key': 'identity', 'status': 'success',
                               'attempts': [capture(device, 'identity', 'show version', identity)]})
    add_parsed(device, 'interfaces', ''.join(
        f'{port} is up, line protocol is up\n' for port in (ports or [XR_PORT if xr else XE_PORT])))
    add_parsed(device, 'cdp', cdp if cdp is not None else 'Total cdp entries displayed : 0\n')
    add_parsed(device, 'lldp', lldp if lldp is not None else 'Total entries displayed: 0\n')
    return device


def advertisement(address, *, protocol='cdp', local='Gi1/0/1', remote='Gi1/0/1', xr=False):
    if protocol == 'lldp':
        return (f'Local {"Interface" if xr else "Intf"}: {local}\n'
                'Chassis id: 0200.0000.0002\n'
                f'Port id: {remote}\nSystem Name: authored-peer.invalid\n'
                f'Management Addresses:\n  {"IPv4 address" if xr else "IP"}: {address}\n')
    port_line = (f'Interface: {local}\nPort ID (outgoing port): {remote}\n' if xr else
                 f'Interface: {local}, Port ID (outgoing port): {remote}\n')
    return ('Device ID: authored-peer.invalid\n' + port_line +
            f'Entry address(es):\n  {"IPv4 address" if xr else "IP address"}: {address}\n')


def report(*devices):
    return {'snapshot': {'id': SID, 'status': 'complete'}, 'devices': list(devices)}


def reciprocal():
    return report(accepted(A, cdp=advertisement(B)), accepted(B, cdp=advertisement(A)))


def one_sided():
    return report(accepted(A, cdp=advertisement(B)), accepted(B))


def command(device, key):
    return next(record for record in device['commands'] if record['key'] == key)


class TopologyExpectedOutcomeTests(unittest.TestCase):
    def test_opposing_actual_xe_cdp_rows_form_one_reciprocal_pair(self):
        source = reciprocal()
        result = derive_topology(source)
        self.assertEqual((result['status'], len(result['links'])), ('complete', 1))
        link = result['links'][0]
        self.assertEqual(link['endpoints'], [{'address': A, 'interface': XE_PORT},
                                             {'address': B, 'interface': XE_PORT}])
        self.assertEqual((link['direction_count'], link['evidence']), (2, 'reciprocal'))
        self.assertEqual(len(link['observation_ids']), 2)
        references = [ref for row in result['rows'] for ref in row['sources'].values()]
        self.assertEqual(len({ref['raw_path'] for ref in references}), 4)
        for row in result['rows']:
            self.assertEqual(row['state'], 'resolved')
            for source_ref in row['sources'].values():
                self.assertEqual(source_ref['snapshot_id'], SID)
                self.assertEqual(source_ref['device_attempt'], 1)
                self.assertEqual(source_ref['attempt_index'], 0)
                self.assertEqual(source_ref['row_index'], 0)
                self.assertEqual(source_ref['line_basis'], 'decoded_command_body')
        self.assertFalse(result['physical_link_certified'])
        self.assertEqual(result['network_commands_added'], 0)

    def test_two_protocols_in_one_direction_do_not_create_reciprocity(self):
        source = report(accepted(A, cdp=advertisement(B),
                                lldp=advertisement(B, protocol='lldp')), accepted(B))
        result = derive_topology(source)
        link, = result['links']
        self.assertEqual((link['direction_count'], link['evidence']), (1, 'one_sided'))
        self.assertEqual(len(link['observation_ids']), 2)
        self.assertEqual({row['protocol'] for row in result['rows']}, {'cdp', 'lldp'})

    def test_repeated_rows_remain_separate_without_extra_directions(self):
        source = report(accepted(A, cdp=advertisement(B) + advertisement(B)), accepted(B))
        result = derive_topology(source)
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(len({row['id'] for row in result['rows']}), 2)
        self.assertEqual(result['links'][0]['direction_count'], 1)
        self.assertEqual(len(result['links'][0]['observation_ids']), 2)

    def test_two_collected_address_candidates_are_ambiguous(self):
        source = one_sided()
        source['devices'].append(accepted(C))
        row = source['devices'][0]['facts']['cdp']['rows'][0]
        row['management_addresses'] = [C]
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'ambiguous_remote_device')
        self.assertEqual(result['rows'][0]['advertised_addresses'], [B, C])

    def test_duplicate_collection_record_cannot_be_filtered_to_one_winner(self):
        for duplicate in (accepted(B), {'address': B, 'state': 'failed', 'outcome': 'failed'},
                          {'address': B, 'state': 'unsupported', 'outcome': 'unsupported'}):
            with self.subTest(outcome=duplicate['outcome']):
                source = one_sided()
                source['devices'].append(duplicate)
                result = derive_topology(source)
                self.assertEqual(result['links'], [])
                self.assertEqual(result['rows'][0]['reason'], 'ambiguous_collection_address')
                self.assertEqual(sum(device['reason'] == 'duplicate_collection_address'
                                     for device in result['devices']), 2)

    def test_noncanonical_literal_shadow_is_not_ignored(self):
        source = one_sided()
        source['devices'].append({'address': '::ffff:192.0.2.2', 'state': 'failed', 'outcome': 'failed'})
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'ambiguous_collection_address')

    def test_two_remote_interface_records_are_ambiguous_even_when_equal(self):
        source = one_sided()
        rows = source['devices'][1]['facts']['interfaces']['rows']
        rows.append(deepcopy(rows[0]))
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'ambiguous_remote_interface')

    def test_two_local_interface_records_are_also_ambiguous(self):
        source = one_sided()
        rows = source['devices'][0]['facts']['interfaces']['rows']
        rows.append(deepcopy(rows[0]))
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'ambiguous_local_interface')

    def test_conflicting_endpoint_excludes_both_pairs_and_reciprocal_row(self):
        source = report(accepted(A, cdp=advertisement(B) + advertisement(C)),
                        accepted(B, cdp=advertisement(A)), accepted(C))
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['counts']['conflicting_rows'], 3)
        self.assertTrue(all(row['state'] == 'conflicting' for row in result['rows']))
        self.assertTrue(all(row['sources']['remote_interface'] for row in result['rows']))

    def test_converging_one_sided_claims_conflict_without_a_reverse_row(self):
        source = report(accepted(A, cdp=advertisement(B)), accepted(B),
                        accepted(C, lldp=advertisement(B, protocol='lldp')))
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['counts']['conflicting_rows'], 2)
        self.assertTrue(all(row['reason'] == 'endpoint_conflict' for row in result['rows']))
        # A second protocol from the same exact endpoint is corroboration,
        # whereas the additional endpoint above was a different counterpart.
        source = report(accepted(A, cdp=advertisement(B),
                                 lldp=advertisement(B, protocol='lldp')), accepted(B))
        result = derive_topology(source)
        self.assertEqual(result['counts']['conflicting_rows'], 0)
        self.assertEqual(len(result['links']), 1)
        self.assertEqual(result['links'][0]['direction_count'], 1)

    def test_unmatched_address_is_preserved_without_inventing_a_device(self):
        source = one_sided()
        source['devices'][0]['facts']['cdp']['rows'][0]['management_addresses'] = ['192.0.2.99']
        result = derive_topology(source)
        self.assertEqual(result['rows'][0]['unmatched_addresses'], ['192.0.2.99'])
        self.assertEqual(len(result['links']), 1)
        self.assertEqual(len(result['devices']), 2)
        source['devices'].pop()
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'remote_not_collected')

    def test_self_missing_ports_and_unobserved_remote_port_remain_unresolved(self):
        cases = [('entry_addresses', [A], 'self_neighbor'),
                 ('local_port', None, 'invalid_local_port'),
                 ('remote_port', None, 'invalid_remote_port'),
                 ('local_port', 'GigabitEthernet9/9/9', 'local_interface_not_observed'),
                 ('remote_port', 'GigabitEthernet9/9/9', 'remote_interface_not_observed')]
        for field, value, reason in cases:
            with self.subTest(reason=reason):
                source = one_sided()
                source['devices'][0]['facts']['cdp']['rows'][0][field] = value
                result = derive_topology(source)
                self.assertEqual(result['links'], [])
                self.assertEqual(result['rows'][0]['reason'], reason)

    def test_unknown_remote_profile_remains_explicit(self):
        source = one_sided()
        source['devices'][1]['fingerprint']['os'] = 'nxos'
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'remote_collection_not_eligible')
        self.assertEqual(result['devices'][1]['state'], 'unsupported')

    def test_legacy_xe_lldp_keeps_capture_reference_without_invented_lines(self):
        source = report(accepted(A, lldp=advertisement(B, protocol='lldp')), accepted(B))
        result = derive_topology(source)
        neighbor = result['rows'][0]['sources']['neighbor']
        self.assertEqual(neighbor['line_basis'], 'not_recorded')
        self.assertEqual(neighbor['row_index'], 0)
        self.assertNotIn('source_span', neighbor)
        self.assertNotIn('line_rule', neighbor)
        self.assertEqual(neighbor['command'], 'show lldp neighbors detail')
        self.assertEqual(neighbor['sha256'], command(source['devices'][0], 'lldp')['attempts'][0]['sha256'])

    def test_actual_xr_parser_names_are_exact_and_never_recanonicalized(self):
        left = accepted(A, xr=True, cdp=advertisement(B, local=XR_PORT, remote=XR_PORT, xr=True),
                        lldp=advertisement(B, protocol='lldp', local=XR_PORT, remote=XR_PORT, xr=True))
        right = accepted(B, xr=True, cdp=advertisement(A, local=XR_PORT, remote=XR_PORT, xr=True),
                         lldp=advertisement(A, protocol='lldp', local=XR_PORT, remote=XR_PORT, xr=True))
        source = report(left, right)
        result = derive_topology(source)
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['links'][0]['direction_count'], 2)
        self.assertEqual(len(result['links'][0]['observation_ids']), 4)
        self.assertEqual(result['links'][0]['endpoints'][0]['interface'], XR_PORT)
        for key in ('cdp', 'lldp'):
            left['facts'][key]['rows'][0]['remote_port'] = 'Te0/0/0/1'
        result = derive_topology(report(left, accepted(B, xr=True)))
        self.assertEqual(result['links'], [])
        self.assertTrue(all(row['reason'] == 'remote_interface_not_observed' for row in result['rows']))

    def test_partial_collection_can_supply_fully_consumed_observations(self):
        source = one_sided()
        source['devices'][0].update(state='partial', outcome='partial')
        self.assertEqual(len(derive_topology(source)['links']), 1)


class TopologyAttributionAndBoundsTests(unittest.TestCase):
    def test_actual_partial_parser_outputs_keep_rows_without_authorizing_a_prefix(self):
        source = report(accepted(A, cdp=advertisement(B) +
                                 '  IP address: invalid-suffix\n'), accepted(B))
        self.assertEqual(command(source['devices'][0], 'cdp')['status'], 'partial_parse')
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'neighbor_input_partial')
        source = one_sided()
        device = source['devices'][1]
        device['commands'] = [record for record in device['commands'] if record['key'] != 'interfaces']
        add_parsed(device, 'interfaces',
                   XE_PORT + ' is up, line protocol is up\n  MTU -1 bytes, BW 1000 Kbit/sec\n')
        self.assertEqual(command(device, 'interfaces')['status'], 'partial_parse')
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'remote_interfaces_partial')

    def test_duplicate_command_records_have_no_preferred_capture(self):
        for key in ('identity', 'interfaces', 'cdp'):
            source = one_sided()
            device = source['devices'][0]
            device['commands'].append(deepcopy(command(device, key)))
            self.assertEqual(derive_topology(source)['links'], [])

    def test_stale_successful_facts_behind_failed_command_have_no_authority(self):
        for key in ('cdp', 'interfaces'):
            source = one_sided()
            command(source['devices'][0], key)['status'] = 'timeout'
            result = derive_topology(source)
            self.assertEqual(result['links'], [])
            dependency = next(item for item in result['devices'][0]['dependencies'] if item['key'] == key)
            self.assertEqual(dependency['state'], 'unavailable')

    def test_foreign_attempt_snapshot_address_command_and_sha_path_are_refused(self):
        changes = [('attempt', 2), ('attempt', True), ('snapshot_id', '3' * 32),
                   ('address', C), ('command', 'show interfaces'), ('ordinal', 1),
                   ('sha256', 'a' * 64), ('raw_path', '../unsafe.bin'),
                   ('requested_command', 'show authored-wrong-command')]
        for field, value in changes:
            with self.subTest(field=field, value=value):
                source = one_sided()
                command(source['devices'][0], 'cdp')['attempts'][0][field] = value
                result = derive_topology(source)
                self.assertEqual(result['links'], [])
                dependency = next(item for item in result['devices'][0]['dependencies'] if item['key'] == 'cdp')
                self.assertEqual(dependency['state'], 'invalid')

    def test_identity_and_accepted_queue_state_are_required(self):
        changes = [('state', 'failed'), ('state', 'leased'), ('outcome', 'failed'),
                   ('snapshot_id', '3' * 32), ('attempt', True), ('attempt', 6)]
        for field, value in changes:
            source = one_sided()
            source['devices'][0][field] = value
            self.assertEqual(derive_topology(source)['links'], [])
        for change in ('missing', 'failed', 'foreign_capture', 'unknown_confidence'):
            source = one_sided()
            device = source['devices'][0]
            if change == 'missing':
                device['commands'].pop(0)
            elif change == 'failed':
                command(device, 'identity')['status'] = 'timeout'
            elif change == 'foreign_capture':
                command(device, 'identity')['attempts'][0]['attempt'] = 2
            else:
                device['fingerprint']['confidence'] = 'unknown'
            self.assertEqual(derive_topology(source)['links'], [])

    def test_partial_neighbor_rows_are_visible_but_never_resolved(self):
        source = one_sided()
        device = source['devices'][0]
        record = command(device, 'cdp')
        record['status'] = 'partial_parse'
        record['parse_diagnostics']['unparsed_count'] = 1
        device['facts']['cdp']['unparsed_count'] = 1
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'neighbor_input_partial')
        self.assertIsNotNone(result['rows'][0]['sources']['neighbor'])

    def test_partial_interface_prefix_never_proves_endpoint_uniqueness(self):
        for position in (0, 1):
            source = one_sided()
            device = source['devices'][position]
            record = command(device, 'interfaces')
            record['status'] = 'partial_parse'
            record['parse_diagnostics']['unparsed_count'] = 1
            device['facts']['interfaces']['unparsed_count'] = 1
            result = derive_topology(source)
            self.assertEqual(result['links'], [])
            self.assertIn(result['rows'][0]['reason'], ('local_interfaces_partial', 'remote_interfaces_partial'))

    def test_inline_omitted_bodies_are_explicitly_blocked(self):
        for key in ('cdp', 'interfaces', 'identity'):
            source = one_sided()
            capture_record = command(source['devices'][0], key)['attempts'][0]
            capture_record.update(inline_omitted=True,
                                  text='[Output omitted from HTML size budget; original retained in raw_path.]')
            result = derive_topology(source)
            self.assertEqual(result['links'], [])
            self.assertTrue(any('inline_capture_omitted' in item['reason']
                                for item in result['devices'][0]['dependencies']))
        source = report(accepted(A, lldp=advertisement(B, protocol='lldp')), accepted(B))
        command(source['devices'][0], 'lldp')['attempts'][0]['inline_omitted'] = True
        self.assertEqual(derive_topology(source)['links'], [])

    def test_invalid_spans_are_not_replaced_with_legacy_or_fabricated_lines(self):
        for key in ('cdp', 'lldp', 'interfaces'):
            source = report(accepted(A, **{key: advertisement(B, protocol=key)}), accepted(B)) if key != 'interfaces' else one_sided()
            device = source['devices'][0]
            row = device['facts'][key]['rows'][0]
            row.pop('source_lines', None)
            row['source_span'] = {'start_line': True, 'end_line': 999999}
            result = derive_topology(source)
            self.assertEqual(result['links'], [])
        source = one_sided()
        source['devices'][0]['facts']['cdp']['rows'][0].pop('source_span')
        result = derive_topology(source)
        self.assertEqual(result['rows'][0]['reason'], 'missing_observation_source_span')

    def test_actual_cdp_splitlines_span_accepts_non_lf_separator(self):
        source = report(accepted(A, cdp=advertisement(B).replace('\n', '\x85')), accepted(B))
        result = derive_topology(source)
        self.assertEqual(len(result['links']), 1)
        reference = result['rows'][0]['sources']['neighbor']
        self.assertEqual(reference['line_rule'], 'splitlines')
        self.assertEqual(reference['source_span'], {'start_line': 1, 'end_line': 4})

    def test_invalid_address_suffix_and_budgets_never_leave_a_valid_prefix(self):
        for addresses in ([B, 'not-an-ip'], [B, None], B, [B] * 33, [B, '192.0.2.2%zone']):
            source = one_sided()
            source['devices'][0]['facts']['cdp']['rows'][0]['entry_addresses'] = addresses
            result = derive_topology(source)
            self.assertEqual(result['links'], [])
            self.assertEqual(result['rows'][0]['advertised_addresses'], [])
        source = one_sided()
        source['devices'][0]['facts']['cdp']['rows'][0]['entry_addresses'] = [B] * 32
        result = derive_topology(source)
        self.assertEqual(len(result['links']), 1)
        self.assertEqual(result['rows'][0]['advertised_addresses'], [B])

    def test_address_budget_counts_both_cdp_roles_before_deduplication(self):
        source = one_sided()
        row = source['devices'][0]['facts']['cdp']['rows'][0]
        row.update(entry_addresses=[B] * 17, management_addresses=[B] * 16)
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'][0]['reason'], 'advertised_address_budget')

    def test_explicit_conflicts_and_malformed_endpoint_fields_withhold_resolution(self):
        for change in ({'conflicting_fields': ['interface']}, {'conflicting_fields': ['description']},
                       {'conflicting_fields': 'interface'}, {'duplicate_interface': True},
                       {'duplicate_interface': 'false'}, {'complete': False}, {'complete': 1}):
            source = one_sided()
            source['devices'][1]['facts']['interfaces']['rows'][0].update(change)
            self.assertEqual(derive_topology(source)['links'], [])
        for change in ({'addresses_withheld': True}, {'addresses_withheld': 'false'},
                       {'conflicting_fields': ['remote_port']}, {'complete': False},
                       {'local_port': 'x' * 513}, {'remote_port': 'port\x00'}):
            source = one_sided()
            source['devices'][0]['facts']['cdp']['rows'][0].update(change)
            self.assertEqual(derive_topology(source)['links'], [])

    def test_global_budgets_block_before_any_accepted_prefix(self):
        excessive_devices = reciprocal()
        excessive_devices['devices'].extend({'address': C} for _ in range(511))
        result = derive_topology(excessive_devices)
        self.assertEqual((result['status'], result['reason'], result['links']),
                         ('blocked', 'device_budget_exceeded', []))
        for budget in ('per_input', 'neighbors', 'interfaces'):
            source = reciprocal()
            if budget == 'per_input':
                source['devices'][0]['facts']['cdp']['rows'] *= 4097
            elif budget == 'neighbors':
                source['devices'].append({'address': C, 'facts': {
                    'cdp': {'rows': [{}] * 4096}, 'lldp': {'rows': [{}] * 4096}}})
            else:
                source['devices'].extend({'address': f'198.51.100.{i}', 'facts': {
                    'interfaces': {'rows': [{}] * 4096}}} for i in range(1, 10))
            before = deepcopy(source)
            result = derive_topology(source)
            self.assertEqual(result['status'], 'blocked')
            self.assertEqual(result['rows'], [])
            self.assertEqual(result['links'], [])
            self.assertEqual(source, before)

    def test_malformed_report_containers_are_bounded_blocked_results(self):
        samples = [None, [], {}, {'snapshot': {}}, {'snapshot': {'id': SID}, 'devices': {}},
                   report(None), report({'address': A, 'facts': []}),
                   report({'address': A, 'facts': {'cdp': []}})]
        for sample in samples:
            with self.subTest(sample=sample):
                result = derive_topology(sample)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['links'], [])
                self.assertLessEqual(len(result['diagnostics']), 100)
                json.dumps(result, allow_nan=False)

    def test_malformed_row_suffix_cannot_authorize_a_prefix(self):
        source = one_sided()
        source['devices'][0]['facts']['cdp']['rows'].append(None)
        result = derive_topology(source)
        self.assertEqual(result['links'], [])
        self.assertEqual(result['rows'], [])
        dependency = next(item for item in result['devices'][0]['dependencies'] if item['key'] == 'cdp')
        self.assertEqual(dependency['state'], 'invalid')

    def test_diagnostics_are_sampled_but_reason_counts_are_complete(self):
        source = report(*({'address': f'198.51.100.{index}', 'state': 'failed', 'outcome': 'failed'}
                          for index in range(1, 151)))
        result = derive_topology(source)
        self.assertEqual(len(result['diagnostics']), 100)
        self.assertEqual(result['counts']['diagnostic_count'], 150)
        self.assertEqual(sum(result['reason_counts'].values()), 150)

    def test_pure_deterministic_result_does_not_call_io_or_parsers(self):
        source = reciprocal()
        before = deepcopy(source)
        with patch('builtins.open', side_effect=AssertionError('file access')), \
             patch('socket.create_connection', side_effect=AssertionError('network access')), \
             patch('atlas_collector.parsers.parse', side_effect=AssertionError('parser rerun')):
            first = derive_topology(source)
            second = derive_topology(source)
        self.assertEqual(first, second)
        self.assertEqual(source, before)
        json.dumps(first, allow_nan=False, sort_keys=True)
        first['rows'][0]['sources']['local_interface']['source_span']['start_line'] = 500
        self.assertEqual(source, before)
        self.assertEqual(derive_topology(source), second)


if __name__ == '__main__':
    unittest.main()
