"""Authored synthetic XR fixtures; no device transcript or vendor code.

These checks qualify the declared parser grammar and failure boundaries. They
do not qualify all IOS XR releases, hardware, transports or output variants.
"""
import unittest

from atlas_collector.xr_interfaces import (
    MAX_DESCRIPTION_CHARS, MAX_DIAGNOSTICS, MAX_DIAGNOSTIC_CHARS,
    MAX_INTEGER, MAX_LINES, MAX_LINE_CHARS, MAX_RECORDS, MAX_TEXT_CHARS,
    parse_xr_interfaces,
)


HEADER = 'TenGigE0/0/0/0 is up, line protocol is up\n'
NEXT = 'Bundle-Ether10 is administratively down, line protocol is down\n'
TIMESTAMP = 'Tue Nov 10 14:15:16.789 UTC'
SYNTHETIC = HEADER + '''  Description: synthetic uplink
  Hardware is TenGigE, address is 0011.2233.4455 (bia 0011.2233.4455)
  MTU 1500 bytes, BW 10000000 Kbit
  Full-duplex, 10000Mb/s
  100 packets input, 20000 bytes, 3 total input drops
  90 packets output, 18000 bytes, 4 total output drops
  5 input errors, 2 CRC, 1 overrun
  0 runts, 1 giants
  6 output errors
  Received 7 broadcast packets, 8 multicast packets
  Output 9 broadcast packets, 10 multicast packets
'''


class XrInterfaceValidTests(unittest.TestCase):
    def test_authored_subset_has_exact_observations(self):
        result = parse_xr_interfaces(SYNTHETIC)
        self.assertTrue(result['recognized'])
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['known_unmodeled_lines'], 1)
        self.assertEqual(len(result['rows']), 1)
        row = result['rows'][0]
        self.assertEqual(row['interface'], 'TenGigE0/0/0/0')
        self.assertEqual(row['interface_raw'], row['interface'])
        self.assertEqual(row['description'], 'synthetic uplink')
        self.assertEqual(row['hardware'], 'TenGigE')
        self.assertEqual(row['mac'], '00:11:22:33:44:55')
        self.assertEqual(row['mtu_bytes'], 1500)
        self.assertEqual(row['bandwidth_kbps'], 10_000_000)
        self.assertEqual(row['speed_bps'], 10_000_000_000)
        self.assertEqual(row['duplex'], 'full')
        self.assertEqual(row['input_drops'], {'value': 3, 'unit': 'unknown'})
        self.assertEqual(row['output_drops'], {'value': 4, 'unit': 'unknown'})
        self.assertEqual(row['counters'], {
            'input_packets': 100, 'input_bytes': 20000,
            'output_packets': 90, 'output_bytes': 18000,
            'input_errors': 5, 'input_crc_errors': 2, 'input_overruns': 1,
            'input_runts': 0, 'input_giants': 1, 'output_errors': 6,
            'input_broadcast_packets': 7, 'input_multicast_packets': 8,
            'output_broadcast_packets': 9, 'output_multicast_packets': 10,
        })
        self.assertTrue(row['complete'])
        self.assertEqual(row['source_lines'], {'start': 1, 'end': 12})

    def test_xr_names_are_not_iosxe_canonicalized(self):
        names = ('TenGigE0/0/0/0', 'te0/0/0/1', 'Bundle-Ether10',
                 'MgmtEth0/RP0/CPU0/0', 'HundredGigE0/1/0/2.100',
                 'Loopback0', 'Null0', 'tunnel-ip100', 'BVI100')
        result = parse_xr_interfaces(''.join(
            f'{name} is up, line protocol is up\n' for name in names))
        self.assertEqual([row['interface'] for row in result['rows']], list(names))
        self.assertEqual(result['unparsed_count'], 0)

    def test_missing_counters_and_admin_up_are_not_invented(self):
        row = parse_xr_interfaces(HEADER)['rows'][0]
        self.assertEqual(row['counters'], {})
        for name in ('admin_state', 'description', 'mac', 'mtu_bytes',
                     'bandwidth_kbps', 'speed_bps', 'input_drops', 'output_drops',
                     'physical_media', 'sfp_health', 'utilization'):
            self.assertNotIn(name, row)

    def test_explicit_administrative_shutdown(self):
        row = parse_xr_interfaces(NEXT)['rows'][0]
        self.assertEqual(row['admin_state'], 'down')
        self.assertEqual(row['oper_state'], 'down')
        self.assertEqual(row['oper_state_raw'], 'administratively down')
        self.assertEqual(row['protocol_state'], 'down')

    def test_source_grounded_state_variants(self):
        for raw, expected in (('up', 'up'), ('UP', 'up'), ('down', 'down'),
                              ('disabled', 'down'), ('standby mode', 'down'),
                              ('up (spoofing)', 'up')):
            with self.subTest(raw=raw):
                row = parse_xr_interfaces(
                    f'Loopback0 is {raw}, line protocol is up\n')['rows'][0]
                self.assertEqual(row['oper_state'], expected)
                self.assertEqual(row['oper_state_raw'], raw)
                self.assertNotIn('admin_state', row)

    def test_protocol_reason_is_observed_not_inferred(self):
        down = parse_xr_interfaces(
            'TenGigE0/0/0/0 is down, line protocol is down\n')['rows'][0]
        self.assertNotIn('protocol_reason', down)
        row = parse_xr_interfaces(
            'TenGigE0/0/0/0 is up, line protocol is down (standby)\n')['rows'][0]
        self.assertEqual(row['protocol_reason'], 'standby')
        self.assertEqual(row['protocol_state_raw'], 'down')
        self.assertNotIn('admin_state', row)

    def test_one_leading_timestamp_preserves_physical_line_numbers(self):
        result = parse_xr_interfaces('\n' + TIMESTAMP + '\n' + HEADER +
                                     '  Description: one\n\n' + NEXT +
                                     '  Description: two\n')
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['headers'][0]['raw'], TIMESTAMP)
        self.assertFalse(result['headers'][0]['clock_verified'])
        self.assertEqual(result['headers'][0]['source_span'],
                         {'start_line': 2, 'end_line': 2})
        self.assertEqual(result['rows'][0]['source_lines'], {'start': 3, 'end': 5})
        self.assertEqual(result['rows'][1]['source_lines'], {'start': 6, 'end': 7})

    def test_crlf_and_indentation_tabs(self):
        lf = parse_xr_interfaces(HEADER + '\tDescription: alpha\n\t0 input errors\n')
        crlf = parse_xr_interfaces((HEADER + '\tDescription: alpha\n\t0 input errors\n')
                                  .replace('\n', '\r\n'))
        self.assertEqual(lf, crlf)
        self.assertEqual(crlf['unparsed_count'], 0)

    def test_mac_case_and_raw_hardware_without_address(self):
        row = parse_xr_interfaces(HEADER +
            '  Hardware is synthetic, address is AABB.CCDD.EEFF\n')['rows'][0]
        self.assertEqual(row['mac'], 'aa:bb:cc:dd:ee:ff')
        row = parse_xr_interfaces(NEXT +
            '  Hardware is Aggregated Ethernet interface\n')['rows'][0]
        self.assertEqual(row['hardware'], 'Aggregated Ethernet interface')
        self.assertNotIn('mac', row)

    def test_mtu_variants_and_decimal_bandwidth_units(self):
        for line, value in (('MTU 1500', None), ('MTU 1500 bytes', None),
                            ('MTU 1500 bytes, BW 10 Kbit/sec', 10),
                            ('MTU 1500 bytes, BW 10 Mbit', 10_000),
                            ('MTU 1500 bytes, BW 10 Gbit/sec', 10_000_000),
                            ('MTU 1500 bytes, BW 1 Tbit', 1_000_000_000)):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                self.assertEqual(result['unparsed_count'], 0)
                self.assertEqual(result['rows'][0]['mtu_bytes'], 1500)
                self.assertEqual(result['rows'][0].get('bandwidth_kbps'), value)

    def test_numeric_speed_units_are_exact(self):
        for suffix, factor in (('b/s', 1), ('Kb/s', 1000), ('Mb/s', 10**6),
                               ('Gb/s', 10**9), ('Tb/s', 10**12)):
            with self.subTest(suffix=suffix):
                row = parse_xr_interfaces(
                    HEADER + f'  Full-duplex, 10{suffix}\n')['rows'][0]
                self.assertEqual(row['speed_bps'], 10 * factor)
                self.assertIs(type(row['speed_bps']), int)

    def test_duplex_and_word_speed_stay_non_numeric(self):
        for line, duplex, speed in (('Full-duplex, Auto-speed', 'full', 'auto'),
                                   ('Unknown-speed, Half-duplex', 'half', 'unknown'),
                                   ('Auto duplex, Unknown speed', 'auto', 'unknown')):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                self.assertEqual(result['unparsed_count'], 0)
                row = result['rows'][0]
                self.assertEqual(row['duplex'], duplex)
                self.assertEqual(row['speed_state'], speed)
                self.assertNotIn('speed_bps', row)
        row = parse_xr_interfaces(HEADER + '  Duplex unknown, 1000Mb/s\n')['rows'][0]
        self.assertEqual(row['duplex'], 'unknown')

    def test_media_label_is_opaque(self):
        row = parse_xr_interfaces(HEADER + '  Full-duplex, 10000Mb/s, TEST-LR,\n')['rows'][0]
        self.assertEqual(row['media_raw'], 'TEST-LR')
        for field in ('transceiver', 'physical_media', 'sfp_health', 'link_health'):
            self.assertNotIn(field, row)

    def test_known_unmodeled_fields_do_not_create_derived_facts(self):
        body = '''  Last clearing of "show interface" counters unknown
  Last input 00:00:01, output never
  5 minute input rate 8000 bits/sec, 10 packets/sec
  5 minute output rate 16000 bits/sec, 20 packets/sec
  Encapsulation 802.1Q Virtual LAN, VLAN Id 100
  Tunnel mode GRE/IP
  Tunnel source 192.0.2.1, destination 198.51.100.1
  2 input errors
'''
        result = parse_xr_interfaces(HEADER + body)
        self.assertEqual(result['known_unmodeled_lines'], 7)
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['rows'][0]['counters'], {'input_errors': 2})
        for field in ('clearing', 'last_input', 'load', 'utilization', 'vlan_id', 'tunnel'):
            self.assertNotIn(field, result['rows'][0])

    def test_unicode_description_is_opaque_not_a_counter(self):
        row = parse_xr_interfaces(HEADER +
            '  Description: café — 99 CRC, 88 runts; Bundle-Ether20 is down\n')['rows'][0]
        self.assertEqual(row['counters'], {})
        self.assertIn('99 CRC', row['description'])


class XrInterfaceBoundaryTests(unittest.TestCase):
    def test_empty_output_does_not_establish_empty_inventory(self):
        for text in ('', '\n \t\n', TIMESTAMP + '\n'):
            with self.subTest(text=text):
                result = parse_xr_interfaces(text)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertGreater(result['unparsed_count'], 0)

    def test_unsupported_and_foreign_output(self):
        for text in ('No interfaces found\n', '% Invalid input\n',
                     'Interface Status Protocol\nTe0/0 up up\n',
                     '  5 input errors\n', 'arbitrary payload\n'):
            with self.subTest(text=text):
                result = parse_xr_interfaces(text)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertGreater(result['unparsed_count'], 0)

    def test_malformed_new_record_cannot_borrow_prior_ownership(self):
        for boundary in ('Bundle-Ether20 is down', 'Bundle-Ether20',
                         '  Bundle-Ether20 is down, line protocol is down',
                         'Bundle-Ether20 is down, line protocol is',
                         'TenGigE0/0/0/2 down down', 'Unknown new section:'):
            with self.subTest(boundary=boundary):
                result = parse_xr_interfaces(HEADER + '  Description: first\n' +
                    boundary + '\n  19 input errors\n' + NEXT + '  2 input errors\n')
                self.assertEqual(len(result['rows']), 2)
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertEqual(result['rows'][0]['description'], 'first')
                self.assertEqual(result['rows'][1]['counters'], {'input_errors': 2})
                self.assertNotIn('description', result['rows'][1])
                self.assertGreater(result['unparsed_count'], 0)

    def test_unknown_indented_scope_is_a_barrier(self):
        result = parse_xr_interfaces(HEADER +
            '  Unsupported nested scope\n  19 input errors\n')
        self.assertEqual(result['rows'][0]['counters'], {})
        self.assertFalse(result['rows'][0]['complete'])
        self.assertEqual(result['unparsed_count'], 2)

    def test_timestamp_inside_record_is_not_silently_skipped(self):
        for value in (TIMESTAMP, '  ' + TIMESTAMP):
            with self.subTest(value=value):
                result = parse_xr_interfaces(HEADER + value + '\n  10 input errors\n')
                self.assertEqual(result['headers'], [])
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertGreater(result['unparsed_count'], 0)

    def test_duplicate_leading_timestamp_is_diagnostic(self):
        result = parse_xr_interfaces(TIMESTAMP + '\n' + TIMESTAMP + '\n' + HEADER)
        self.assertEqual(len(result['headers']), 1)
        self.assertEqual(result['rows'][0]['source_lines']['start'], 3)
        self.assertGreater(result['unparsed_count'], 0)

    def test_malformed_timestamp_cannot_be_accepted_later(self):
        result = parse_xr_interfaces('Tue Nov 99 25:15:16.789 UTC\n' +
                                     TIMESTAMP + '\n' + HEADER)
        self.assertEqual(result['headers'], [])
        self.assertEqual(len(result['rows']), 1)
        self.assertEqual(result['unparsed_count'], 2)

    def test_unknown_state_preserves_raw_and_does_not_infer_admin(self):
        result = parse_xr_interfaces('TenGigE0/0/0/0 is testing, line protocol is dormant\n')
        row = result['rows'][0]
        self.assertEqual((row['oper_state'], row['protocol_state']), ('unknown', 'unknown'))
        self.assertEqual((row['oper_state_raw'], row['protocol_state_raw']), ('testing', 'dormant'))
        self.assertNotIn('admin_state', row)
        self.assertFalse(row['complete'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_exact_duplicate_records_remain_separate(self):
        result = parse_xr_interfaces(HEADER + '  1 input errors\n' +
                                     HEADER + '  2 input errors\n')
        self.assertEqual([r['counters']['input_errors'] for r in result['rows']], [1, 2])
        self.assertTrue(all(r['duplicate_interface'] for r in result['rows']))
        self.assertTrue(all(not r['complete'] for r in result['rows']))

    def test_case_distinct_names_are_not_merged(self):
        result = parse_xr_interfaces(HEADER + HEADER.replace('TenGigE', 'tengige'))
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['unparsed_count'], 0)
        self.assertNotIn('duplicate_interface', result['rows'][0])

    def test_controls_and_unicode_separators_do_not_create_hidden_records(self):
        for control in ('\x00', '\x01', '\x08', '\x0b', '\x0c', '\x1b', '\x1c',
                        '\x1d', '\x1e', '\x1f', '\x7f', '\x85', '\u2028', '\u2029',
                        '\u202e', '\u200b', '\ud800', '\r'):
            with self.subTest(control=repr(control)):
                result = parse_xr_interfaces(HEADER + '  ' + control + '  \n' +
                                             '  3 input errors\n' + NEXT + '  4 input errors\n')
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertEqual(result['rows'][1]['counters'], {'input_errors': 4})
                self.assertGreater(result['unparsed_count'], 0)

    def test_embedded_carriage_return_is_not_a_record_separator(self):
        result = parse_xr_interfaces(HEADER +
            '  Description: old\rBundle-Ether20 is up, line protocol is up\n  8 input errors\n')
        self.assertEqual(len(result['rows']), 1)
        self.assertNotIn('description', result['rows'][0])
        self.assertEqual(result['rows'][0]['counters'], {})

    def test_inline_tabs_and_double_carriage_return_are_rejected(self):
        for line in ('  Description: one\ttwo', '  8\tinput errors', '  \r\r'):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + line + '\n  7 input errors\n')
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertNotIn('description', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_unsafe_or_oversized_interface_names_are_not_rows(self):
        for name in ('TenGigＥ0/0/0/0', 'Port', '1Port', 'Port0;show',
                     'Port0 name', 'P' * 128 + '1', 'Port\u200b1'):
            with self.subTest(name=name):
                result = parse_xr_interfaces(f'{name} is up, line protocol is up\n')
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])


class XrInterfaceFieldTests(unittest.TestCase):
    def test_conflicting_fields_cannot_choose_a_later_winner(self):
        for key, lines in (
                ('description', ['Description: one', 'Description: two', 'Description: one']),
                ('mac', ['Hardware is T, address is 0011.2233.4455',
                         'Hardware is T, address is 0011.2233.4466',
                         'Hardware is T, address is 0011.2233.4455']),
                ('mtu_bytes', ['MTU 1500', 'MTU 9000', 'MTU 1500']),
                ('bandwidth_kbps', ['MTU 1500 bytes, BW 10 Kbit',
                                    'MTU 1500 bytes, BW 20 Kbit',
                                    'MTU 1500 bytes, BW 10 Kbit']),
                ('speed_bps', ['Full-duplex, 1000Mb/s', 'Full-duplex, 10000Mb/s',
                               'Full-duplex, 1000Mb/s'])):
            with self.subTest(key=key):
                result = parse_xr_interfaces(HEADER + ''.join('  ' + line + '\n' for line in lines))
                row = result['rows'][0]
                self.assertNotIn(key, row)
                self.assertIn(key, row['conflicting_fields'])
                self.assertFalse(row['complete'])

    def test_conflicting_counters_stay_withheld(self):
        row = parse_xr_interfaces(HEADER +
            '  1 input errors\n  2 input errors\n  1 input errors\n')['rows'][0]
        self.assertEqual(row['counters'], {})
        self.assertEqual(row['conflicting_counters'], ['input_errors'])

    def test_identical_observations_are_idempotent(self):
        row = parse_xr_interfaces(HEADER +
            '  1 input errors\n  1 input errors\n  MTU 1500\n  MTU 1500\n')['rows'][0]
        self.assertEqual(row['counters'], {'input_errors': 1})
        self.assertEqual(row['mtu_bytes'], 1500)
        self.assertTrue(row['complete'])

    def test_numeric_and_word_speed_conflict_in_both_orders(self):
        for lines in (['Full-duplex, 1000Mb/s', 'Full-duplex, Auto-speed', 'Full-duplex, 1000Mb/s'],
                      ['Full-duplex, Auto-speed', 'Full-duplex, 1000Mb/s', 'Full-duplex, Auto-speed']):
            with self.subTest(lines=lines):
                row = parse_xr_interfaces(HEADER + ''.join('  ' + s + '\n' for s in lines))['rows'][0]
                self.assertNotIn('speed_bps', row)
                self.assertNotIn('speed_state', row)
                self.assertIn('speed_bps', row['conflicting_fields'])
                self.assertIn('speed_state', row['conflicting_fields'])

    def test_invalid_duplex_word_combinations(self):
        for line in ('Full-duplex, Full-speed', 'Full-speed, Half-duplex',
                     'Auto-speed, Unknown-speed', 'Full-duplex, Half-duplex'):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                self.assertNotIn('speed_state', result['rows'][0])
                self.assertNotIn('duplex', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_unsigned_64_bit_limit_and_large_exact_integer(self):
        for value in (0, 2 ** 53 + 1, MAX_INTEGER):
            with self.subTest(value=value):
                result = parse_xr_interfaces(HEADER + f'  {value} input errors\n')
                self.assertEqual(result['unparsed_count'], 0)
                self.assertEqual(result['rows'][0]['counters']['input_errors'], value)
                self.assertIs(type(result['rows'][0]['counters']['input_errors']), int)

    def test_counter_overflow_does_not_throw_or_supply_partial_packet_line(self):
        for value in (str(MAX_INTEGER + 1), '9' * 4000, '0' * 21):
            with self.subTest(length=len(value)):
                result = parse_xr_interfaces(HEADER +
                    f'  1 packets input, {value} bytes, 3 total input drops\n')
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertNotIn('input_drops', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_invalid_counter_tokens_and_suffixes_cannot_parse_prefix(self):
        for line in ('-1 input errors', '+1 input errors', '1.0 input errors',
                     '١ input errors', '1 input errors trailing text',
                     '1 packets input, 2 bytes, 3 total input drops extra',
                     '1 packets input, 2 bytes', '1 packets input, 2 bytes, -1 total input drops',
                     '1 input errors, 2 output errors', '1 output errors, 2 CRC',
                     '1 CRC, 2 input errors'):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                self.assertEqual(result['rows'][0]['counters'], {})
                self.assertNotIn('input_drops', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_packet_and_drop_direction_must_match(self):
        result = parse_xr_interfaces(HEADER +
            '  1 packets input, 2 bytes, 3 total output drops\n')
        self.assertEqual(result['rows'][0]['counters'], {})
        self.assertNotIn('output_drops', result['rows'][0])
        self.assertNotIn('input_drops', result['rows'][0])
        self.assertGreater(result['unparsed_count'], 0)

    def test_drop_conflict_is_not_a_selected_winner(self):
        row = parse_xr_interfaces(HEADER +
            '  1 packets output, 2 bytes, 3 total output drops\n'
            '  1 packets output, 2 bytes, 4 total output drops\n'
            '  1 packets output, 2 bytes, 3 total output drops\n')['rows'][0]
        self.assertNotIn('output_drops', row)
        self.assertEqual(row['counters'], {'output_packets': 1, 'output_bytes': 2})
        self.assertIn('output_drops', row['conflicting_fields'])

    def test_mtu_and_bandwidth_overflow_are_atomic(self):
        for line in (f'MTU {MAX_INTEGER + 1} bytes, BW 10 Kbit',
                     f'MTU 1500 bytes, BW {MAX_INTEGER} Kbit',
                     'MTU 1500 bytes, BW 18446744074 Gbit'):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                self.assertNotIn('mtu_bytes', result['rows'][0])
                self.assertNotIn('bandwidth_kbps', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_speed_overflow_does_not_supply_duplex_or_media(self):
        for value in (f'{MAX_INTEGER + 1}b/s', f'{MAX_INTEGER}Kb/s', '9' * 200 + 'Gb/s'):
            with self.subTest(value=value):
                result = parse_xr_interfaces(HEADER + f'  Full-duplex, {value}, TEST\n')
                for field in ('speed_bps', 'duplex', 'media_raw'):
                    self.assertNotIn(field, result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_unsupported_units_and_suffixes_do_not_become_rate_facts(self):
        for line in ('Full-duplex, 1.5Gb/s', 'Full-duplex, 10MB/s',
                     'Full-duplex, 10Gbps', 'Full-duplex, 10Gb/s extra',
                     'MTU 1500 bytes, BW 10 KByte/sec',
                     'MTU 1500 bytes, BW 10 kibit',
                     'MTU 1500 bytes, BW 10 Kbit, DLY 10 usec'):
            with self.subTest(line=line):
                result = parse_xr_interfaces(HEADER + '  ' + line + '\n')
                for field in ('mtu_bytes', 'bandwidth_kbps', 'speed_bps', 'duplex'):
                    self.assertNotIn(field, result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_invalid_mac_does_not_supply_hardware_prefix(self):
        for value in ('0011.2233.445Z', '00:11:22:33:44:55', '0011.2233.4455suffix',
                      '0011.2233.4455 (bia bad)', '0011.2233.4455 trailing'):
            with self.subTest(value=value):
                result = parse_xr_interfaces(HEADER + f'  Hardware is Test, address is {value}\n')
                self.assertNotIn('hardware', result['rows'][0])
                self.assertNotIn('mac', result['rows'][0])
                self.assertGreater(result['unparsed_count'], 0)

    def test_malformed_known_field_does_not_transfer_ownership(self):
        result = parse_xr_interfaces(HEADER +
            '  MTU invalid\n  Description: still the first record\n' + NEXT +
            '  2 input errors\n')
        self.assertNotIn('mtu_bytes', result['rows'][0])
        self.assertEqual(result['rows'][0]['description'], 'still the first record')
        self.assertNotIn('description', result['rows'][1])
        self.assertEqual(result['rows'][1]['counters'], {'input_errors': 2})
        self.assertFalse(result['rows'][0]['complete'])
        self.assertTrue(result['rows'][1]['complete'])


class XrInterfaceLimitTests(unittest.TestCase):
    def test_text_limit_rejects_whole_output(self):
        result = parse_xr_interfaces(HEADER + ' ' * MAX_TEXT_CHARS)
        self.assertEqual(result['rows'], [])
        self.assertFalse(result['recognized'])
        self.assertEqual(result['unparsed_count'], 1)

    def test_line_limit_rejects_whole_output(self):
        result = parse_xr_interfaces(HEADER + '\n' * MAX_LINES)
        self.assertEqual(result['rows'], [])
        self.assertFalse(result['recognized'])
        self.assertEqual(result['unparsed_count'], 1)

    def test_whitespace_only_line_limit_is_checked_before_blank_skip(self):
        result = parse_xr_interfaces(HEADER + ' ' * (MAX_LINE_CHARS + 1) +
                                     '\n  9 input errors\n')
        self.assertEqual(result['rows'][0]['counters'], {})
        self.assertFalse(result['rows'][0]['complete'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_description_length_is_bounded_without_truncation_fact(self):
        admitted = parse_xr_interfaces(HEADER + '  Description: ' +
                                      'x' * MAX_DESCRIPTION_CHARS + '\n')
        self.assertEqual(len(admitted['rows'][0]['description']), MAX_DESCRIPTION_CHARS)
        for value in ('', 'x' * (MAX_DESCRIPTION_CHARS + 1)):
            with self.subTest(length=len(value)):
                rejected = parse_xr_interfaces(HEADER + '  Description: ' + value + '\n')
                self.assertNotIn('description', rejected['rows'][0])
                self.assertGreater(rejected['unparsed_count'], 0)

    def test_record_limit_is_deterministic_and_visible(self):
        text = ''.join(f'Loopback{i} is up, line protocol is up\n'
                       for i in range(MAX_RECORDS + 2))
        result = parse_xr_interfaces(text)
        self.assertEqual(len(result['rows']), MAX_RECORDS)
        self.assertEqual(result['rows'][-1]['interface'], f'Loopback{MAX_RECORDS - 1}')
        self.assertEqual(result['rows_omitted'], 2)
        self.assertGreater(result['unparsed_count'], 0)

    def test_diagnostics_are_bounded_but_count_is_not_silently_capped(self):
        result = parse_xr_interfaces(HEADER +
            ('  unknown extension ' + 'x' * 600 + '\n') * (MAX_DIAGNOSTICS + 50))
        self.assertEqual(result['unparsed_count'], MAX_DIAGNOSTICS + 50)
        self.assertEqual(len(result['unparsed_lines']), MAX_DIAGNOSTICS)
        self.assertTrue(all(len(line) <= MAX_DIAGNOSTIC_CHARS
                            for line in result['unparsed_lines']))

    def test_non_string_input_is_explicitly_rejected(self):
        for value in (None, b'bytes', 1, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_xr_interfaces(value)


if __name__ == '__main__':
    unittest.main()
