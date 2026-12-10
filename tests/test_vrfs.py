"""Original VRF fixtures exercise boundaries and evidence uncertainty."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from atlas_collector.vrfs import parse_vrfs


def header(name='BLUE', identifier=11, rd='64512:11'):
    identity = '' if identifier is None else f' (VRF Id = {identifier})'
    distinguisher = '' if rd is None else ' ' + rd
    return f'VRF {name}{identity}; default RD{distinguisher}\n'


def afi(family='IPV4'):
    return f'Address family {family} Unicast (Table ID = 11):\n'


def targets(direction='Import', tokens='RT:64512:110'):
    return f'  {direction} VPN route-target communities\n    {tokens}\n'


class VrfParserTests(unittest.TestCase):
    def test_authored_inventory_keeps_afis_interfaces_and_final_eof_section(self):
        transcript = (header() + '  Interfaces:\n    Gi1/0/1 Gi1/0/2.110\n' + afi() +
                      targets() + targets('Export', 'RT:64512:111') + afi('IPV6') +
                      targets('Import', 'RT:64512:610') + header('GREEN', 12, '64512:12') +
                      '  Interfaces:\n    Vl120\n' + afi() + targets('Export', 'RT:64512:120'))
        result = parse_vrfs(transcript.rstrip('\n'))
        self.assertTrue(result['recognized'])
        self.assertEqual(result['unparsed_count'], 0)
        first, second = result['rows']
        self.assertEqual((first['name'], first['vrf_id'], first['route_distinguisher']),
                         ('BLUE', 11, '64512:11'))
        self.assertEqual(first['interfaces'], {
            'state': 'observed', 'values': ['GigabitEthernet1/0/1', 'GigabitEthernet1/0/2.110'],
            'raw': ['Gi1/0/1 Gi1/0/2.110'], 'complete': True, 'observed_count': 2})
        self.assertEqual(first['source_span'], {'start_line': 1, 'end_line': 11})
        ipv4, ipv6 = first['address_families']
        self.assertEqual([ipv4['family'], ipv6['family']], ['ipv4', 'ipv6'])
        self.assertEqual(ipv4['export_targets']['values'], ['RT:64512:111'])
        self.assertEqual(ipv6['import_targets']['values'], ['RT:64512:610'])
        self.assertEqual(ipv6['export_targets']['state'], 'unobserved')
        self.assertIsNone(ipv6['export_targets']['values'])
        self.assertEqual(ipv6['source_span'], {'start_line': 9, 'end_line': 11})
        self.assertEqual(second['source_span'], {'start_line': 12, 'end_line': 17})
        self.assertEqual(second['interfaces']['values'], ['Vlan120'])

    def test_exact_valid_name_header_is_a_partial_observation(self):
        result = parse_vrfs(header(identifier=None, rd=None))
        self.assertTrue(result['recognized'])
        row, = result['rows']
        self.assertEqual(row['name'], 'BLUE')
        self.assertIsNone(row['vrf_id'])
        self.assertIsNone(row['route_distinguisher'])
        self.assertEqual(row['interfaces']['state'], 'unobserved')
        self.assertIsNone(row['interfaces']['values'])
        self.assertEqual(row['address_families'], [])

    def test_empty_looking_output_never_proves_empty_inventory(self):
        for text in ('', ' \n', 'VRF Name ID RD\n', 'No VRFs configured\n',
                     'Total VRFs: 0\n', 'VRF detail\n', '% Invalid input detected\n'):
            with self.subTest(text=text):
                result = parse_vrfs(text)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])

    def test_names_are_opaque_case_sensitive_and_never_infer_default_context(self):
        names = ['BLUE', 'blue', 'default', 'Mgmt-vrf', 'x;$(inert)', '<opaque>']
        rows = parse_vrfs(''.join(header(name, 1, '64512:1') for name in names))['rows']
        self.assertEqual([row['name'] for row in rows], names)
        self.assertTrue(all(not row['duplicate_name'] for row in rows))
        self.assertTrue(all(not row['conflicting_fields'] for row in rows))
        self.assertTrue(all('command' not in row and 'routing_context' not in row for row in rows))

    def test_name_spaces_length_and_indented_headers_do_not_extend_the_grammar(self):
        for text in (header('two names'), header('x' * 257), '  ' + header()):
            with self.subTest(text=text[:80]):
                result = parse_vrfs(text)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertGreater(result['unparsed_count'], 0)

    def test_same_rd_is_not_a_global_vrf_key(self):
        result = parse_vrfs(header('BLUE', 11) + header('GREEN', 12))
        self.assertEqual(len(result['rows']), 2)
        self.assertTrue(all(not row['conflicting_fields'] for row in result['rows']))

    def test_ids_use_bounded_unsigned_integers_and_allow_zero(self):
        for number in (0, 2 ** 32 - 1):
            self.assertEqual(parse_vrfs(header(identifier=number))['rows'][0]['vrf_id'], number)
        for raw in (str(2 ** 32), '9' * 100, '00000000000'):
            with self.subTest(raw=raw[:20]):
                result = parse_vrfs(header(identifier=raw))
                self.assertTrue(result['recognized'])
                self.assertIsNone(result['rows'][0]['vrf_id'])
                self.assertGreater(result['unparsed_count'], 0)

    def test_table_id_fills_only_an_unconflicted_id(self):
        row, = parse_vrfs(header(identifier=None) + '  VRF Table ID = 12\n')['rows']
        self.assertEqual(row['vrf_id'], 12)
        row, = parse_vrfs(header() + '  VRF Table ID = 12\n  VRF Table ID = 11\n')['rows']
        self.assertIsNone(row['vrf_id'])
        self.assertIsNone(row['vrf_id_raw'])
        self.assertIn('vrf_id', row['conflicting_fields'])

    def test_invalid_second_table_id_does_not_leave_first_authoritative(self):
        row, = parse_vrfs(header() + '  VRF Table ID = unreadable\n')['rows']
        self.assertIsNone(row['vrf_id'])
        self.assertIn('vrf_id', row['conflicting_fields'])

    def test_rd_preserves_raw_unknowns_and_rejects_prefix_only_matches(self):
        for raw in ('<not set>', '64512:1garbage', '999.1.1.1:1', '1.2.3.04:1',
                    '4294967296:1', '1:4294967296', '-1:2', ''):
            with self.subTest(raw=raw):
                result = parse_vrfs(header(rd=raw))
                row, = result['rows']
                self.assertIsNone(row['route_distinguisher'])
                if raw:
                    self.assertEqual(row['route_distinguisher_raw'], raw)
                    self.assertGreater(result['unparsed_count'], 0)
        row, = parse_vrfs(header(rd='192.0.2.1:123'))['rows']
        self.assertEqual(row['route_distinguisher'], '192.0.2.1:123')

    def test_rd_suffix_is_diagnosed_without_hiding_a_valid_rd(self):
        result = parse_vrfs(header(rd='64512:1; unsupported extra field'))
        self.assertEqual(result['rows'][0]['route_distinguisher'], '64512:1')
        self.assertEqual(result['unparsed_count'], 1)

    def test_missing_interfaces_and_absence_markers_are_not_empty_lists(self):
        unobserved = parse_vrfs(header())['rows'][0]['interfaces']
        self.assertEqual(unobserved['state'], 'unobserved')
        for body in ('', '    [none]\n', '    [No interfaces]\n', '    none\n'):
            with self.subTest(body=body):
                collection = parse_vrfs(header() + '  Interfaces:\n' + body)['rows'][0]['interfaces']
                self.assertEqual(collection['state'], 'unknown')
                self.assertFalse(collection['complete'])
                self.assertIsNone(collection['values'])

    def test_subinterfaces_remain_distinct_and_raw_members_remain_inspectable(self):
        row, = parse_vrfs(header() + '  Interfaces:\n    Gi0/1 Gi0/1.100 Gi0/1.101\n')['rows']
        self.assertEqual(row['interfaces']['values'],
                         ['GigabitEthernet0/1', 'GigabitEthernet0/1.100', 'GigabitEthernet0/1.101'])
        self.assertEqual(row['interfaces']['observed_count'], 3)

    def test_malformed_member_invalidates_entire_collection(self):
        row, = parse_vrfs(header() + '  Interfaces:\n    Gi0/1 Gi0/2 ???\n')['rows']
        self.assertEqual(row['interfaces']['state'], 'unknown')
        self.assertIsNone(row['interfaces']['values'])
        self.assertEqual(row['interfaces']['observed_count'], 3)
        self.assertEqual(row['interfaces']['raw'], ['Gi0/1 Gi0/2 ???'])

    def test_afis_do_not_share_target_lists(self):
        row, = parse_vrfs(header() + afi() + targets() + afi('IPV6') +
                         targets('Export', 'RT:192.0.2.1:99'))['rows']
        ipv4, ipv6 = row['address_families']
        self.assertEqual(ipv4['import_targets']['values'], ['RT:64512:110'])
        self.assertEqual(ipv4['export_targets']['state'], 'unobserved')
        self.assertEqual(ipv6['import_targets']['state'], 'unobserved')
        self.assertEqual(ipv6['export_targets']['values'], ['RT:192.0.2.1:99'])

    def test_unscoped_targets_stay_unspecified(self):
        row, = parse_vrfs(header() + targets() + afi() + targets('Export'))['rows']
        unspecified, ipv4 = row['address_families']
        self.assertEqual(unspecified['family'], 'unspecified')
        self.assertEqual(unspecified['import_targets']['values'], ['RT:64512:110'])
        self.assertEqual(ipv4['import_targets']['state'], 'unobserved')

    def test_unknown_afi_fences_targets_until_a_supported_afi_heading(self):
        text = (header() + afi() + targets() + afi('L2VPN') +
                targets('Export', 'RT:64512:999') + afi('IPV6') + targets('Export', 'RT:64512:610'))
        result = parse_vrfs(text)
        row, = result['rows']
        self.assertEqual([x['family'] for x in row['address_families']], ['ipv4', 'ipv6'])
        self.assertEqual(row['address_families'][0]['export_targets']['state'], 'unobserved')
        self.assertEqual(row['address_families'][1]['export_targets']['values'], ['RT:64512:610'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_malformed_afi_is_a_boundary_even_when_family_token_looks_supported(self):
        result = parse_vrfs(header() + afi() + targets() + 'Address family IPV6\n' + targets('Export'))
        row, = result['rows']
        self.assertEqual(len(row['address_families']), 1)
        self.assertEqual(row['address_families'][0]['export_targets']['state'], 'unobserved')

    def test_pending_unknown_nested_section_cannot_supply_afi_or_id(self):
        text = (header(identifier=None) + afi() + targets('Export') +
                '      Unsupported nested object:\n' +
                '        Address family IPV6 Unicast (Table ID = 8):\n' +
                '          Import VPN route-target communities\n            RT:64512:999\n' +
                '        VRF Table ID = 999\n')
        result = parse_vrfs(text)
        row, = result['rows']
        self.assertIsNone(row['vrf_id'])
        self.assertEqual([f['family'] for f in row['address_families']], ['ipv4'])
        self.assertEqual(row['address_families'][0]['export_targets']['state'], 'unknown')
        self.assertGreater(result['unparsed_count'], 0)

    def test_unknown_sibling_does_not_lend_vrf_scope_to_nested_interface_list(self):
        row, = parse_vrfs(header() + '  Unsupported object:\n    Interfaces:\n      Gi0/9\n')['rows']
        self.assertEqual(row['interfaces']['state'], 'unobserved')

    def test_orphan_lines_and_malformed_vrf_header_do_not_borrow_previous_name(self):
        result = parse_vrfs(afi() + targets() + header() + afi() + targets() +
                            'VRF malformed alternate heading\n  Interfaces:\n    Gi0/9\n')
        row, = result['rows']
        self.assertEqual(row['name'], 'BLUE')
        self.assertEqual(row['interfaces']['state'], 'unobserved')
        self.assertEqual(len(row['address_families']), 1)
        self.assertGreater(result['unparsed_count'], 0)

    def test_unrelated_unindented_text_ends_record_scope(self):
        row, = parse_vrfs(header() + 'Other command begins here\n' + afi() + targets())['rows']
        self.assertEqual(row['address_families'], [])
        self.assertEqual(row['source_span'], {'start_line': 1, 'end_line': 1})

    def test_route_target_syntax_is_whole_bounded_tokens(self):
        for token in ('RT:64512:11suffix', 'prefixRT:64512:11', 'rt:64512:11',
                      'RT:999.0.0.1:1', 'RT:1:4294967296', 'RT:4294967296:1',
                      'RT:1:1,', 'none', '[none]'):
            with self.subTest(token=token):
                row, = parse_vrfs(header() + afi() + targets(tokens='RT:64512:110 ' + token))['rows']
                collection = row['address_families'][0]['import_targets']
                self.assertEqual(collection['state'], 'unknown')
                self.assertIsNone(collection['values'])
                self.assertEqual(collection['observed_count'], 2)

    def test_inline_targets_and_no_final_newline_are_supported(self):
        row, = parse_vrfs(header() + afi() +
                         '  Import VPN route-target communities RT:64512:11 RT:192.0.2.1:12')['rows']
        collection = row['address_families'][0]['import_targets']
        self.assertEqual(collection['values'], ['RT:64512:11', 'RT:192.0.2.1:12'])
        self.assertTrue(collection['complete'])

    def test_unfinished_target_heading_is_unknown_not_empty(self):
        row, = parse_vrfs(header() + afi() + '  Import VPN route-target communities')['rows']
        collection = row['address_families'][0]['import_targets']
        self.assertEqual(collection['state'], 'unknown')
        self.assertIsNone(collection['values'])
        self.assertEqual(collection['observed_count'], 0)

    def test_repeated_target_direction_preserves_count_and_detects_conflict(self):
        row, = parse_vrfs(header() + afi() + targets() + targets())['rows']
        collection = row['address_families'][0]['import_targets']
        self.assertEqual(collection['state'], 'observed')
        self.assertEqual(collection['observed_count'], 2)
        self.assertEqual(collection['raw'], ['RT:64512:110', 'RT:64512:110'])
        row, = parse_vrfs(header() + afi() + targets() + targets(tokens='RT:64512:999'))['rows']
        collection = row['address_families'][0]['import_targets']
        self.assertEqual(collection['state'], 'unknown')
        self.assertIsNone(collection['values'])
        self.assertIn('address_families.ipv4.import_targets', row['conflicting_fields'])

    def test_repeated_afis_remain_separate_with_visible_conflicts(self):
        row, = parse_vrfs(header() + afi() + targets() + afi() + targets(tokens='RT:64512:999'))['rows']
        self.assertEqual(len(row['address_families']), 2)
        self.assertEqual([f['import_targets']['values'] for f in row['address_families']],
                         [['RT:64512:110'], ['RT:64512:999']])
        self.assertIn('address_families.ipv4.import_targets', row['conflicting_fields'])

    def test_duplicate_names_retain_records_and_conflicts_without_merging(self):
        result = parse_vrfs(header() + afi() + targets() + header(identifier=12, rd='64512:12') +
                            afi() + targets(tokens='RT:64512:999'))
        first, second = result['rows']
        self.assertEqual((first['vrf_id'], second['vrf_id']), (11, 12))
        for row in (first, second):
            self.assertTrue(row['duplicate_name'])
            for field in ('vrf_id', 'route_distinguisher', 'address_families.ipv4.import_targets'):
                self.assertIn(field, row['conflicting_fields'])

    def test_same_name_same_observation_still_remains_two_records(self):
        rows = parse_vrfs(header() + header())['rows']
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row['duplicate_name'] for row in rows))
        self.assertTrue(all(not row['conflicting_fields'] for row in rows))

    def test_platform_records_are_visibly_omitted_and_never_swallow_the_next_vrf(self):
        internal = header('__Platform_Internal', 99, '64512:99') + afi() + targets()
        result = parse_vrfs(internal)
        self.assertFalse(result['recognized'])
        self.assertEqual(result['rows'], [])
        self.assertEqual(result['skipped_internal_count'], 1)
        self.assertGreater(result['unparsed_count'], 0)
        result = parse_vrfs(header() + internal + header('GREEN', 12))
        self.assertEqual([row['name'] for row in result['rows']], ['BLUE', 'GREEN'])
        self.assertEqual(result['skipped_internal_count'], 1)

    def test_control_or_oversized_lines_fence_pending_collections(self):
        for bad_line in ('    Gi0/2\x00ignored', '    ' + 'x' * 4096):
            with self.subTest(line=bad_line[:20]):
                result = parse_vrfs(header() + '  Interfaces:\n    Gi0/1\n' + bad_line + '\n' +
                                    '    Gi0/3\n' + header('GREEN', 12))
                first, second = result['rows']
                self.assertEqual(first['interfaces']['state'], 'unknown')
                self.assertEqual(second['name'], 'GREEN')
                self.assertGreater(result['unparsed_count'], 0)

    def test_input_and_line_limits_reject_whole_document(self):
        with patch('atlas_collector.vrfs._MAX_INPUT', 20):
            self.assertFalse(parse_vrfs(header())['recognized'])
            self.assertEqual(parse_vrfs(header())['rows'], [])
        with patch('atlas_collector.vrfs._MAX_LINES', 2):
            result = parse_vrfs(header() + afi() + targets())
            self.assertFalse(result['recognized'])
            self.assertEqual(result['rows'], [])

    def test_record_limit_makes_document_unrecognized_with_bounded_rows(self):
        with patch('atlas_collector.vrfs._MAX_RECORDS', 2):
            result = parse_vrfs(header('A') + header('B') + header('C'))
        self.assertFalse(result['recognized'])
        self.assertEqual([row['name'] for row in result['rows']], ['A', 'B'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_collection_token_limit_never_leaves_complete_prefix(self):
        with patch('atlas_collector.vrfs._MAX_VALUES', 2):
            row, = parse_vrfs(header() + afi() + targets(tokens='RT:1:1 RT:1:2 RT:1:3') +
                             '    RT:1:4\n')['rows']
        collection = row['address_families'][0]['import_targets']
        self.assertEqual(collection['state'], 'unknown')
        self.assertIsNone(collection['values'])
        self.assertEqual(collection['observed_count'], 4)

    def test_collection_text_and_line_limits_are_unknown_with_counts(self):
        for constant, budget in (('_MAX_COLLECTION_TEXT', 10), ('_MAX_RAW_LINES', 1)):
            with self.subTest(constant=constant), patch('atlas_collector.vrfs.' + constant, budget):
                row, = parse_vrfs(header() + afi() + targets() + '    RT:64512:111\n')['rows']
                collection = row['address_families'][0]['import_targets']
                self.assertEqual(collection['state'], 'unknown')
                self.assertEqual(collection['observed_count'], 2)
                self.assertFalse(collection['complete'])

    def test_total_value_budget_applies_across_records(self):
        with patch('atlas_collector.vrfs._MAX_TOTAL_VALUES', 1):
            result = parse_vrfs(header('A') + afi() + targets() + header('B') + afi() + targets())
        self.assertEqual(result['rows'][0]['address_families'][0]['import_targets']['state'], 'observed')
        self.assertEqual(result['rows'][1]['address_families'][0]['import_targets']['state'], 'unknown')

    def test_afi_budgets_fence_omitted_sections(self):
        for constant in ('_MAX_AFIS', '_MAX_TOTAL_AFIS'):
            with self.subTest(constant=constant), patch('atlas_collector.vrfs.' + constant, 1):
                row, = parse_vrfs(header() + afi() + targets() + afi('IPV6') + targets('Export'))['rows']
                self.assertEqual(len(row['address_families']), 1)
                self.assertEqual(row['address_families'][0]['export_targets']['state'], 'unobserved')

    def test_diagnostics_are_bounded_and_count_all_unrecognized_lines(self):
        result = parse_vrfs(('x' * 800 + '\n') * 120)
        self.assertFalse(result['recognized'])
        self.assertEqual(result['unparsed_count'], 120)
        self.assertEqual(len(result['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in result['unparsed_lines']))

    def test_crlf_tabs_and_keyword_case_do_not_change_opaque_name(self):
        row, = parse_vrfs('vrf MiXeD (vrf id = 0); DEFAULT rd 64512:1\r\n'
                         '\tInterfaces:\r\n\t\tGi0/1\r\n')['rows']
        self.assertEqual(row['name'], 'MiXeD')
        self.assertEqual(row['vrf_id'], 0)
        self.assertEqual(row['interfaces']['values'], ['GigabitEthernet0/1'])


if __name__ == '__main__':
    unittest.main()
