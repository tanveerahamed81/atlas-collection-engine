"""Independent switchport contracts with authored synthetic transcripts."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from atlas_collector.switchport import parse_switchport


def record(name='Gi1/0/1', mode='static access', trunk='1,10,20-22', *, voice='100'):
    return (f'Name: {name}\nOperational Mode: {mode}\n'
            'Administrative Trunking Encapsulation: dot1q\n'
            'Operational Trunking Encapsulation: native\n'
            'Access Mode VLAN: 10 (synthetic-users)\n'
            'Trunking Native Mode VLAN: 1 (synthetic-default)\n'
            f'Voice VLAN: {voice}\nTrunking VLANs Enabled: {trunk}\n')


class SwitchportParserTests(unittest.TestCase):
    def test_complete_record_preserves_values_raw_and_provenance(self):
        parsed = parse_switchport(record())
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['interface'], 'GigabitEthernet1/0/1')
        self.assertEqual(row['operational_mode'], 'access')
        self.assertEqual(row['operational_mode_raw'], 'static access')
        self.assertEqual(row['encapsulation'], 'native')
        self.assertEqual(row['encapsulation_source'], 'operational')
        self.assertEqual(row['administrative_encapsulation_raw'], 'dot1q')
        self.assertEqual((row['access_vlan'], row['native_vlan'], row['voice_vlan']), (10, 1, 100))
        self.assertEqual(row['access_vlan_raw'], '10 (synthetic-users)')
        self.assertEqual(row['trunk_allowed_vlans'], {
            'state': 'explicit', 'ids': [1, 10, 20, 21, 22],
            'raw': ['1,10,20-22'], 'complete': True})
        self.assertEqual(row['source_span'], {'start_line': 1, 'end_line': 8})
        self.assertEqual(row['conflicting_fields'], [])

    def test_operational_mode_never_infers_admin_or_enabled_state(self):
        row, = parse_switchport('Name: Gi1/0/1\nOperational Mode: down\n')['rows']
        self.assertEqual(row['operational_mode'], 'down')
        for key in ('administrative_mode', 'admin_state', 'switchport_enabled'):
            self.assertNotIn(key, row)

    def test_no_switchport_enabled_declaration_is_required(self):
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking Native Mode VLAN: 10\n')
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['native_vlan'], 10)
        self.assertIsNone(parsed['rows'][0]['operational_mode'])

    def test_blank_header_only_error_and_unestablished_empty_do_not_succeed(self):
        for text in ('', ' \n', 'Name: Gi1/0/1\n', 'No switchports found\n',
                     'Total switchports: 0\n', '% Invalid input detected\n'):
            with self.subTest(text=text):
                result = parse_switchport(text)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])

    def test_unsupported_enabled_and_admin_labels_are_not_normalized(self):
        parsed = parse_switchport('Name: Gi1/0/1\nSwitchport: Enabled\n'
                                  'Administrative Mode: trunk\nOperational Mode: down\n')
        self.assertEqual(parsed['unparsed_count'], 2)
        row, = parsed['rows']
        self.assertEqual(row['operational_mode'], 'down')
        self.assertNotIn('administrative_mode', row)
        self.assertNotIn('switchport_enabled', row)

    def test_encapsulation_uses_explicit_operational_preference_in_either_order(self):
        for fields in ('Administrative Trunking Encapsulation: isl\n'
                       'Operational Trunking Encapsulation: dot1q\n',
                       'Operational Trunking Encapsulation: dot1q\n'
                       'Administrative Trunking Encapsulation: isl\n'):
            with self.subTest(fields=fields):
                row, = parse_switchport('Name: Gi1/0/1\n' + fields)['rows']
                self.assertEqual((row['encapsulation'], row['encapsulation_source']), ('dot1q', 'operational'))

    def test_administrative_fallback_is_labelled(self):
        row, = parse_switchport('Name: Gi1/0/1\nAdministrative Trunking Encapsulation: negotiate\n')['rows']
        self.assertEqual((row['encapsulation'], row['encapsulation_source']), ('negotiate', 'administrative'))
        self.assertIsNone(row['operational_encapsulation_raw'])

    def test_explicit_unknown_operational_value_never_uses_admin_fallback(self):
        for value in ('???', 'unknown', 'not yet determined', ''):
            with self.subTest(value=value):
                row, = parse_switchport('Name: Gi1/0/1\nAdministrative Trunking Encapsulation: dot1q\n'
                                        f'Operational Trunking Encapsulation: {value}\n')['rows']
                self.assertEqual((row['encapsulation'], row['encapsulation_source']), ('unknown', 'operational'))
                self.assertEqual(row['operational_encapsulation_raw'], value)

    def test_unknown_operational_mode_keeps_opaque_value(self):
        parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: future-private-variant\n')
        self.assertTrue(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['operational_mode'], 'unknown')
        self.assertEqual(parsed['rows'][0]['operational_mode_raw'], 'future-private-variant')

    def test_supported_private_modes_do_not_become_ordinary_trunks(self):
        for raw, expected in (('private-vlan host', 'pvlan-host'),
                              ('private-vlan trunk secondary', 'pvlan-host-trunk'),
                              ('private-vlan promiscuous', 'pvlan-prom'),
                              ('private-vlan trunk promiscuous', 'pvlan-prom-trunk'),
                              ('dot1q-tunnel', 'dot1q-tunnel')):
            with self.subTest(raw=raw):
                parsed = parse_switchport(f'Name: Gi1/0/1\nOperational Mode: {raw}\n')
                self.assertEqual(parsed['rows'][0]['operational_mode'], expected)
                self.assertEqual(parsed['unparsed_count'], 0)

    def test_missing_fields_stay_unknown_and_not_zero(self):
        row, = parse_switchport('Name: Gi1/0/1\nOperational Mode: access\n')['rows']
        for key in ('access_vlan', 'native_vlan', 'voice_vlan', 'encapsulation'):
            self.assertIsNone(row[key])
        self.assertEqual(row['trunk_allowed_vlans'], {
            'state': 'unobserved', 'ids': None, 'raw': [], 'complete': False})

    def test_numeric_vlan_annotations_and_prefixed_voice_are_supported(self):
        parsed = parse_switchport(record(voice='vlan100 (synthetic-voice)'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['voice_vlan'], 100)

    def test_vlan_invalid_ids_or_prefix_suffix_never_become_partial_numbers(self):
        for label, key in (('Access Mode VLAN', 'access_vlan'),
                           ('Trunking Native Mode VLAN', 'native_vlan'), ('Voice VLAN', 'voice_vlan')):
            for value in ('0', '4095', '999999999999999999999999', '-1', '10junk', '10 20',
                          '10 (a) extra', '10 (unterminated', 'none', 'abc10'):
                with self.subTest(label=label, value=value):
                    parsed = parse_switchport(f'Name: Gi1/0/1\n{label}: {value}\n')
                    self.assertTrue(parsed['recognized'])
                    self.assertIsNone(parsed['rows'][0][key])
                    self.assertGreater(parsed['unparsed_count'], 0)

    def test_access_and_native_do_not_accept_voice_prefix(self):
        for label, key in (('Access Mode VLAN', 'access_vlan'), ('Trunking Native Mode VLAN', 'native_vlan')):
            parsed = parse_switchport(f'Name: Gi1/0/1\n{label}: vlan10\n')
            self.assertIsNone(parsed['rows'][0][key])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_all_none_and_unobserved_have_distinct_states(self):
        for value, state, ids in (('ALL', 'all', None), ('none', 'none', [])):
            with self.subTest(value=value):
                parsed = parse_switchport(f'Name: Gi1/0/1\nTrunking VLANs Enabled: {value}\n')
                self.assertEqual(parsed['unparsed_count'], 0)
                trunk = parsed['rows'][0]['trunk_allowed_vlans']
                self.assertEqual((trunk['state'], trunk['ids'], trunk['complete']), (state, ids, True))

    def test_wraps_ranges_overlaps_and_unsorted_ids_form_one_complete_set(self):
        text = ('Name: Gi1/0/1\nTrunking VLANs Enabled: 30,1-3,\n'
                '  3-5,10\n  2,20-21\nVoice VLAN: 100\n')
        parsed = parse_switchport(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['ids'], [1, 2, 3, 4, 5, 10, 20, 21, 30])
        self.assertEqual(parsed['rows'][0]['source_span'], {'start_line': 1, 'end_line': 5})

    def test_invalid_trunk_tokens_ranges_and_keywords_do_not_return_prefix_sets(self):
        for value in ('', '0', '4095', '1-999999999999999', '22-20', '1,,20', ',10',
                      '10,', '1,20,bad', 'all,20', 'none,20', '1–20', '1 to 20', '١,٢٠',
                      '1-2-3', '-10', '1 20', '1,20 truncated'):
            with self.subTest(value=value):
                parsed = parse_switchport(f'Name: Gi1/0/1\nTrunking VLANs Enabled: {value}\n')
                self.assertTrue(parsed['recognized'])
                self.assertGreater(parsed['unparsed_count'], 0)
                self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['state'], 'unknown')
                self.assertIsNone(parsed['rows'][0]['trunk_allowed_vlans']['ids'])
                self.assertFalse(parsed['rows'][0]['trunk_allowed_vlans']['complete'])

    def test_malformed_continuation_invalidates_whole_list(self):
        for continuation in ('20,bad', '  ???', 'partial output', '20,30 trailing'):
            with self.subTest(continuation=continuation):
                parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1,10\n'
                                          + continuation + '\nVoice VLAN: 100\n')
                row, = parsed['rows']
                self.assertIsNone(row['trunk_allowed_vlans']['ids'])
                self.assertFalse(row['trunk_allowed_vlans']['complete'])
                self.assertEqual(row['voice_vlan'], 100)
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_keyword_cannot_be_extended_by_numeric_continuation(self):
        for keyword in ('all', 'none'):
            parsed = parse_switchport(f'Name: Gi1/0/1\nTrunking VLANs Enabled: {keyword}\n  20\n')
            self.assertFalse(parsed['rows'][0]['trunk_allowed_vlans']['complete'])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_dangling_comma_before_blank_new_field_or_header_is_unknown(self):
        for suffix in ('\n', 'Voice VLAN: 100\n', 'Name: Gi1/0/2\nOperational Mode: down\n'):
            parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1,10,\n' + suffix)
            self.assertIsNone(parsed['rows'][0]['trunk_allowed_vlans']['ids'])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_numerical_line_after_other_field_is_not_a_trunk_continuation(self):
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1,10\n'
                                  'Voice VLAN: 100\n  20,30\n')
        self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['ids'], [1, 10])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_repeated_conflicting_fields_stay_unknown_even_after_third_value(self):
        parsed = parse_switchport('Name: Gi1/0/1\nAccess Mode VLAN: 10\nAccess Mode VLAN: 20\n'
                                  'Access Mode VLAN: 10\nOperational Mode: access\n')
        row, = parsed['rows']
        self.assertIsNone(row['access_vlan'])
        self.assertIn('access_vlan', row['conflicting_fields'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_invalid_repeated_field_cannot_leave_earlier_value_authoritative(self):
        parsed = parse_switchport('Name: Gi1/0/1\nAccess Mode VLAN: 10\nAccess Mode VLAN: bad\n')
        self.assertIsNone(parsed['rows'][0]['access_vlan'])
        self.assertIn('access_vlan', parsed['rows'][0]['conflicting_fields'])

    def test_repeated_identical_fields_are_consistent(self):
        parsed = parse_switchport('Name: Gi1/0/1\nAccess Mode VLAN: 10\nAccess Mode VLAN: 10 (name)\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['access_vlan'], 10)

    def test_conflicting_trunk_declarations_never_keep_either_complete_list(self):
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1,10\n'
                                  'Trunking VLANs Enabled: 1,20\n')
        row, = parsed['rows']
        self.assertIsNone(row['trunk_allowed_vlans']['ids'])
        self.assertFalse(row['trunk_allowed_vlans']['complete'])
        self.assertIn('trunk_allowed_vlans', row['conflicting_fields'])

    def test_equivalent_all_and_full_range_are_consistent(self):
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: ALL\n'
                                  'Trunking VLANs Enabled: 1-4094\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['state'], 'all')
        self.assertIsNone(parsed['rows'][0]['trunk_allowed_vlans']['ids'])

    def test_encapsulation_conflict_does_not_restore_administrative_fallback(self):
        parsed = parse_switchport('Name: Gi1/0/1\nAdministrative Trunking Encapsulation: isl\n'
                                  'Operational Trunking Encapsulation: dot1q\n'
                                  'Operational Trunking Encapsulation: native\n')
        row, = parsed['rows']
        self.assertEqual((row['encapsulation'], row['encapsulation_source']), ('unknown', 'operational'))
        self.assertIn('operational_encapsulation', row['conflicting_fields'])

    def test_malformed_name_boundary_never_borrows_following_fields(self):
        for header in ('Name missing colon', 'Name:', 'Nam', 'Namex: Gi1/0/2',
                       'Name: Gi1/0/2 extra', 'Name: ???', 'Name: ' + 'X' * 129 + '1'):
            with self.subTest(header=header):
                parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: access\n'
                                          + header + '\nAccess Mode VLAN: 20\n'
                                          'Name: Gi1/0/3\nOperational Mode: down\n')
                self.assertEqual([r['interface'] for r in parsed['rows']],
                                 ['GigabitEthernet1/0/1', 'GigabitEthernet1/0/3'])
                self.assertIsNone(parsed['rows'][0]['access_vlan'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_separate_records_have_separate_unknowns_and_spans(self):
        parsed = parse_switchport('\nName: Gi1/0/1\nAccess Mode VLAN: 10\n\n'
                                  'Name: Gi1/0/2\nOperational Mode: down\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        first, second = parsed['rows']
        self.assertIsNone(second['access_vlan'])
        self.assertEqual(first['source_span'], {'start_line': 2, 'end_line': 3})
        self.assertEqual(second['source_span'], {'start_line': 5, 'end_line': 6})

    def test_fields_outside_record_are_diagnostics(self):
        parsed = parse_switchport('Access Mode VLAN: 10\nOperational Mode: down\n')
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(parsed['unparsed_count'], 2)

    def test_canonical_alias_conflicts_keep_both_observations(self):
        parsed = parse_switchport('Name: Gi1/0/1\nAccess Mode VLAN: 10\n'
                                  'Name: GigabitEthernet1/0/1\nAccess Mode VLAN: 20\n')
        self.assertEqual([r['access_vlan'] for r in parsed['rows']], [10, 20])
        self.assertEqual(parsed['unparsed_count'], 1)
        self.assertTrue(all('access_vlan' in row['conflicting_fields'] for row in parsed['rows']))

    def test_unknown_values_do_not_invent_conflict_with_known_observation(self):
        parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: ???\n'
                                  'Name: Gi1/0/1\nOperational Mode: access\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual([r['conflicting_fields'] for r in parsed['rows']], [[], []])

    def test_unlabelled_barrier_prevents_orphan_assignment(self):
        parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: access\n'
                                  'unsupported output boundary\nAccess Mode VLAN: 20\n')
        self.assertIsNone(parsed['rows'][0]['access_vlan'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_nonprinting_character_cannot_inject_a_field(self):
        for value in ('\x00', '\x85', '\r'):
            parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: access\n'
                                      + value + 'Access Mode VLAN: 20\n')
            self.assertIsNone(parsed['rows'][0]['access_vlan'])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_crlf_and_label_case_are_supported(self):
        parsed = parse_switchport(' name : gi1/0/1\r\n operational MODE : STATIC ACCESS\r\n'
                                  ' TRUNKING VLANS ENABLED : 1, 10 - 12\r\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['ids'], [1, 10, 11, 12])

    def test_diagnostics_and_values_are_bounded(self):
        parsed = parse_switchport('Name: Gi1/0/1\nOperational Mode: ' + 'x' * 2000 + '\n' +
                                  ('Unmodeled Field: ' + 'x' * 1000 + '\n') * 200)
        self.assertGreater(parsed['unparsed_count'], 100)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in parsed['unparsed_lines']))
        self.assertLessEqual(len(parsed['rows'][0]['operational_mode_raw']), 512)

    def test_oversized_line_fences_orphans_and_invalidates_pending_list(self):
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 10\n'
                                  + '1' * 4097 + '\nVoice VLAN: 100\n')
        self.assertFalse(parsed['rows'][0]['trunk_allowed_vlans']['complete'])
        self.assertIsNone(parsed['rows'][0]['voice_vlan'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_trunk_continuation_limits_do_not_return_partial_sets(self):
        for continuation in ('  10\n' * 65, ('  ' + ','.join(['10'] * 1000) + '\n') * 6):
            parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1\n' + continuation)
            trunk = parsed['rows'][0]['trunk_allowed_vlans']
            self.assertFalse(trunk['complete'])
            self.assertIsNone(trunk['ids'])
            self.assertLessEqual(len(trunk['raw']), 64)
            self.assertLessEqual(sum(map(len, trunk['raw'])), 16384)

    def test_line_and_input_limits_preserve_partial_status(self):
        text = 'Name: Gi1/0/1\nTrunking VLANs Enabled: 10\n  20\nVoice VLAN: 100\n'
        with patch('atlas_collector.switchport._MAX_LINES', 2):
            parsed = parse_switchport(text)
            self.assertFalse(parsed['rows'][0]['trunk_allowed_vlans']['complete'])
            self.assertGreater(parsed['unparsed_count'], 0)
        with patch('atlas_collector.switchport._MAX_INPUT', 50):
            parsed = parse_switchport(text)
            self.assertGreater(parsed['unparsed_count'], 0)
            self.assertTrue(all(not r['trunk_allowed_vlans']['complete'] for r in parsed['rows']))

    def test_record_and_explicit_expansion_limits_are_visible(self):
        with patch('atlas_collector.switchport._MAX_RECORDS', 1):
            parsed = parse_switchport(record('Gi1/0/1') + record('Gi1/0/2'))
            self.assertEqual(len(parsed['rows']), 1)
            self.assertGreater(parsed['unparsed_count'], 0)
        with patch('atlas_collector.switchport._MAX_EXPANDED_IDS', 3):
            parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: 1-10\n')
            self.assertFalse(parsed['rows'][0]['trunk_allowed_vlans']['complete'])
            self.assertIsNone(parsed['rows'][0]['trunk_allowed_vlans']['ids'])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_many_all_records_remain_compact_and_complete(self):
        text = ''.join(f'Name: Gi1/0/{i}\nTrunking VLANs Enabled: ALL\n' for i in range(1, 501))
        parsed = parse_switchport(text)
        self.assertEqual(len(parsed['rows']), 500)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertTrue(all(r['trunk_allowed_vlans']['state'] == 'all' and
                            r['trunk_allowed_vlans']['ids'] is None and
                            r['trunk_allowed_vlans']['complete'] for r in parsed['rows']))
        self.assertLess(len(json.dumps(parsed)), 500_000)

    def test_redundant_ranges_are_merged_before_bounded_expansion(self):
        repeated = ','.join(['1-4094'] * 400)
        parsed = parse_switchport('Name: Gi1/0/1\nTrunking VLANs Enabled: ' + repeated + '\n'
                                  + ('  ' + repeated + '\n') * 4)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['trunk_allowed_vlans']['ids'], list(range(1, 4095)))


if __name__ == '__main__':
    unittest.main()
