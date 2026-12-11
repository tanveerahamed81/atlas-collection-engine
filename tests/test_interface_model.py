"""Authored IOS XE model contracts; no vendor fixtures, parser or network."""
from copy import deepcopy
import unittest

from atlas_collector.interface_model import derive_interface_model
from derivation_support import XE, XR, add_observation, index_for, make_device


PORT = 'GigabitEthernet2/0/7'


def interface(name=PORT, *, line=1, **fields):
    return {'interface': name, 'oper_state': 'up', 'protocol_state': 'up',
            'oper_state_raw': 'up', 'protocol_state_raw': 'up', 'counters': {},
            'source_lines': {'start': line, 'end': line + 1}, **fields}


def switchport(name=PORT, *, line=1, **fields):
    return {'interface': name, 'operational_mode': 'trunk', 'access_vlan': 31,
            'native_vlan': 32, 'voice_vlan': None, 'encapsulation': 'dot1q',
            'encapsulation_source': 'operational',
            'trunk_allowed_vlans': {'state': 'explicit', 'ids': [31, 32, 47],
                                    'complete': True, 'raw': ['31-32,47']},
            'conflicting_fields': [],
            'source_span': {'start_line': line, 'end_line': line + 2}, **fields}


def fixture(base=None, optional=None, *, base_status='success', base_unparsed=0,
            optional_status='success', optional_unparsed=0):
    device = make_device()
    add_observation(device, 'interfaces', 'show interfaces', 'interfaces',
                    [interface()] if base is None else base,
                    status=base_status, unparsed_count=base_unparsed)
    add_observation(device, 'switchport', 'show interface switchport', 'switchport',
                    [switchport()] if optional is None else optional,
                    status=optional_status, unparsed_count=optional_unparsed)
    return device


def derive(device):
    return derive_interface_model(device['fingerprint'], index_for(device))


class InterfaceModelTests(unittest.TestCase):
    def test_unique_join_preserves_typed_values_and_two_exact_captures(self):
        device = fixture(base=[interface(mtu_bytes=9000, counters={'input_bytes': 0, 'output_bytes': 2**64 - 2})])
        result = derive(device)
        self.assertEqual((result['key'], result['status']), ('interface_model', 'complete'))
        self.assertEqual([(d['key'], d['requirement'], d['state']) for d in result['dependencies']],
                         [('interfaces', 'required', 'observed'), ('switchport', 'optional', 'observed')])
        row = result['rows'][0]
        self.assertEqual(row['interface'], PORT)
        self.assertEqual(row['interface_observation']['counters'], {'input_bytes': 0, 'output_bytes': 18446744073709551614})
        self.assertNotIn('input_packets', row['interface_observation']['counters'])
        self.assertEqual(row['switchport']['observation']['access_vlan'], 31)
        self.assertEqual(row['switchport']['observation']['trunk_allowed_vlans'],
                         {'state': 'explicit', 'ids': [31, 32, 47], 'complete': True})
        for key, expected_span in (('interfaces', {'start_line': 1, 'end_line': 2}),
                                   ('switchport', {'start_line': 1, 'end_line': 3})):
            source = row['sources'][key]
            self.assertEqual(source['command_key'], key)
            self.assertEqual(source['source_span'], expected_span)
            self.assertEqual(source['row_index'], 0)
            self.assertEqual(source['attempt_index'], 0)
            self.assertEqual(source['sha256'], device['commands'][1 if key == 'interfaces' else 2]['attempts'][0]['sha256'])

    def test_no_mutation_or_nested_alias_including_dependency_captures(self):
        device = fixture(base=[interface(counters={'output_packets': 9}, output_drops={'value': 0, 'unit': 'unknown'})])
        before = deepcopy(device)
        result = derive(device)
        self.assertEqual(device, before)
        row = result['rows'][0]
        row['interface_observation']['counters']['output_packets'] = 123
        row['interface_observation']['output_drops']['value'] = 4
        row['switchport']['observation']['trunk_allowed_vlans']['ids'].append(4000)
        row['sources']['interfaces']['source_span']['start_line'] = 20
        result['dependencies'][0]['capture']['sha256'] = 'changed'
        self.assertEqual(device, before)
        self.assertEqual(derive(device)['status'], 'complete')

    def test_optional_empty_and_optional_missing_are_different(self):
        device = fixture(optional=[])
        observed = derive(device)
        self.assertEqual(observed['status'], 'complete')
        self.assertTrue(observed['dependencies'][1]['recognized_empty'])
        self.assertEqual(observed['rows'][0]['switchport']['state'], 'unobserved')
        device['commands'].pop()
        device['facts'].pop('switchport')
        missing = derive(device)
        self.assertEqual(missing['status'], 'partial')
        self.assertEqual(missing['dependencies'][1]['state'], 'unavailable')
        self.assertFalse(missing['dependencies'][1]['recognized_empty'])
        self.assertEqual(missing['rows'][0]['switchport']['reason'], 'command_not_collected')

    def test_failed_optional_command_never_authorizes_stale_enrichment(self):
        for status in ('timeout', 'unsupported', 'parse_unknown', 'connection_error'):
            with self.subTest(status=status):
                result = derive(fixture(optional_status=status))
                self.assertEqual(result['status'], 'partial')
                row = result['rows'][0]
                self.assertEqual(row['switchport']['state'], 'unavailable')
                self.assertIsNone(row['switchport']['observation'])
                self.assertIsNone(row['sources']['switchport'])
                self.assertEqual(row['interface_observation']['oper_state'], 'up')

    def test_missing_required_command_blocks_even_if_facts_remain(self):
        device = fixture()
        del device['commands'][1]
        result = derive(device)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['reason'], 'required_interfaces_unavailable')
        self.assertEqual(result['rows'], [])

    def test_failed_required_command_cannot_be_successful_empty(self):
        result = derive(fixture(base=[], base_status='timeout'))
        self.assertEqual(result['status'], 'blocked')
        self.assertFalse(result['dependencies'][0]['recognized_empty'])
        self.assertEqual(result['rows'], [])

    def test_recognized_empty_required_still_records_missing_optional(self):
        device = fixture(base=[], optional=[])
        self.assertEqual(derive(device)['status'], 'complete')
        device['commands'].pop()
        result = derive(device)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['rows'], [])
        self.assertTrue(result['dependencies'][0]['recognized_empty'])

    def test_partial_required_preserves_independent_rows_and_marks_partial(self):
        result = derive(fixture(base=[interface(counters={'input_packets': 0})],
                                base_status='partial_parse', base_unparsed=3))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['dependencies'][0]['state'], 'partial')
        self.assertEqual(result['rows'][0]['status'], 'partial')
        self.assertEqual(result['rows'][0]['interface_observation']['counters']['input_packets'], 0)

    def test_partial_optional_keeps_attributed_observation_without_complete_claim(self):
        result = derive(fixture(optional_status='partial_parse', optional_unparsed=1))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['rows'][0]['status'], 'partial')
        self.assertEqual(result['rows'][0]['switchport']['reason'], 'partial_parse')
        self.assertEqual(result['rows'][0]['switchport']['observation']['native_vlan'], 32)

    def test_join_never_folds_case_aliases_or_partial_name_prefixes(self):
        for name in ('Gi2/0/7', 'gigabitethernet2/0/7', PORT + '.100', 'GigabitEthernet2/0/70'):
            with self.subTest(name=name):
                result = derive(fixture(optional=[switchport(name)]))
                self.assertEqual(result['status'], 'complete')
                row = result['rows'][0]
                self.assertEqual(row['switchport'], {'state': 'unobserved', 'reason': 'no_exact_match', 'observation': None})
                self.assertIsNone(row['sources']['switchport'])

    def test_duplicate_base_rows_are_retained_without_enrichment(self):
        result = derive(fixture(base=[interface(), interface(line=4, oper_state='down')]))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual([r['sources']['interfaces']['row_index'] for r in result['rows']], [0, 1])
        for row in result['rows']:
            self.assertEqual(row['switchport']['reason'], 'ambiguous_base_interface')
            self.assertIsNone(row['switchport']['observation'])
            self.assertEqual(row['status'], 'partial')

    def test_duplicate_optional_rows_never_choose_first_even_when_identical(self):
        for vlan in (31, 90):
            with self.subTest(second_vlan=vlan):
                result = derive(fixture(optional=[switchport(), switchport(line=5, access_vlan=vlan)]))
                match = result['rows'][0]['switchport']
                self.assertEqual(match['state'], 'ambiguous')
                self.assertEqual(match['candidate_count'], 2)
                self.assertEqual([s['row_index'] for s in match['candidate_sources']], [0, 1])
                self.assertIsNone(match['observation'])
                self.assertEqual(result['status'], 'partial')

    def test_parser_duplicate_flag_prevents_join_when_only_one_row_survives(self):
        result = derive(fixture(base=[interface(duplicate_interface=True)]))
        self.assertEqual(result['rows'][0]['switchport']['state'], 'ambiguous')
        self.assertEqual(result['status'], 'partial')

    def test_declared_name_conflict_cannot_authorize_a_unique_looking_join(self):
        for dependency in ('interfaces', 'switchport'):
            with self.subTest(dependency=dependency):
                device = fixture()
                device['facts'][dependency]['rows'][0]['conflicting_fields'] = ['interface']
                result = derive(device)
                self.assertEqual(result['status'], 'partial')
                self.assertEqual(result['rows'][0]['switchport']['state'], 'ambiguous')
                self.assertIsNone(result['rows'][0]['switchport']['observation'])

    def test_conflicting_values_are_withheld_while_uncontested_fields_survive(self):
        base = interface(mtu_bytes=9000, speed_bps=1000000000, conflicting_fields=['mtu_bytes'],
                         counters={'input_packets': 1, 'output_packets': 2},
                         conflicting_counters=['input_packets'])
        optional = switchport(access_vlan=99, conflicting_fields=['access_vlan', 'operational_encapsulation'])
        result = derive(fixture(base=[base], optional=[optional]))
        row = result['rows'][0]
        self.assertEqual(result['status'], 'partial')
        self.assertNotIn('mtu_bytes', row['interface_observation'])
        self.assertEqual(row['interface_observation']['speed_bps'], 1000000000)
        self.assertEqual(row['interface_observation']['counters'], {'output_packets': 2})
        self.assertNotIn('access_vlan', row['switchport']['observation'])
        self.assertNotIn('encapsulation', row['switchport']['observation'])
        self.assertEqual(row['switchport']['observation']['native_vlan'], 32)

    def test_admin_up_vlan_membership_and_drop_units_are_never_inferred(self):
        result = derive(fixture(base=[interface('Vlan37', output_drops={'value': 0, 'unit': 'unknown'})], optional=[]))
        row = result['rows'][0]
        self.assertNotIn('vlan_id', row)
        self.assertNotIn('vlanId', row['interface_observation'])
        self.assertNotIn('admin_state', row['interface_observation'])
        self.assertEqual(row['interface_observation']['output_drops'], {'value': 0, 'unit': 'unknown'})
        self.assertEqual(row['switchport']['state'], 'unobserved')

    def test_only_explicit_shutdown_retains_admin_down(self):
        explicit = interface(oper_state='down', oper_state_raw='administratively down', admin_state='down')
        self.assertEqual(derive(fixture(base=[explicit]))['rows'][0]['interface_observation']['admin_state'], 'down')
        for value in ('up', 'down'):
            projected = derive(fixture(base=[interface(admin_state=value)]))
            self.assertNotIn('admin_state', projected['rows'][0]['interface_observation'])
            self.assertEqual(projected['status'], 'partial')

    def test_symbolic_all_observed_none_and_unobserved_remain_distinct(self):
        for trunk in ({'state': 'all', 'ids': None, 'complete': True},
                      {'state': 'none', 'ids': [], 'complete': True},
                      {'state': 'unobserved', 'ids': None, 'complete': False}):
            with self.subTest(state=trunk['state']):
                result = derive(fixture(optional=[switchport(trunk_allowed_vlans=trunk)]))
                self.assertEqual(result['status'], 'complete')
                self.assertEqual(result['rows'][0]['switchport']['observation']['trunk_allowed_vlans'], trunk)

    def test_invalid_types_ranges_and_unfinished_trunk_are_partial_not_coerced(self):
        base = interface(mtu_bytes=True, counters={'input_packets': -1, 'output_packets': '0'},
                         description='x' * 513)
        bad_trunks = [
            {'state': 'explicit', 'ids': [2, 1], 'complete': True},
            {'state': 'explicit', 'ids': [2, 2], 'complete': True},
            {'state': 'explicit', 'ids': [1, 4095], 'complete': True},
            {'state': 'explicit', 'ids': [1, True], 'complete': True},
            {'state': 'all', 'ids': None, 'complete': False},
        ]
        for trunk in bad_trunks:
            with self.subTest(trunk=trunk):
                result = derive(fixture(base=[base], optional=[switchport(access_vlan=0, trunk_allowed_vlans=trunk)]))
                row = result['rows'][0]
                self.assertEqual(result['status'], 'partial')
                self.assertNotIn('mtu_bytes', row['interface_observation'])
                self.assertNotIn('description', row['interface_observation'])
                self.assertEqual(row['interface_observation']['counters'], {})
                self.assertNotIn('access_vlan', row['switchport']['observation'])
                self.assertNotIn('trunk_allowed_vlans', row['switchport']['observation'])

    def test_wrong_parser_or_attempt_metadata_blocks_required_observation(self):
        for mutation in ('parser', 'snapshot', 'attempt', 'sha_path'):
            with self.subTest(mutation=mutation):
                device = fixture()
                record = device['commands'][1]
                if mutation == 'parser':
                    record['parse_diagnostics']['parser'] = 'switchport'
                elif mutation == 'snapshot':
                    record['attempts'][0]['snapshot_id'] = '9' * 32
                elif mutation == 'attempt':
                    record['attempts'][0]['attempt'] = 2
                else:
                    record['attempts'][0]['sha256'] = '9' * 64
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['dependencies'][0]['state'], 'invalid')
                self.assertEqual(result['rows'], [])

    def test_bad_optional_source_span_withholds_enrichment(self):
        device = fixture()
        device['facts']['switchport']['rows'][0]['source_span']['end_line'] = 90
        result = derive(device)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['rows'][0]['switchport']['state'], 'invalid')
        self.assertIsNone(result['rows'][0]['switchport']['observation'])
        self.assertIsNone(result['rows'][0]['sources']['switchport'])

    def test_invalid_duplicate_source_does_not_promote_other_candidate(self):
        device = fixture(base=[interface(), interface(line=3)])
        device['facts']['interfaces']['rows'][1]['source_lines']['end'] = 900
        result = derive(device)
        self.assertEqual(len(result['rows']), 1)
        self.assertEqual(result['rows'][0]['switchport']['state'], 'ambiguous')
        self.assertEqual(result['status'], 'partial')

    def test_ambiguous_candidate_sources_and_diagnostics_are_bounded(self):
        optional = [switchport(line=3*i+1) for i in range(20)]
        result = derive(fixture(optional=optional))
        match = result['rows'][0]['switchport']
        self.assertEqual(match['candidate_count'], 20)
        self.assertEqual(len(match['candidate_sources']), 16)
        self.assertEqual(match['candidate_sources_omitted'], 4)
        device = fixture(base=[interface(f'Loopback{i}') for i in range(130)], optional=[])
        for row in device['facts']['interfaces']['rows']:
            row['source_lines']['end'] = 100
        result = derive(device)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['diagnostic_count'], 130)
        self.assertEqual(len(result['diagnostics']), 100)

    def test_excessive_required_row_count_is_invalid_without_truncation(self):
        result = derive(fixture(base=[interface()] * 4097))
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['rows'], [])
        self.assertEqual(result['dependencies'][0]['reason'], 'invalid_or_excessive_observation_rows')

    def test_total_copied_vlan_budget_withholds_later_field_and_marks_partial(self):
        # 257 complete VLAN domains require 1,052,158 copied IDs. The documented
        # 1,048,576 limit permits 256 full rows; the next field remains withheld.
        names = [f'GigabitEthernet3/0/{i}' for i in range(1, 258)]
        base = [interface(name) for name in names]
        optional = [switchport(name, trunk_allowed_vlans={'state': 'explicit', 'ids': list(range(1, 4095)), 'complete': True})
                    for name in names]
        result = derive(fixture(base=base, optional=optional))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['rows'][255]['switchport']['observation']['trunk_allowed_vlans']['ids']), 4094)
        self.assertNotIn('trunk_allowed_vlans', result['rows'][256]['switchport']['observation'])
        self.assertIn('vlan_id_budget_exceeded', result['rows'][256]['diagnostics'])

    def test_foreign_or_unknown_identity_is_not_applicable(self):
        for identity in (XR, {}, {'vendor': 'arista', 'os': 'iosxe'}, None):
            with self.subTest(identity=identity):
                result = derive_interface_model(identity, index_for(fixture()))
                self.assertEqual(result['status'], 'not_applicable')
                self.assertEqual(result['rows'], [])
                self.assertEqual(result['dependencies'], [])

    def test_unqualified_iosxe_identity_never_authorizes_derived_observation(self):
        identities = [{**XE, 'confidence': value} for value in ('unknown', 'ambiguous', None)]
        identities += [{**XE, 'version': value} for value in (None, '', '99.9.9', '17.9', 17, '7' * 129)]
        for identity in identities:
            with self.subTest(identity=identity):
                result = derive_interface_model(identity, index_for(fixture()))
                self.assertEqual(result['status'], 'not_applicable')
                self.assertEqual(result['reason'], 'identity_not_qualified')
                self.assertEqual(result['rows'], [])
                self.assertEqual(result['dependencies'], [])


if __name__ == '__main__':
    unittest.main()
