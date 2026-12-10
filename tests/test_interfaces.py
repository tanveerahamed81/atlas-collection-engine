"""Independent synthetic IOS XE cases; never captured production output."""
import unittest

from atlas_collector.interfaces import parse_interfaces


PORT = '''GigabitEthernet1/0/1 is up, line protocol is up (connected)
  Hardware is Gigabit Ethernet, address is 0200.0000.0001 (bia 0200.0000.0001)
  Description: Synthetic access port
  MTU 1500 bytes, BW 1000000 Kbit/sec, DLY 10 usec,
     reliability 255/255, txload 1/255, rxload 1/255
  Full-duplex, 1000Mb/s, media type is 10/100/1000BaseTX
  Last clearing of "show interface" counters never
  Input queue: 0/2000/0/0 (size/max/drops/flushes); Total output drops: 7
     100 packets input, 8000 bytes, 0 no buffer
     2 input errors, 1 CRC, 0 frame, 0 overrun, 1 ignored
     70 packets output, 5000 bytes, 0 underruns
     3 output errors, 0 collisions, 1 interface resets
'''


class InterfaceParserTests(unittest.TestCase):
    def test_complete_record_has_typed_observed_values(self):
        parsed = parse_interfaces(PORT)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row = parsed['rows'][0]
        self.assertEqual(row['interface'], 'GigabitEthernet1/0/1')
        self.assertEqual(row['mac'], '02:00:00:00:00:01')
        self.assertEqual(row['oper_state'], 'up')
        self.assertEqual(row['protocol_reason'], 'connected')
        self.assertEqual(row['mtu_bytes'], 1500)
        self.assertEqual(row['speed_bps'], 1000000000)
        self.assertEqual(row['counters']['input_crc_errors'], 1)
        self.assertEqual(row['counters']['output_bytes'], 5000)

    def test_missing_counters_are_not_zero(self):
        row = parse_interfaces('Vlan10 is up, line protocol is up')['rows'][0]
        self.assertEqual(row['counters'], {})
        self.assertNotIn('mtu_bytes', row)
        self.assertNotIn('mac', row)
        self.assertNotIn('speed_bps', row)

    def test_output_drop_units_stay_unknown(self):
        row = parse_interfaces(PORT)['rows'][0]
        self.assertEqual(row['output_drops'], {'value': 7, 'unit': 'unknown'})
        self.assertNotIn('output_drops', row['counters'])

    def test_operational_state_does_not_establish_admin_up(self):
        for state in ('up', 'down'):
            row = parse_interfaces(f'Gi1/0/2 is {state}, line protocol is down')['rows'][0]
            self.assertNotIn('admin_state', row)

    def test_explicit_shutdown_and_reason_retained(self):
        row = parse_interfaces('Gi1/0/2 is administratively down, line protocol is down (disabled)')['rows'][0]
        self.assertEqual(row['admin_state'], 'down')
        self.assertEqual(row['oper_state_raw'], 'administratively down')
        self.assertEqual(row['oper_state'], 'down')
        self.assertEqual(row['protocol_reason'], 'disabled')

    def test_fields_do_not_leak_to_next_record(self):
        parsed = parse_interfaces(PORT + 'Loopback0 is up, line protocol is up\n')
        self.assertEqual(len(parsed['rows']), 2)
        second = parsed['rows'][1]
        self.assertEqual(second['counters'], {})
        self.assertNotIn('description', second)
        self.assertNotIn('mac', second)
        self.assertNotIn('output_drops', second)

    def test_unknown_or_empty_output_cannot_report_empty_success(self):
        for body in ('', '----\n', 'No interface data\n', '  0 packets input, 0 bytes\n'):
            self.assertFalse(parse_interfaces(body)['recognized'])

    def test_malformed_header_fences_following_fields(self):
        parsed = parse_interfaces(PORT + 'Gi1/0/2 is up, line protocol\n  Description: Do not attach to first\n')
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['description'], 'Synthetic access port')
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_bad_numeric_field_keeps_partial_not_zero(self):
        parsed = parse_interfaces(PORT.replace('MTU 1500', 'MTU -1'))
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertNotIn('mtu_bytes', parsed['rows'][0])

    def test_malformed_counter_remains_unknown(self):
        parsed = parse_interfaces(PORT.replace('100 packets input', 'NaN packets input'))
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertNotIn('input_packets', parsed['rows'][0]['counters'])

    def test_invalid_mac_does_not_suppress_usable_state(self):
        parsed = parse_interfaces(PORT.replace('address is 0200.0000.0001', 'address is badmac'))
        self.assertTrue(parsed['recognized'])
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertNotIn('mac', parsed['rows'][0])
        self.assertEqual(parsed['rows'][0]['oper_state'], 'up')

    def test_duplicate_interface_is_visible_as_partial(self):
        parsed = parse_interfaces(PORT + PORT.replace(' is up,', ' is down,'))
        self.assertEqual(len(parsed['rows']), 2)
        self.assertTrue(parsed['rows'][1]['duplicate_interface'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_conflicting_fields_have_no_arbitrary_winner(self):
        parsed = parse_interfaces(PORT + '  Description: different\n  Description: third\n')
        row = parsed['rows'][0]
        self.assertNotIn('description', row)
        self.assertIn('description', row['conflicting_fields'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_conflicting_counter_has_no_arbitrary_winner(self):
        parsed = parse_interfaces(PORT + '  101 packets input, 8000 bytes\n')
        self.assertNotIn('input_packets', parsed['rows'][0]['counters'])
        self.assertEqual(parsed['rows'][0]['counters']['input_bytes'], 8000)
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_unknown_state_is_not_interpreted_as_up(self):
        parsed = parse_interfaces('Gi1/0/1 is negotiating, line protocol is down')
        self.assertEqual(parsed['rows'][0]['oper_state'], 'unknown')
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_up_prefix_does_not_qualify_unknown_states(self):
        parsed = parse_interfaces('Gi1/0/1 is up nonsense, line protocol is up garbage')
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['oper_state'], 'unknown')
        self.assertEqual(parsed['rows'][0]['protocol_state'], 'unknown')

    def test_explicit_spoofing_keeps_reason_and_observed_state(self):
        parsed = parse_interfaces('Tunnel0 is up (spoofing), line protocol is up (spoofing)')
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['oper_state'], 'up')
        self.assertEqual(parsed['rows'][0]['oper_state_raw'], 'up (spoofing)')
        self.assertEqual(parsed['rows'][0]['protocol_reason'], 'spoofing')

    def test_description_can_contain_line_protocol_words(self):
        parsed = parse_interfaces(PORT.replace('Synthetic access port', 'uplink for line protocol monitoring'))
        self.assertEqual(parsed['unparsed_count'], 0)
        self.assertEqual(parsed['rows'][0]['description'], 'uplink for line protocol monitoring')
        self.assertEqual(parsed['rows'][0]['mtu_bytes'], 1500)

    def test_broken_unindented_name_fences_sibling_fields(self):
        for header in ('Gi1/0/2 up', 'Gi1/0/2', ' Gi1/0/2 up'):
            parsed = parse_interfaces(PORT + header + '\n  Description: Do not leak\n  Hardware is Ethernet, address is 0200.0000.0002\n')
            self.assertEqual(len(parsed['rows']), 1)
            self.assertEqual(parsed['rows'][0]['description'], 'Synthetic access port')
            self.assertEqual(parsed['rows'][0]['mac'], '02:00:00:00:00:01')
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_huge_numeric_field_is_partial_and_bounded(self):
        parsed = parse_interfaces(PORT.replace('100 packets input', '9' * 5000 + ' packets input'))
        self.assertGreater(parsed['unparsed_count'], 0)
        self.assertNotIn('input_packets', parsed['rows'][0]['counters'])
        self.assertEqual(parsed['rows'][0]['counters']['input_bytes'], 8000)

    def test_large_counters_are_exact_in_python_report(self):
        value = 18446744073709551614
        parsed = parse_interfaces(PORT.replace('8000 bytes', str(value) + ' bytes'))
        self.assertEqual(parsed['rows'][0]['counters']['input_bytes'], value)

    def test_fractional_speed_and_subinterface_names(self):
        parsed = parse_interfaces('Gi1/0/1.10 is up, line protocol is up\n  Full-duplex, 2.5Gb/s\n')
        self.assertEqual(parsed['rows'][0]['interface'], 'GigabitEthernet1/0/1.10')
        self.assertEqual(parsed['rows'][0]['speed_bps'], 2500000000)

    def test_diagnostics_are_bounded_but_count_is_complete(self):
        parsed = parse_interfaces(PORT + ('  unrecognized extension ' + 'x' * 600 + '\n') * 150)
        self.assertEqual(parsed['unparsed_count'], 150)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in parsed['unparsed_lines']))

    def test_source_line_range_covers_only_its_record(self):
        rows = parse_interfaces(PORT + 'Vlan10 is down, line protocol is down\n')['rows']
        self.assertEqual(rows[0]['source_lines'], {'start': 1, 'end': len(PORT.splitlines())})
        self.assertEqual(rows[1]['source_lines']['start'], len(PORT.splitlines()) + 1)


if __name__ == '__main__':
    unittest.main()
