"""Authored command transcripts and adversarial IOS XE address boundaries."""
from unittest.mock import patch
import unittest

from atlas_collector.ip_interfaces import parse_ip_interfaces


NUMBERED = '''Vlan100 is up, line protocol is up
  Internet address is 198.51.100.17/24
  Secondary address 203.0.113.9 255.255.255.0
  VPN Routing/Forwarding "blue"
  MTU is 1500 bytes
'''


class IpInterfaceParserTests(unittest.TestCase):
    def test_primary_and_secondary_preserve_host_bits_and_separate_network(self):
        parsed = parse_ip_interfaces(NUMBERED)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['interface'], 'Vlan100')
        self.assertEqual(row['addresses'], [
            {'family': 4, 'address': '198.51.100.17', 'prefix_length': 24, 'role': 'primary',
             'network': '198.51.100.0/24', 'source_line': 2},
            {'family': 4, 'address': '203.0.113.9', 'prefix_length': 24, 'role': 'secondary',
             'network': '203.0.113.0/24', 'source_line': 3}])
        self.assertEqual(row['routing_context'], {'state': 'observed', 'name': 'blue', 'source_line': 4})
        self.assertEqual(row['source_span'], {'start_line': 1, 'end_line': 5})
        self.assertEqual(parsed['known_unmodeled_lines'], 1)

    def test_both_address_roles_accept_both_mask_forms(self):
        body = ('Loopback9 is up, line protocol is up\n'
                '  Internet address is 192.0.2.9 255.255.255.255\n'
                '  Secondary address 198.51.100.1/31\n')
        parsed = parse_ip_interfaces(body)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual([(r['address'], r['prefix_length'], r['network']) for r in parsed['rows'][0]['addresses']],
                         [('192.0.2.9', 32, '192.0.2.9/32'), ('198.51.100.1', 31, '198.51.100.0/31')])

    def test_missing_vrf_is_unknown_even_when_tunnel_vrf_observed(self):
        body = ('Tunnel2 is up, line protocol is up\n'
                '  Internet address is 192.0.2.5/30\n'
                '  Tunnel VPN Routing/Forwarding "transport"\n')
        row, = parse_ip_interfaces(body)['rows']
        self.assertTrue(row['complete'])
        self.assertEqual(row['routing_context'], {'state': 'unknown', 'name': None})
        self.assertEqual(row['tunnel_context']['name'], 'transport')
        self.assertEqual(row['tunnel_context']['source_line'], 3)

    def test_ordinary_and_tunnel_contexts_do_not_replace_each_other(self):
        body = NUMBERED + '  Tunnel VPN Routing/Forwarding "transport"\n'
        row, = parse_ip_interfaces(body)['rows']
        self.assertEqual(row['routing_context']['name'], 'blue')
        self.assertEqual(row['tunnel_context']['name'], 'transport')

    def test_unnumbered_address_is_borrowed_and_not_in_numbered_list(self):
        row, = parse_ip_interfaces('Tunnel1 is up, line protocol is up\n'
                                  '  Interface is unnumbered. Using address of Loopback0 (192.0.2.1)\n')['rows']
        self.assertEqual(row['addresses'], [])
        self.assertEqual(row['unnumbered'], {'state': 'observed', 'borrowed_address': '192.0.2.1', 'source_line': 2})

    def test_disabled_interface_remains_an_explicit_observation(self):
        parsed = parse_ip_interfaces('GigabitEthernet1/0/2 is up, line protocol is up\n'
                                     '  Internet protocol processing disabled\n')
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['ip_processing'], 'disabled')
        self.assertEqual(row['ip_processing_source_line'], 2)
        self.assertEqual(row['addresses'], [])

    def test_no_address_line_does_not_imply_disabled_or_no_addresses(self):
        row, = parse_ip_interfaces('Loopback0 is up, line protocol is up\n')['rows']
        self.assertEqual(row['addresses'], [])
        self.assertEqual(row['ip_processing'], 'unobserved')
        self.assertEqual(row['unnumbered']['state'], 'unobserved')

    def test_disabled_or_unnumbered_conflict_withholds_numbered_addresses(self):
        tails = ['  Internet protocol processing disabled\n',
                 '  Interface is unnumbered. Using Loopback1 (192.0.2.1)\n',
                 '  Interface is unnumbered. Using (invalid)\n']
        for tail in tails:
            with self.subTest(tail=tail):
                parsed = parse_ip_interfaces(NUMBERED + tail)
                self.assertGreater(parsed['unparsed_count'], 0)
                row, = parsed['rows']
                self.assertFalse(row['complete'])
                self.assertEqual(row['addresses'], [])
                self.assertIn('addresses', row['conflicting_fields'])

    def test_multiple_primaries_or_repeated_addresses_never_choose_a_winner(self):
        for suffix in ('  Internet address is 192.0.2.1/24\n',
                       '  Internet address is 198.51.100.17/24\n',
                       '  Secondary address 198.51.100.17/24\n'):
            with self.subTest(suffix=suffix):
                parsed = parse_ip_interfaces(NUMBERED + suffix + '  Secondary address 10.0.0.1/8\n')
                row, = parsed['rows']
                self.assertEqual(row['addresses'], [])
                self.assertIn('addresses', row['conflicting_fields'])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_invalid_addresses_masks_prefixes_and_suffixes_stay_partial(self):
        fields = ('256.0.0.1/24', '192.0.2.1/33', '192.0.2.1/024', '192.000.2.1/24',
                  '192.0.2.1 255.0.255.0', '192.0.2.1 0.0.0.255', '192.0.2.1/-1',
                  '2001:db8::1/64', '192.0.2.1/24 tail')
        for field in fields:
            with self.subTest(field=field):
                parsed = parse_ip_interfaces('Vlan1 is up, line protocol is up\n  Internet address is ' + field + '\n')
                self.assertEqual(parsed['rows'][0]['addresses'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_zero_and_host_prefixes_are_observed_without_reachability_claims(self):
        for field, expected in [('198.51.100.1/0', '0.0.0.0/0'),
                                ('198.51.100.1 0.0.0.0', '0.0.0.0/0'),
                                ('198.51.100.1/32', '198.51.100.1/32')]:
            parsed = parse_ip_interfaces('Loopback0 is up, line protocol is up\n  Internet address is ' + field + '\n')
            self.assertEqual(parsed['unparsed_count'], 0)
            self.assertEqual(parsed['rows'][0]['addresses'][0]['network'], expected)

    def test_context_conflict_never_returns_first_or_last_context(self):
        parsed = parse_ip_interfaces(NUMBERED + '  VPN Routing/Forwarding "red"\n  VPN Routing/Forwarding "green"\n')
        row, = parsed['rows']
        self.assertEqual(row['routing_context'], {'state': 'conflicting', 'name': None})
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_duplicate_records_stay_separate_and_flag_both(self):
        parsed = parse_ip_interfaces(NUMBERED + NUMBERED)
        self.assertEqual(len(parsed['rows']), 2)
        for row in parsed['rows']:
            self.assertTrue(row['duplicate_interface'])
            self.assertFalse(row['complete'])

    def test_exact_names_are_not_expanded_or_merged(self):
        parsed = parse_ip_interfaces('Gi1/0/1 is up, line protocol is up\n'
                                     'GigabitEthernet1/0/1 is up, line protocol is up\n')
        self.assertEqual([r['interface'] for r in parsed['rows']], ['Gi1/0/1', 'GigabitEthernet1/0/1'])
        self.assertEqual(parsed['unparsed_count'], 0)

    def test_malformed_boundary_cannot_attach_following_address_to_previous_port(self):
        parsed = parse_ip_interfaces('Vlan1 is up, line protocol is up\n'
                                     'Vlan2 is up, line protocol\n'
                                     '  Internet address is 192.0.2.2/24\n')
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['addresses'], [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_unknown_indented_boundary_fences_later_fields(self):
        parsed = parse_ip_interfaces(NUMBERED + '  Unsupported nested scope\n'
                                     '  Secondary address 192.0.2.2/24\n')
        self.assertEqual(len(parsed['rows'][0]['addresses']), 2)
        self.assertFalse(parsed['rows'][0]['complete'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_lf_spans_and_crlf_spans_match_without_splitline_control_interpretation(self):
        lf = parse_ip_interfaces(NUMBERED)
        self.assertEqual(parse_ip_interfaces(NUMBERED.replace('\n', '\r\n')), lf)
        for control in ('\x0b', '\x1c', '\u2028', '\u200b', '\t'):
            with self.subTest(control=repr(control)):
                parsed = parse_ip_interfaces('Vlan1 is up, line protocol is up\n'
                                             '  Internet' + control + ' address is 192.0.2.1/24\n')
                self.assertEqual(parsed['rows'][0]['addresses'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_helper_addresses_are_known_unmodeled_and_never_local_ownership(self):
        body = ('Vlan1 is up, line protocol is up\n'
                '  Helper address is 192.0.2.50\n'
                '    192.0.2.51\n'
                '  Outgoing access list is FILTER\n'
                '  Inbound access list is not set\n')
        parsed = parse_ip_interfaces(body)
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['known_unmodeled_lines'], 4)
        self.assertEqual(parsed['rows'][0]['addresses'], [])

    def test_empty_unknown_or_orphan_text_never_establishes_empty_success(self):
        for text in ('', 'nothing\n', '  Internet address is 192.0.2.1/24\n'):
            with self.subTest(text=text):
                parsed = parse_ip_interfaces(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertGreater(parsed['unparsed_count'], 0)

    def test_global_budgets_discard_accepted_prefix(self):
        cases = [('MAX_TEXT_CHARS', 10, NUMBERED), ('MAX_LINES', 2, NUMBERED),
                 ('MAX_LINE_CHARS', 20, NUMBERED), ('MAX_RECORDS', 1, NUMBERED + NUMBERED),
                 ('MAX_ADDRESSES_PER_RECORD', 1, NUMBERED), ('MAX_TOTAL_ADDRESSES', 1, NUMBERED)]
        for constant, value, text in cases:
            with self.subTest(constant=constant), patch('atlas_collector.ip_interfaces.' + constant, value):
                parsed = parse_ip_interfaces(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertIn('budget_exceeded', parsed)

    def test_diagnostics_are_bounded_but_total_is_retained(self):
        parsed = parse_ip_interfaces('bad\n' * 120)
        self.assertEqual(parsed['unparsed_count'], 120)
        self.assertEqual(len(parsed['unparsed_lines']), 100)


if __name__ == '__main__':
    unittest.main()
