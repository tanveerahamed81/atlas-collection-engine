"""Behavioral inventory contracts using authored, synthetic transcripts only."""
from __future__ import annotations

import unittest

from atlas_collector.inventory import parse_inventory


def record(name='Switch 1', description='Synthetic chassis', product='SYNTH-48',
           version='V01', serial='SYNTH0001', *, split_serial=False):
    header = f'NAME: "{name}", DESCR: "{description}"\n'
    parts = f'PID: {product}, VID: {version}'
    return header + parts + ('\n' if split_serial else ', ') + f'SN: {serial}\n'


class InventoryParserTests(unittest.TestCase):
    def test_complete_record_preserves_observed_fields_and_span(self):
        parsed = parse_inventory(record())
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'], [{
            'name': 'Switch 1', 'description': 'Synthetic chassis',
            'product_id': 'SYNTH-48', 'version_id': 'V01',
            'serial_number': 'SYNTH0001', 'chassis_id': 1,
            'source_span': {'start_line': 1, 'end_line': 2}}])

    def test_split_serial_record_is_complete_only_after_serial_label(self):
        parsed = parse_inventory(record(split_serial=True))
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['serial_number'], 'SYNTH0001')
        self.assertEqual(parsed['rows'][0]['source_span'], {'start_line': 1, 'end_line': 3})

    def test_blank_serial_is_unknown_and_does_not_erase_component(self):
        for split in (False, True):
            with self.subTest(split=split):
                parsed = parse_inventory(record(serial='', split_serial=split))
                self.assertTrue(parsed['recognized'])
                self.assertEqual(parsed['unparsed_count'], 0)
                self.assertIsNone(parsed['rows'][0]['serial_number'])

    def test_explicit_blank_optional_values_remain_unknown(self):
        parsed = parse_inventory(record(description='', product='', version='', serial=''))
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        for key in ('description', 'product_id', 'version_id', 'serial_number'):
            self.assertIsNone(row[key])

    def test_header_quotes_case_and_comma_free_separators(self):
        parsed = parse_inventory('name: module/1 descr: Synthetic module\n'
                                 'pid: SYNTH/1+=.2 vid: V1.2-3/4 sn: SYNTH-123\n')
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['name'], 'module/1')
        self.assertEqual(row['product_id'], 'SYNTH/1+=.2')
        self.assertEqual(row['version_id'], 'V1.2-3/4')
        self.assertIsNone(row['chassis_id'])

    def test_quoted_description_can_contain_commas(self):
        parsed = parse_inventory(record(description='Synthetic module, port group 1'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['description'], 'Synthetic module, port group 1')

    def test_repeated_unquoted_header_labels_are_ambiguous(self):
        for header in ('NAME: module DESCR: first DESCR: second',
                       'NAME: first NAME: second DESCR: Synthetic',
                       'NAME: first PID: SECOND DESCR: Synthetic',
                       'NAME: first DESCR: Synthetic PID: OTHER VID: V2 SN: OTHER'):
            with self.subTest(header=header):
                parsed = parse_inventory(header + '\nPID: P1 VID: V1 SN: SYNTH1\n' + record('valid'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_quoted_description_can_contain_literal_header_labels(self):
        parsed = parse_inventory(record(description='Label NAME: module and DESCR: synthetic'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['description'],
                         'Label NAME: module and DESCR: synthetic')

    def test_quoted_name_can_contain_literal_field_labels(self):
        parsed = parse_inventory(record(name='Label NAME: module and PID: SYNTH'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['name'], 'Label NAME: module and PID: SYNTH')

    def test_whitespace_is_trimmed_without_rewriting_component_name(self):
        parsed = parse_inventory(' NAME: "  GigabitEthernet1/0/1.10  ", DESCR: " optics "\n'
                                 ' PID: SYNTH-OPTIC  , VID: V01  , SN: SYNTH0002  \n')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['name'], 'GigabitEthernet1/0/1.10')
        self.assertEqual(parsed['rows'][0]['serial_number'], 'SYNTH0002')

    def test_interface_like_names_and_repeated_observations_are_not_collapsed(self):
        parsed = parse_inventory(record('Gi1/0/1.10') + record('Gi1/0/1.20') + record('Gi1/0/1.10'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual([row['name'] for row in parsed['rows']],
                         ['Gi1/0/1.10', 'Gi1/0/1.20', 'Gi1/0/1.10'])

    def test_conflicting_known_part_values_for_same_identity_are_retained_with_diagnostics(self):
        parsed = parse_inventory(record('module', product='SYNTH-A', version='V01') +
                                 record('module', product='SYNTH-B', version='V02'))
        self.assertTrue(parsed['recognized'])
        self.assertEqual([row['product_id'] for row in parsed['rows']], ['SYNTH-A', 'SYNTH-B'])
        self.assertEqual(parsed['unparsed_count'], 2)

    def test_unknown_part_values_or_different_names_do_not_establish_conflict(self):
        parsed = parse_inventory(record('module', product='', version='') +
                                 record('module', product='SYNTH-A', version='V01') +
                                 record('different-module', product='SYNTH-B', version='V02'))
        self.assertEqual(len(parsed['rows']), 3)
        self.assertEqual(parsed['unparsed_count'], 0)

    def test_source_spans_are_separate_and_one_based(self):
        text = '\n' + record('first') + '\n' + record('second', split_serial=True)
        parsed = parse_inventory(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual([row['source_span'] for row in parsed['rows']],
                         [{'start_line': 2, 'end_line': 3}, {'start_line': 5, 'end_line': 7}])

    def test_chassis_index_uses_explicit_labels_and_keeps_all_digits(self):
        for name, description, expected in (
                ('Switch12 System', 'Synthetic chassis', 12),
                ('Switch 0 chassis', 'Synthetic chassis', 0),
                ('component', 'Chassis 12 Synthetic Chassis System', 12),
                ('Switch 12', 'Chassis 12 Synthetic Chassis System', 12),
                ('Switch module 12', 'Synthetic chassis', None)):
            with self.subTest(name=name, description=description):
                parsed = parse_inventory(record(name, description))
                self.assertEqual(parsed['unparsed_count'], 0)
                self.assertEqual(parsed['rows'][0]['chassis_id'], expected)

    def test_conflicting_chassis_labels_leave_index_unknown_and_mark_partial(self):
        parsed = parse_inventory(record('Switch 1', 'Chassis 2 Synthetic Chassis System'))
        self.assertTrue(parsed['recognized'])
        self.assertIsNone(parsed['rows'][0]['chassis_id'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_huge_chassis_index_never_raises_or_becomes_a_number(self):
        parsed = parse_inventory(record('Switch ' + '9' * 100))
        self.assertTrue(parsed['recognized'])
        self.assertIsNone(parsed['rows'][0]['chassis_id'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_blank_unknown_error_and_unestablished_empty_text_never_succeed(self):
        for text in ('', ' \n', 'No inventory available\n', 'Total inventory entries: 0\n',
                     '% Invalid input detected at marker\n', 'unexpected platform output\n'):
            with self.subTest(text=text):
                parsed = parse_inventory(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])

    def test_each_required_label_and_nonblank_name_must_exist(self):
        for text in ('NAME: "first", DESCR: "Synthetic"\n',
                     'NAME: "first"\nPID: SYNTH, VID: V1, SN: SYNTH1\n',
                     'NAME: "", DESCR: "Synthetic"\nPID: SYNTH, VID: V1, SN: SYNTH1\n',
                     'NAME: "first", DESCR: "Synthetic"\nPID: SYNTH, VID: V1\n',
                     'NAME: "first", DESCR: "Synthetic"\nSN: SYNTH1\n',
                     'NAME: "first", DESCR: "Synthetic"\nPID: SYNTH, SN: SYNTH1\n',
                     'PID: SYNTH, VID: V1, SN: SYNTH1\n'):
            with self.subTest(text=text):
                parsed = parse_inventory(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_next_header_never_reuses_an_earlier_record_fields(self):
        parsed = parse_inventory(record('complete') + 'NAME: "incomplete", DESCR: "Synthetic"\n')
        self.assertEqual([row['name'] for row in parsed['rows']], ['complete'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_split_record_cannot_borrow_serial_from_next_header(self):
        parsed = parse_inventory('NAME: "incomplete", DESCR: "Synthetic"\n'
                                 'PID: SYNTH-A, VID: V1\n' +
                                 record('complete', product='SYNTH-B', serial='SYNTH-B-1'))
        self.assertEqual([row['name'] for row in parsed['rows']], ['complete'])
        self.assertEqual(parsed['rows'][0]['product_id'], 'SYNTH-B')
        self.assertEqual(parsed['rows'][0]['serial_number'], 'SYNTH-B-1')
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_malformed_header_fences_following_fields_from_previous_record(self):
        for header in ('NAME missing colon', 'NAME: "unterminated, DESCR: "Synthetic"',
                       'NAM', 'Namex: "unsupported", DESCR: "Synthetic"'):
            with self.subTest(header=header):
                parsed = parse_inventory(record('complete') + header + '\n'
                                         'PID: SYNTH-B, VID: V1, SN: SYNTH-B-1\n' +
                                         record('second'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['complete', 'second'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_unknown_line_cannot_bridge_header_to_later_part_fields(self):
        parsed = parse_inventory('NAME: "incomplete", DESCR: "Synthetic"\n'
                                 'unrecognized block\nPID: SYNTH, VID: V1, SN: SYNTH1\n' +
                                 record('complete'))
        self.assertEqual([row['name'] for row in parsed['rows']], ['complete'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_malformed_part_field_invalidates_active_record(self):
        for field in ('PID: bad product spaces, VID: V1, SN: SYNTH1',
                      'PID: SYNTH, VID: V1, SN: SYNTH1, PID: OTHER',
                      'PID: SYNTH, VID: V1, SN: "quoted"',
                      'SN missing colon'):
            with self.subTest(field=field):
                parsed = parse_inventory(record('invalid') + field + '\n' + record('valid'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_serial_does_not_absorb_quoted_or_additional_fields(self):
        for serial in ('"quoted"', 'SYNTH1, PID: OTHER', 'SYNTH1 VID: V02',
                       'SYNTH1 SN: OTHER', 'SYNTH1 NAME: second DESCR: other',
                       'SYNTH1 DESCR: other'):
            with self.subTest(serial=serial):
                parsed = parse_inventory(record('invalid', serial=serial) + record('valid'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_opaque_serial_text_is_preserved_without_inventing_a_token_grammar(self):
        parsed = parse_inventory(record(serial='Synthetic component serial 001'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['serial_number'], 'Synthetic component serial 001')

    def test_repeated_same_or_conflicting_fields_do_not_choose_a_winner(self):
        for extra in ('PID: SYNTH-48, VID: V01, SN: SYNTH0001\n',
                      'PID: OTHER, VID: V02, SN: OTHER1\n',
                      'SN: SYNTH0001\n', 'SN: OTHER1\n'):
            with self.subTest(extra=extra):
                parsed = parse_inventory(record('invalid') + extra + record('valid'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_serial_before_parts_cannot_be_reordered_into_a_valid_record(self):
        parsed = parse_inventory('NAME: "invalid", DESCR: "Synthetic"\n'
                                 'SN: SYNTH1\nPID: SYNTH, VID: V1\n')
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_bad_field_lengths_or_controls_drop_only_that_record(self):
        bad_records = [record(name='N' * 513), record(description='D' * 2049),
                       record(product='P' * 257), record(version='V' * 257),
                       record(serial='S' * 257), record(name='bad\x00name'),
                       record(description='bad\x1bdescription'), record(serial='bad\x00serial')]
        for bad in bad_records:
            with self.subTest(bad=bad[:80]):
                parsed = parse_inventory(bad + record('valid'))
                self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_diagnostics_are_bounded_but_total_count_is_preserved(self):
        parsed = parse_inventory(('unknown-' + 'x' * 1000 + '\n') * 137)
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 137)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(value) <= 512 for value in parsed['unparsed_lines']))

    def test_oversized_line_is_a_boundary_without_poisoning_valid_siblings(self):
        parsed = parse_inventory(record('first') + 'NAME: ' + 'x' * 100000 + '\n'
                                 'PID: SYNTH-B, VID: V1, SN: SYNTH-B-1\n' + record('second'))
        self.assertEqual([row['name'] for row in parsed['rows']], ['first', 'second'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_oversized_part_field_invalidates_its_active_record(self):
        parsed = parse_inventory(record('invalid') + 'SN: ' + 'x' * 100000 + '\n' +
                                 record('valid'))
        self.assertEqual([row['name'] for row in parsed['rows']], ['valid'])
        self.assertGreater(parsed['unparsed_count'], 0)


if __name__ == '__main__':
    unittest.main()
