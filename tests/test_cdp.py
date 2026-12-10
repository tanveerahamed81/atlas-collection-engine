"""Behavioral tests for the original CDP parser, using authored transcripts.

No vendor parser, original appliance, or network device is executed. Addresses
are documentation examples; all transcript wording is synthetic test data.
"""
from __future__ import annotations

import unittest

from atlas_collector.cdp import neighbors_from_cdp, parse_cdp
from atlas_collector.scope import Scope


def record(name='peer.example.invalid', local='Gi1/0/1', remote='Gi1/0/24', *, body=''):
    return (f'Device ID: {name}\n'
            f'Interface: {local}, Port ID (outgoing port): {remote}\n'
            + body)


class CdpParserTests(unittest.TestCase):
    def test_complete_record_preserves_fields_and_separate_address_roles(self):
        text = ('Device ID: peer.example.invalid\n'
                'Entry address(es):\n'
                '  IP address: 192.0.2.2\n'
                '  IPv6 address: 2001:0db8:0:0:0:0:0:2 (global unicast)\n'
                'Platform: cisco SYNTHETIC-SWITCH, Capabilities: Router Switch\n'
                'Interface: Gi1/0/1, Port ID (outgoing port): Gi1/0/24\n'
                'Holdtime : 120 sec\n'
                'Version :\n'
                'Synthetic switch software, Version 17.12.4\n'
                'advertisement version: 2\n'
                'Duplex: full\n'
                'Management address(es):\n'
                '  IP address: 192.0.2.3\n'
                'Total cdp entries displayed : 1\n')
        parsed = parse_cdp(text)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['device_id'], 'peer.example.invalid')
        self.assertEqual(row['remote_name'], 'peer.example.invalid')
        self.assertEqual(row['local_port'], 'GigabitEthernet1/0/1')
        self.assertEqual(row['remote_port'], 'GigabitEthernet1/0/24')
        self.assertEqual(row['remote_port_raw'], 'Gi1/0/24')
        self.assertEqual(row['entry_addresses'], ['192.0.2.2', '2001:db8::2'])
        self.assertEqual(row['management_addresses'], ['192.0.2.3'])
        self.assertEqual(row['platform'], 'cisco SYNTHETIC-SWITCH')
        self.assertEqual(row['capabilities'], ['router', 'switch'])
        self.assertEqual(row['system_description'], 'Synthetic switch software, Version 17.12.4')
        self.assertEqual(row['source_span'], {'start_line': 1, 'end_line': 13})

    def test_candidate_deduplication_preserves_separate_row_observations(self):
        text = record(body='Entry address(es):\nIP address: 192.0.2.2\n'
                      'IP address: 192.0.2.2\nManagement address(es):\n'
                      'IP address: 192.0.2.2\nIPv6 address: ::ffff:192.0.2.2\n')
        text += record('second.example.invalid', 'Gi1/0/2', body=
                       'Management address(es):\nIP address: 192.0.2.2\n')
        parsed = parse_cdp(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['entry_addresses'], ['192.0.2.2'])
        self.assertEqual(parsed['rows'][0]['management_addresses'], ['192.0.2.2'])
        neighbors = neighbors_from_cdp(parsed)
        self.assertEqual(len(neighbors), 1)
        self.assertEqual(neighbors[0].address, '192.0.2.2')
        self.assertEqual(neighbors[0].protocol, 'cdp')
        self.assertEqual(neighbors[0].command_key, 'cdp')
        self.assertEqual(neighbors[0].remote_name, 'peer.example.invalid')

    def test_multiple_ipv6_observations_are_canonical_and_unique(self):
        parsed = parse_cdp(record(body='Management address(es):\n'
                                 'IPv6 address: 2001:0DB8:0:0:0:0:0:2\n'
                                 'IPv6 address: 2001:db8::2\n'
                                 'IPv6 address: 2001:db8::3 (global)\n'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['management_addresses'], ['2001:db8::2', '2001:db8::3'])

    def test_complete_neighbor_without_address_is_observation_not_candidate(self):
        parsed = parse_cdp(record() + 'Total cdp entries displayed : 1\n')
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(neighbors_from_cdp(parsed), [])

    def test_record_boundary_prevents_address_leakage_from_incomplete_sibling(self):
        text = ('Device ID: incomplete.example.invalid\nEntry address(es):\n'
                'IP address: 192.0.2.77\n' + record(body=
                'Entry address(es):\nIP address: 192.0.2.2\n') +
                'Total cdp entries displayed : 2\n')
        parsed = parse_cdp(text)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual([n.address for n in neighbors_from_cdp(parsed)], ['192.0.2.2'])
        self.assertTrue(any('Incomplete CDP' in d for d in parsed['unparsed_lines']))
        self.assertTrue(any('count mismatch' in d for d in parsed['unparsed_lines']))

    def test_record_boundary_prevents_old_ports_from_completing_next_record(self):
        text = record() + 'Device ID: second.example.invalid\nManagement address(es):\nIP address: 192.0.2.9\n'
        parsed = parse_cdp(text)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual(neighbors_from_cdp(parsed), [])

    def test_orphan_addresses_are_diagnostics_and_cannot_attach_to_later_record(self):
        parsed = parse_cdp('Management address(es):\nIP address: 192.0.2.99\n' + record())
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_version_body_addresses_never_become_discovery_candidates(self):
        text = record(body='Entry address(es):\nIP address: 192.0.2.2\nVersion :\n'
                      'Synthetic descriptive text\nIP address: 192.0.2.99\n'
                      'IPv6 address: 2001:db8::99\n'
                      'advertisement version: 2\nManagement address(es):\nIP address: 192.0.2.3\n')
        parsed = parse_cdp(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual({n.address for n in neighbors_from_cdp(parsed)}, {'192.0.2.2', '192.0.2.3'})
        self.assertIn('192.0.2.99', parsed['rows'][0]['system_description'])

    def test_address_heading_inside_unterminated_version_is_not_reactivated(self):
        parsed = parse_cdp(record(body='Version :\nSynthetic text\n'
                                 'Management address(es):\nIP address: 192.0.2.99\n'))
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_version_body_record_fields_do_not_open_a_forged_neighbor(self):
        parsed = parse_cdp(record(body='Version :\nSynthetic descriptive example:\n'
                                 'Device ID: description-only.example.invalid\n'
                                 'Interface: Gi9/9/9, Port ID (outgoing port): Gi9/9/8\n'
                                 'Entry address(es):\nIP address: 192.0.2.99\n'
                                 'advertisement version: 2\n'
                                 'Management address(es):\nIP address: 192.0.2.2\n'))
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['device_id'], 'peer.example.invalid')
        self.assertEqual(parsed['rows'][0]['local_port'], 'GigabitEthernet1/0/1')
        self.assertEqual([n.address for n in neighbors_from_cdp(parsed)], ['192.0.2.2'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_malformed_record_header_is_a_barrier_against_address_leakage(self):
        for header in ('Device ID missing-colon', 'DeviceID: unsupported-spelling'):
            with self.subTest(header=header):
                parsed = parse_cdp(record() + header + '\n'
                                   'Management address(es):\nIP address: 192.0.2.99\n'
                                   + record('valid-second', body=
                                            'Entry address(es):\nIP address: 192.0.2.2\n'))
                self.assertEqual(len(parsed['rows']), 2)
                self.assertEqual(parsed['rows'][0]['management_addresses'], [])
                self.assertEqual([n.address for n in neighbors_from_cdp(parsed)], ['192.0.2.2'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_malformed_second_interface_cannot_leave_an_accepted_spliced_record(self):
        parsed = parse_cdp(record(body='Interface: Gi9/9/9, malformed outgoing port\n'
                                 'Management address(es):\nIP address: 192.0.2.99\n'))
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_torn_device_header_blocks_later_address_from_previous_neighbor(self):
        parsed = parse_cdp(record() + 'Device\nManagement address(es):\nIP address: 192.0.2.99\n')
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['device_id'], 'peer.example.invalid')
        self.assertEqual(parsed['rows'][0]['management_addresses'], [])
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_misspelled_device_label_blocks_later_address_from_previous_neighbor(self):
        parsed = parse_cdp(record() + 'Device IDx: second.example.invalid\n'
                           'Management address(es):\nIP address: 192.0.2.99\n')
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['management_addresses'], [])
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_torn_interface_label_invalidates_preceding_required_ports(self):
        parsed = parse_cdp(record() + 'InterfaceGi1/0/9, Port ID (outgoing port): Gi1/0/10\n'
                           'Management address(es):\nIP address: 192.0.2.99\n')
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_broken_section_cannot_capture_later_unattributed_address(self):
        parsed = parse_cdp(record(body='Entry address(es):\nUnknown block heading:\n'
                                 'IP address: 192.0.2.99\n'))
        self.assertEqual(neighbors_from_cdp(parsed), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_invalid_address_retains_valid_sibling_but_marks_partial(self):
        parsed = parse_cdp(record(body='Entry address(es):\nIP address: 999.0.2.1\n'
                                 'IP address: 192.0.2.2\n'))
        self.assertTrue(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual([n.address for n in neighbors_from_cdp(parsed)], ['192.0.2.2'])

    def test_address_family_and_zone_mismatch_are_not_accepted(self):
        for line in ('IPv6 address: 192.0.2.2', 'IP address: 2001:db8::2',
                     'IPv6 address: fe80::1%interface', 'IP address: peer.example.invalid'):
            with self.subTest(line=line):
                parsed = parse_cdp(record(body='Management address(es):\n' + line + '\n'))
                self.assertGreater(parsed['unparsed_count'], 0)
                self.assertEqual(neighbors_from_cdp(parsed), [])

    def test_literal_unusable_addresses_remain_subject_to_scope_rejection(self):
        parsed = parse_cdp(record(body='Entry address(es):\nIP address: 0.0.0.0\n'
                                 'IP address: 224.0.0.1\nIPv6 address: fe80::1 (link-local)\n'))
        scope = Scope(('0.0.0.0/0', '::/0'))
        self.assertEqual(len(neighbors_from_cdp(parsed)), 3)
        self.assertTrue(all(scope.decision(n.address) == 'unusable_address'
                            for n in neighbors_from_cdp(parsed)))

    def test_conflicting_interfaces_invalidate_record_instead_of_splicing(self):
        text = record(body='Management address(es):\nIP address: 192.0.2.2\n'
                      'Interface: Gi1/0/2, Port ID (outgoing port): Gi1/0/25\n')
        parsed = parse_cdp(text)
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_conflicting_platform_is_reported_without_overwriting_first(self):
        parsed = parse_cdp(record(body='Platform: model-A, Capabilities: Router\n'
                                 'Platform: model-B, Capabilities: Switch\n'))
        self.assertEqual(parsed['rows'][0]['platform'], 'model-A')
        self.assertEqual(parsed['rows'][0]['capabilities'], ['router'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_missing_identity_local_or_remote_port_never_succeeds(self):
        texts = [record(name=''), record(local=''), record(remote=''),
                 'Device ID: lonely.example.invalid\n',
                 'Interface: Gi1/0/1, Port ID (outgoing port): Gi1/0/2\n']
        for text in texts:
            with self.subTest(text=text):
                parsed = parse_cdp(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_source_spans_stay_with_each_record_without_separator(self):
        parsed = parse_cdp(record('first') + record('second') + 'Total cdp entries displayed : 2\n')
        self.assertEqual([row['source_span'] for row in parsed['rows']],
                         [{'start_line': 1, 'end_line': 2}, {'start_line': 3, 'end_line': 4}])
        self.assertEqual(parsed['unparsed_count'], 0)

    def test_slot_port_form_retains_raw_identifier(self):
        parsed = parse_cdp(record(remote='Slot: 2, Port: 7'))
        self.assertEqual(parsed['rows'][0]['remote_port'], '2:7')
        self.assertEqual(parsed['rows'][0]['remote_port_raw'], 'Slot: 2, Port: 7')
        self.assertEqual(parsed['unparsed_count'], 0)

    def test_blank_separator_only_and_unknown_text_are_not_empty_success(self):
        for text in ('', '\n', '-----------------\n', 'unexpected neighbor output\n',
                     '% CDP is not enabled\n'):
            with self.subTest(text=text):
                parsed = parse_cdp(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])

    def test_explicit_zero_count_is_recognized_only_without_conflicting_evidence(self):
        parsed = parse_cdp('Total cdp entries displayed : 0\n')
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(parsed['unparsed_count'], 0)
        for prefix in ('Device ID: broken\n', 'unrecognized text\n'):
            with self.subTest(prefix=prefix):
                conflict = parse_cdp(prefix + 'Total cdp entries displayed : 0\n')
                self.assertFalse(conflict['recognized'])
                self.assertGreater(conflict['unparsed_count'], 0)

    def test_count_mismatch_and_repeated_footer_remain_partial(self):
        for suffix in ('Total cdp entries displayed : 2\n',
                       'Total cdp entries displayed : 0\n',
                       'Total cdp entries displayed : 1\nTotal cdp entries displayed : 1\n',
                       'Total cdp entries displayed : 1\nTotal cdp entries displayed : 2\n',
                       'Total cdp entries displayed : unknown\n'):
            with self.subTest(suffix=suffix):
                parsed = parse_cdp(record() + suffix)
                self.assertTrue(parsed['recognized'])
                self.assertEqual(len(parsed['rows']), 1)
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_positive_count_without_records_is_unknown(self):
        parsed = parse_cdp('Total cdp entries displayed : 1\n')
        self.assertFalse(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_record_after_footer_cannot_be_clean_success(self):
        parsed = parse_cdp('Total cdp entries displayed : 1\n' + record())
        self.assertTrue(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_candidates_respect_requested_budget_including_zero(self):
        parsed = parse_cdp(record(body='Management address(es):\nIP address: 192.0.2.2\n'
                                 'IP address: 192.0.2.3\nIP address: 192.0.2.4\n'))
        self.assertEqual(neighbors_from_cdp(parsed, limit=0), [])
        self.assertEqual(neighbors_from_cdp(parsed, limit=-1), [])
        self.assertEqual([n.address for n in neighbors_from_cdp(parsed, limit=2)],
                         ['192.0.2.2', '192.0.2.3'])

    def test_large_malformed_count_and_diagnostics_stay_bounded(self):
        parsed = parse_cdp(('x' * 800 + '\n') * 120 +
                           'Total cdp entries displayed : ' + '9' * 5000 + '\n')
        self.assertFalse(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 121)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in parsed['unparsed_lines']))


if __name__ == '__main__':
    unittest.main()
