"""Original synthetic VLAN transcripts and parser boundary contracts."""
from __future__ import annotations

import unittest

from atlas_collector.vlans import parse_vlans


def header(id_width=5, name_width=33, status_width=10, *, ports=True, indent=''):
    return (indent + f'{"VLAN":<{id_width}}{"Name":<{name_width}}' +
            (f'{"Status":<{status_width}}Ports' if ports else 'Status') + '\n')


def row(vlan_id=10, name='USERS', status='active', tail='Gi1/0/1, Gi1/0/2',
        id_width=5, name_width=33, status_width=10, *, indent=''):
    return (indent + f'{vlan_id!s:<{id_width}}{name:<{name_width}}'
            f'{status:<{status_width}}{tail}\n')


class VlanParserTests(unittest.TestCase):
    def test_active_vlan_preserves_fields_and_one_based_span(self):
        parsed = parse_vlans(header() + row())
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'], [{
            'vlan_id': 10, 'name': 'USERS', 'status': 'active',
            'status_normalized': 'active',
            'source_span': {'start_line': 2, 'end_line': 2}}])

    def test_all_supported_inactive_statuses_are_observations(self):
        for status in ('suspended', 'act/lshut', 'sus/lshut', 'act/ishut',
                       'sus/ishut', 'act/unsup', 'sus/unsup'):
            with self.subTest(status=status):
                parsed = parse_vlans(header() + row(name='ACTIVE_NAME', status=status))
                self.assertEqual(parsed['unparsed_count'], 0)
                self.assertEqual(parsed['rows'][0]['status_normalized'], 'inactive')
                self.assertEqual(parsed['rows'][0]['status'], status)

    def test_unknown_status_is_preserved_with_diagnostic(self):
        for status in ('act/future', 'activating', 'SUS/NEW', 'unknown'):
            with self.subTest(status=status):
                parsed = parse_vlans(header(status_width=20) + row(status=status, status_width=20))
                self.assertTrue(parsed['recognized'])
                self.assertEqual(parsed['rows'][0]['status'], status)
                self.assertEqual(parsed['rows'][0]['status_normalized'], 'unknown')
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_status_overrunning_ports_column_is_never_clipped(self):
        status = 'act/futurelong'
        parsed = parse_vlans(header() + row(status=status, tail=' Gi1/0/1'))
        self.assertEqual(parsed['rows'][0]['status'], status)
        self.assertEqual(parsed['rows'][0]['status_normalized'], 'unknown')
        self.assertEqual(parsed['unparsed_count'], 1)
        oversized = parse_vlans(header() + row(status='act/' + 'x' * 64, tail=' Gi1/0/1'))
        self.assertFalse(oversized['recognized'])
        self.assertGreater(oversized['unparsed_count'], 0)

    def test_status_case_is_preserved_but_normalized_case_insensitively(self):
        parsed = parse_vlans(header().lower() + row(status='ACTIVE'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['status'], 'ACTIVE')
        self.assertEqual(parsed['rows'][0]['status_normalized'], 'active')

    def test_column_widths_and_indentation_follow_the_header(self):
        text = (header(8, 18, 12, indent='  ') +
                row(20, 'Voice Services', 'suspended', 'Te2/1', 8, 18, 12, indent='  '))
        parsed = parse_vlans(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['vlan_id'], 20)
        self.assertEqual(parsed['rows'][0]['name'], 'Voice Services')

    def test_explicit_blank_name_remains_unknown(self):
        parsed = parse_vlans(header() + row(name=''))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertIsNone(parsed['rows'][0]['name'])

    def test_header_without_ports_still_has_the_three_supported_columns(self):
        parsed = parse_vlans(header(ports=False) + row(tail=''))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['name'], 'USERS')

    def test_separator_is_accepted_only_after_header(self):
        separator = '---- --------------------------------- --------- --------------------\n'
        parsed = parse_vlans(header() + separator + row())
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['source_span']['start_line'], 3)
        interrupted = parse_vlans(header() + row() + separator + row(20))
        self.assertEqual([r['vlan_id'] for r in interrupted['rows']], [10])
        self.assertGreater(interrupted['unparsed_count'], 0)

    def test_wrapped_name_is_joined_without_invented_whitespace(self):
        first = 'SYNTHETIC_NAME_THAT_IS_33_CHARS_X'
        self.assertEqual(len(first), 33)
        text = (header() + row(name=first) +
                ' ' * 5 + f'{"_CONTINUED":<33}' + ' ' * 10 + 'Gi1/0/3\n')
        parsed = parse_vlans(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['name'], first + '_CONTINUED')
        self.assertEqual(parsed['rows'][0]['source_span'], {'start_line': 2, 'end_line': 3})

    def test_name_continuation_requires_filled_previous_name_column(self):
        text = header() + row(name='SHORT') + ' ' * 5 + 'UNRELATED\n'
        parsed = parse_vlans(text)
        self.assertEqual(parsed['rows'][0]['name'], 'SHORT')
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_blank_line_fences_name_continuation(self):
        first = 'N' * 33
        parsed = parse_vlans(header() + row(name=first) + '\n' + ' ' * 5 + 'SUFFIX\n')
        self.assertEqual(parsed['rows'][0]['name'], first)
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_split_name_status_is_an_adjacent_record(self):
        text = (header() + '10 SYNTHETIC_LONG_NAME_BEYOND_THE_USUAL_COLUMN\n' +
                '     suspended Gi1/0/1\n' + row(20, 'NEXT'))
        parsed = parse_vlans(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual([r['vlan_id'] for r in parsed['rows']], [10, 20])
        self.assertEqual(parsed['rows'][0]['name'], 'SYNTHETIC_LONG_NAME_BEYOND_THE_USUAL_COLUMN')
        self.assertEqual(parsed['rows'][0]['status_normalized'], 'inactive')
        self.assertEqual(parsed['rows'][0]['source_span'], {'start_line': 2, 'end_line': 3})

    def test_split_name_cannot_borrow_status_from_another_row(self):
        parsed = parse_vlans(header() + '10 INCOMPLETE\n' + row(20, 'COMPLETE'))
        self.assertEqual([r['vlan_id'] for r in parsed['rows']], [20])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_blank_or_unrelated_line_breaks_split_record(self):
        for barrier in ('\n', 'unrelated text\n', 'VLAN Type SAID MTU\n'):
            with self.subTest(barrier=barrier):
                parsed = parse_vlans(header() + '10 INCOMPLETE\n' + barrier +
                                     '     active Gi1/0/1\n')
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_pending_name_at_eof_is_not_a_vlan_observation(self):
        parsed = parse_vlans(header() + '10 INCOMPLETE\n')
        self.assertFalse(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_port_tail_and_wrapped_tail_do_not_claim_membership(self):
        text = header() + row(tail='Gi1/0/1, Gi1/0/2,') + ' ' * 48 + 'Gi1/0/3\n'
        parsed = parse_vlans(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['name'], 'USERS')
        self.assertNotIn('ports', parsed['rows'][0])
        self.assertNotIn('ports_complete', parsed['rows'][0])
        self.assertEqual(parsed['rows'][0]['source_span']['end_line'], 3)

    def test_unparsed_port_tail_does_not_change_vlan_status(self):
        parsed = parse_vlans(header() + row(tail='partial or future tail ...'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['status_normalized'], 'active')
        self.assertEqual(set(parsed['rows'][0]),
                         {'vlan_id', 'name', 'status', 'status_normalized', 'source_span'})

    def test_auxiliary_headings_fence_numeric_rows_until_a_new_header(self):
        for heading in ('VLAN Type SAID MTU Parent RingNo BridgeNo Stp BrdgMode',
                        'Remote SPAN VLANs', 'Primary Secondary Type Ports',
                        '  VLAN ID Description'):
            with self.subTest(heading=heading):
                parsed = parse_vlans(header() + row(10) + heading + '\n' + row(20) +
                                     header() + row(30, 'RECOVERED'))
                self.assertEqual([r['vlan_id'] for r in parsed['rows']], [10, 30])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_auxiliary_heading_cannot_extend_a_full_name_column(self):
        first = 'N' * 33
        parsed = parse_vlans(header() + row(name=first) + ' ' * 5 + 'Primary Secondary\n')
        self.assertEqual(parsed['rows'][0]['name'], first)
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_unrelated_line_fences_table_even_when_next_row_looks_valid(self):
        parsed = parse_vlans(header() + row(10) + 'future table heading\n' + row(20))
        self.assertEqual([r['vlan_id'] for r in parsed['rows']], [10])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_malformed_numeric_row_does_not_drop_valid_siblings(self):
        parsed = parse_vlans(header() + row(10) + '20 broken row with no status\n' + row(30))
        self.assertEqual([r['vlan_id'] for r in parsed['rows']], [10, 30])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_duplicate_and_conflicting_rows_are_retained_and_diagnosed(self):
        parsed = parse_vlans(header() + row(10, 'FIRST') + row(10, 'FIRST') +
                             row(10, 'SECOND', 'suspended'))
        self.assertEqual([r['name'] for r in parsed['rows']], ['FIRST', 'FIRST', 'SECOND'])
        self.assertEqual(parsed['unparsed_count'], 4)
        self.assertTrue(any('Conflicting VLAN name' in s for s in parsed['unparsed_lines']))
        self.assertTrue(any('Conflicting VLAN status' in s for s in parsed['unparsed_lines']))

    def test_unknown_name_is_not_a_conflicting_known_name(self):
        parsed = parse_vlans(header() + row(name='') + row(name='KNOWN'))
        self.assertEqual(parsed['unparsed_count'], 1)
        self.assertIn('Duplicate VLAN ID', parsed['unparsed_lines'][0])

    def test_bounded_vlan_ids_never_treat_4095_as_a_usable_row(self):
        for vlan_id in (0, 4095, 9999, -1, '9' * 5000):
            with self.subTest(vlan_id=str(vlan_id)[:10]):
                parsed = parse_vlans(header() + row(vlan_id))
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual([r['vlan_id'] for r in parse_vlans(header() + row(1) + row(4094))['rows']],
                         [1, 4094])

    def test_header_only_blank_error_and_unknown_text_do_not_succeed(self):
        for text in ('', ' \n', header(), header() + '---- ----- ------\n',
                     'No VLANs found\n', '% Invalid input detected\n', row(),
                     header() + 'unexpected\n'):
            with self.subTest(text=text):
                parsed = parse_vlans(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])

    def test_diagnostic_storage_is_bounded_but_count_is_complete(self):
        parsed = parse_vlans('\n'.join('unexpected ' + 'X' * 800 for _ in range(150)))
        self.assertEqual(parsed['unparsed_count'], 150)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(item) <= 512 for item in parsed['unparsed_lines']))

    def test_control_characters_and_oversized_columns_are_diagnosed(self):
        for text in (header() + row(name='BAD\x00NAME'),
                     header(5, 257) + row(name_width=257),
                     header().replace('VLAN ', 'VLAN\t')):
            with self.subTest(text=text[:80]):
                parsed = parse_vlans(text)
                self.assertFalse(parsed['recognized'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_name_overflow_never_emits_a_truncated_name_as_complete(self):
        text = header(name_width=128) + row(name='A' * 128, name_width=128)
        text += ' ' * 5 + 'B' * 128 + '\n' + ' ' * 5 + 'C' * 128 + '\n'
        parsed = parse_vlans(text)
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_overall_character_limit_rejects_whole_input(self):
        parsed = parse_vlans(header() + row() + ' ' * 2_000_000)
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(parsed['unparsed_count'], 1)
        self.assertIn('entire input omitted', parsed['unparsed_lines'][0])

    def test_discarded_continuation_does_not_emit_only_name_prefix(self):
        for continuation in ('S' * 5000, 'BAD\x00SUFFIX'):
            with self.subTest(continuation=continuation[:20]):
                parsed = parse_vlans(header() + row(name='N' * 33) +
                                     ' ' * 5 + continuation + '\n' + header() + row(20, 'VALID'))
                self.assertEqual([r['vlan_id'] for r in parsed['rows']], [20])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_overall_line_limit_rejects_whole_input(self):
        parsed = parse_vlans(header() + row() + '\n' * 50_000)
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(parsed['unparsed_count'], 1)
        self.assertIn('50000 lines', parsed['unparsed_lines'][0])

    def test_record_limit_stops_after_complete_wrapped_name(self):
        text = header() + ''.join(row(1 + i % 4094) for i in range(4095))
        text += row(4094, 'N' * 33) + ' ' * 5 + 'SUFFIX\n' + row(20, 'OMITTED')
        parsed = parse_vlans(text)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(len(parsed['rows']), 4096)
        self.assertEqual(parsed['rows'][-1]['name'], 'N' * 33 + 'SUFFIX')
        self.assertTrue(any('record limit 4096' in line for line in parsed['unparsed_lines']))


if __name__ == '__main__':
    unittest.main()
