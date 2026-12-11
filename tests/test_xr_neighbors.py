"""Original authored XR transcripts, not captures from real hardware.

Documentation address ranges and invented identities exercise the supported
grammar and conservative boundaries. Vendor code is neither imported nor run.
"""
from __future__ import annotations

import unittest

from atlas_collector.cdp import neighbors_from_cdp
from atlas_collector.parsers import neighbors_from_lldp
from atlas_collector.xr_neighbors import (
    MAX_ADDRESSES, MAX_COMMAND_ADDRESSES, MAX_DESCRIPTION_CHARS,
    MAX_DESCRIPTION_LINES, MAX_LINE, MAX_LINES, MAX_RECORD_CHARS,
    MAX_RECORD_LINES, MAX_RECORDS, MAX_TEXT, parse_xr_cdp, parse_xr_lldp,
)


def lldp(*, local='HundredGigE0/0/0/1', chassis='0200.0000.0011',
         remote='HundredGigE0/0/0/2', body=''):
    return (f'Local Interface: {local}\nChassis id: {chassis}\n'
            f'Port id: {remote}\nSystem Name: xr-blue.example.invalid\n' + body)


def cdp(*, name='xr-green.example.invalid', local='TenGigE 0/0/0/1',
        remote='TenGigE 0/0/0/2', body=''):
    return (f'Device ID: {name}\nInterface: {local}\n'
            f'Port ID (outgoing port): {remote}\n' + body)


def candidates(parsed, protocol):
    converter = neighbors_from_lldp if protocol == 'lldp' else neighbors_from_cdp
    return [neighbor.address for neighbor in converter(parsed)]


class XrNeighborTests(unittest.TestCase):
    def test_lldp_complete_fields_sections_and_exact_provenance(self):
        text = ('Fri Dec 11 12:34:56.789 UTC\n'
                'Capability codes:\n'
                '  (R) Router, (B) Bridge, (T) Telephone, (C) DOCSIS Cable Device\n'
                '  (W) WLAN Access Point, (P) Repeater, (S) Station, (O) Other\n'
                '--------------------\n' + lldp(body=
                'Port Description: synthetic uplink\n'
                'System Description:\nOriginal synthetic XR peer\n\n'
                'Time remaining: 90 seconds\nHold Time: 120 seconds\n'
                'System Capabilities: B,R\nEnabled Capabilities: R\n'
                'Management Addresses:\n  IPv4 address: 192.0.2.11\n'
                '  IPv6 address: 2001:0DB8:0:0:0:0:0:11\n\n'
                'Peer MAC Address: 02:00:00:00:00:11\n') +
                'Total entries displayed: 1\n')
        parsed = parse_xr_lldp(text)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['command'], 'show lldp neighbors detail')
        self.assertEqual(row['local_port'], 'HundredGigE0/0/0/1')
        self.assertEqual(row['remote_port'], 'HundredGigE0/0/0/2')
        self.assertEqual(row['remote_name'], 'xr-blue.example.invalid')
        self.assertEqual(row['chassis_id'], '0200.0000.0011')
        self.assertEqual(row['capabilities'], ['b', 'r'])
        self.assertEqual(row['enabled_capabilities'], ['r'])
        self.assertEqual(row['system_description'], 'Original synthetic XR peer')
        self.assertEqual(row['management_addresses'], ['192.0.2.11', '2001:db8::11'])
        self.assertEqual(row['entry_addresses'], [])
        self.assertEqual(candidates(parsed, 'lldp'), ['192.0.2.11', '2001:db8::11'])
        self.assertTrue(row['complete'])
        lines = text.splitlines()
        self.assertEqual(row['source_span'], {'start_line': 6, 'end_line': len(lines) - 1})
        self.assertEqual(row['raw_lines'], lines[5:-1])
        observation = row['address_observations'][0]
        number = lines.index('  IPv4 address: 192.0.2.11') + 1
        self.assertEqual(observation['raw_line'], lines[number - 1])
        self.assertEqual(observation['source_span'], {'start_line': number, 'end_line': number})
        self.assertEqual(observation['section']['role'], 'management')
        self.assertEqual(observation['section']['raw_line'], 'Management Addresses:')
        self.assertEqual(parsed['reported_count'], 1)
        self.assertFalse(parsed['headers'][0]['clock_verified'])

    def test_cdp_separate_interfaces_entry_role_and_version(self):
        text = ('Fri Dec 11 12:34:56.789 IST\n'
                'Device ID: xr-green.example.invalid\n'
                'SysName : xr-green\nEntry address(es):\n'
                '  IPv4 address: 192.0.2.12\n'
                '  IPv6 address: 2001:db8::12\n'
                'Platform: cisco SYNTHETIC-XR, Capabilities: Router Switch\n'
                'Interface: TenGigE 0/0/0/1\n'
                'Port ID (outgoing port): TenGigE 0/0/0/2\n'
                'Holdtime : 120 sec\n\nVersion :\n'
                'Original synthetic peer software\n\n'
                'advertisement version: 2\nDuplex: full\n')
        parsed = parse_xr_cdp(text)
        self.assertTrue(parsed['recognized'])
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        self.assertEqual(row['command'], 'show cdp neighbors detail')
        self.assertEqual(row['local_port'], 'TenGigE0/0/0/1')
        self.assertEqual(row['local_port_raw'], 'TenGigE 0/0/0/1')
        self.assertEqual(row['remote_port'], 'TenGigE0/0/0/2')
        self.assertEqual(row['remote_name'], 'xr-green.example.invalid')
        self.assertEqual(row['system_name'], 'xr-green')
        self.assertEqual(row['platform'], 'cisco SYNTHETIC-XR')
        self.assertEqual(row['capabilities'], ['router', 'switch'])
        self.assertEqual(row['entry_addresses'], ['192.0.2.12', '2001:db8::12'])
        self.assertEqual(row['management_addresses'], [])
        self.assertEqual(row['system_description'], 'Original synthetic peer software')
        self.assertEqual(row['advertisement_version'], 2)
        self.assertEqual(row['duplex'], 'full')
        self.assertEqual(candidates(parsed, 'cdp'), ['192.0.2.12', '2001:db8::12'])
        self.assertEqual(row['raw_lines'], text.splitlines()[1:])

    def test_xr_names_are_not_relabelled_as_ios_xe_names(self):
        for local in ('TenGigE0/0/0/1', 'HundredGigECtrlr0/0/0/4', 'MgmtEth0/RP0/CPU0/0'):
            with self.subTest(local=local):
                self.assertEqual(parse_xr_lldp(lldp(local=local))['rows'][0]['local_port'], local)
                self.assertEqual(parse_xr_cdp(cdp(local=local))['rows'][0]['local_port'], local)
        row = parse_xr_lldp(lldp(remote='opaque remote port 7'))['rows'][0]
        self.assertEqual(row['remote_port'], 'opaque remote port 7')

    def test_opaque_names_and_chassis_are_not_address_sources(self):
        parsed = parse_xr_lldp(lldp(chassis='192.0.2.21', remote='192.0.2.22').replace(
            'xr-blue.example.invalid', '192.0.2.23 SERIAL example'))
        self.assertEqual(candidates(parsed, 'lldp'), [])
        self.assertEqual(parsed['rows'][0]['remote_name'], '192.0.2.23 SERIAL example')
        parsed = parse_xr_cdp(cdp(name='192.0.2.24 (opaque identity)'))
        self.assertEqual(candidates(parsed, 'cdp'), [])
        self.assertEqual(parsed['rows'][0]['device_id'], '192.0.2.24 (opaque identity)')

    def test_crlf_and_indentation_preserve_raw_lines_and_spans(self):
        original = '  ' + lldp(body='Management Addresses:\n  IPv4 address: 192.0.2.11\n').replace('\n', '\n  ').rstrip(' ')
        text = '\r\n' + original.replace('\n', '\r\n')
        parsed = parse_xr_lldp(text)
        self.assertEqual(parsed['unparsed_count'], 0)
        row, = parsed['rows']
        observed = text.split('\n')[1:-1]
        self.assertEqual(row['raw_lines'], observed)
        self.assertEqual(row['source_span'], {'start_line': 2, 'end_line': len(observed) + 1})
        self.assertEqual(row['address_observations'][0]['raw_line'], observed[-1])

    def test_valid_address_duplicates_keep_observations_without_duplicate_candidates(self):
        body = ('Management Addresses:\nIPv4 address: 192.0.2.11\n'
                'IPv4 address: 192.0.2.11\nIPv6 address: ::ffff:192.0.2.11\n')
        parsed = parse_xr_lldp(lldp(body=body))
        row, = parsed['rows']
        self.assertEqual(candidates(parsed, 'lldp'), ['192.0.2.11'])
        self.assertEqual(len(row['address_observations']), 3)
        mapped = row['address_observations'][2]
        self.assertEqual(mapped['observed_address_family'], 'ipv6')
        self.assertEqual(mapped['address_family'], 'ipv4')

    def test_invalid_literal_family_suffix_and_zone_do_not_seed(self):
        cases = (('IPv4', 'host.example.invalid'), ('IPv4', '999.0.0.1'),
                 ('IPv4', '192.0.2.1/24'), ('IPv4', '192.0.2.1 trailing'),
                 ('IPv4', '2001:db8::1'), ('IPv6', '192.0.2.1'),
                 ('IPv6', 'fe80::1%TenGigE0/0/0/1'), ('IPv6', '2001:db8::1 (global)'),
                 ('IPv4', '0.0.0.0'), ('IPv6', '::ffff:0.0.0.0'))
        for parser, fixture, protocol, section in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):')):
            for label, value in cases:
                with self.subTest(protocol=protocol, value=value):
                    parsed = parser(fixture(body=f'{section}\n{label} address: {value}\n'))
                    self.assertTrue(parsed['recognized'])
                    self.assertEqual(candidates(parsed, protocol), [])
                    self.assertGreater(parsed['unparsed_count'], 0)
                    self.assertFalse(parsed['rows'][0]['complete'])

    def test_addresses_outside_sections_are_never_candidates(self):
        for parser, fixture, protocol in ((parse_xr_lldp, lldp, 'lldp'), (parse_xr_cdp, cdp, 'cdp')):
            with self.subTest(protocol=protocol):
                parsed = parser('IPv4 address: 192.0.2.91\n' + fixture(body=
                    'IPv4 address: 192.0.2.92\nIPv6 address: 2001:db8::92\n'))
                self.assertEqual(candidates(parsed, protocol), [])
                self.assertGreaterEqual(parsed['unparsed_count'], 3)

    def test_blank_or_metadata_closes_address_section(self):
        cases = ((parse_xr_lldp, lldp, 'lldp', 'Management Addresses:', 'Hold Time: 120 seconds'),
                 (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):', 'Holdtime : 120 sec'))
        for parser, fixture, protocol, section, metadata in cases:
            for closing in ('', metadata):
                with self.subTest(protocol=protocol, closing=closing):
                    parsed = parser(fixture(body=f'{section}\nIPv4 address: 192.0.2.11\n'
                                                   f'{closing}\nIPv4 address: 192.0.2.99\n'))
                    self.assertEqual(candidates(parsed, protocol), ['192.0.2.11'])
                    self.assertGreater(parsed['unparsed_count'], 0)

    def test_record_boundaries_prevent_fields_and_address_leakage(self):
        parsed = parse_xr_lldp(lldp(body='Management Addresses:\nIPv4 address: 192.0.2.11\n') +
            'Local Interface: HundredGigE0/0/0/9\nManagement Addresses:\nIPv4 address: 192.0.2.99\n')
        self.assertEqual(candidates(parsed, 'lldp'), ['192.0.2.11'])
        self.assertEqual(len(parsed['rows']), 1)
        parsed = parse_xr_cdp(cdp(body='Entry address(es):\nIPv4 address: 192.0.2.12\n') +
            'Device ID: incomplete.example.invalid\nEntry address(es):\nIPv4 address: 192.0.2.99\n')
        self.assertEqual(candidates(parsed, 'cdp'), ['192.0.2.12'])
        self.assertEqual(len(parsed['rows']), 1)

    def test_malformed_record_boundaries_detach_following_fields(self):
        cases = ((parse_xr_lldp, lldp, 'lldp', 'Management Addresses:',
                  ('Local Interface', 'Local Interface broken', 'Local Intf: Gi9/9', 'LocalInterf')),
                 (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):',
                  ('Device ID', 'Device ID broken', 'DeviceID: torn', 'Device I')))
        for parser, fixture, protocol, section, boundaries in cases:
            for boundary in boundaries:
                with self.subTest(protocol=protocol, boundary=boundary):
                    parsed = parser(fixture() + f'{boundary}\n{section}\nIPv4 address: 192.0.2.99\n')
                    self.assertEqual(candidates(parsed, protocol), [])
                    self.assertEqual(len(parsed['rows']), 1)
                    self.assertGreater(parsed['unparsed_count'], 0)

    def test_unknown_record_text_detaches_remaining_fields(self):
        for parser, fixture, protocol, section in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):')):
            for unknown in ('unknown extension heading:', 'IPv4 route: 192.0.2.99', 'gibberish'):
                with self.subTest(protocol=protocol, unknown=unknown):
                    parsed = parser(fixture() + f'{unknown}\n{section}\nIPv4 address: 192.0.2.99\n')
                    self.assertEqual(candidates(parsed, protocol), [])
                    self.assertFalse(parsed['rows'][0]['complete'])

    def test_required_fields_missing_invalid_and_repeated_omit_record(self):
        for text in (lldp().replace('Chassis id: 0200.0000.0011\n', ''),
                     lldp().replace('Port id: HundredGigE0/0/0/2\n', ''),
                     lldp(local='invalid interface'), lldp(chassis=''), lldp(remote=''),
                     lldp(body='Chassis id: 0200.0000.0011\n'),
                     lldp(body='Port id: different-port\n')):
            with self.subTest(text=text):
                self.assertEqual(parse_xr_lldp(text)['rows'], [])
        for text in (cdp(name=''), cdp(local='bogus interface'), cdp(remote=''),
                     cdp().replace('Interface: TenGigE 0/0/0/1\n', ''),
                     cdp(body='Interface: TenGigE 0/0/0/1\n'),
                     cdp(body='Port ID (outgoing port): TenGigE0/0/0/9\n')):
            with self.subTest(text=text):
                self.assertEqual(parse_xr_cdp(text)['rows'], [])

    def test_repeated_address_section_is_ambiguous(self):
        for parser, fixture, section in ((parse_xr_lldp, lldp, 'Management Addresses:'),
                                         (parse_xr_cdp, cdp, 'Entry address(es):')):
            parsed = parser(fixture(body=f'{section}\nIPv4 address: 192.0.2.11\n'
                                          f'{section}\nIPv4 address: 192.0.2.12\n'))
            self.assertEqual(parsed['rows'], [])
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_lldp_description_cannot_supply_sections_records_or_addresses(self):
        text = lldp(body='System Description:\nOriginal description\n'
            'IPv4 address: 192.0.2.91\nManagement Addresses:\nIPv6 address: 2001:db8::91\n'
            + lldp(local='HundredGigE0/0/0/9', body='Management Addresses:\nIPv4 address: 192.0.2.99\n') +
            '--------------------\n\nManagement Addresses:\nIPv4 address: 192.0.2.11\n')
        parsed = parse_xr_lldp(text)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(candidates(parsed, 'lldp'), ['192.0.2.11'])
        self.assertIn('192.0.2.99', parsed['rows'][0]['system_description'])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_cdp_description_cannot_supply_sections_records_or_addresses(self):
        text = cdp(body='Version : Original description\n'
            'Entry address(es):\nIPv4 address: 192.0.2.91\n'
            + cdp(name='description-only.example.invalid', body=
                'Entry address(es):\nIPv4 address: 192.0.2.99\n') +
            '--------------------\nadvertisement version: 2\n'
            'Entry address(es):\nIPv4 address: 192.0.2.12\n')
        parsed = parse_xr_cdp(text)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(candidates(parsed, 'cdp'), ['192.0.2.12'])
        self.assertIn('description-only.example.invalid', parsed['rows'][0]['system_description'])

    def test_cdp_description_terminators_are_narrow(self):
        for terminator in ('\n', 'advertisement version: 2\n', 'Duplex: full\n'):
            with self.subTest(terminator=terminator):
                parsed = parse_xr_cdp(cdp(body='Version :\nOriginal description\n' + terminator +
                    'Entry address(es):\nIPv4 address: 192.0.2.12\n'))
                self.assertEqual(candidates(parsed, 'cdp'), ['192.0.2.12'])
        for false_end in ('advertisement version: 3', 'Duplex: maybe', 'Holdtime : 120 sec'):
            with self.subTest(false_end=false_end):
                parsed = parse_xr_cdp(cdp(body='Version :\n' + false_end +
                    '\nEntry address(es):\nIPv4 address: 192.0.2.99\n'))
                self.assertEqual(candidates(parsed, 'cdp'), [])

    def test_no_implicit_xe_or_lldp_snoop_grammar(self):
        for heading in ('Management Address:', 'Management address(es):', 'Entry address(es):'):
            parsed = parse_xr_lldp(lldp(body=heading + '\nIPv4 address: 192.0.2.99\n'))
            self.assertEqual(candidates(parsed, 'lldp'), [])
            self.assertGreater(parsed['unparsed_count'], 0)
        parsed = parse_xr_cdp('Device ID: example.invalid\n'
            'Interface: Gi1/0/1, Port ID (outgoing port): Gi1/0/2\n'
            'Management address(es):\nIP address: 192.0.2.99\n')
        self.assertEqual(parsed['rows'], [])
        parsed = parse_xr_cdp(cdp(body='Entry address(es):\nIP address: 192.0.2.99\n'))
        self.assertEqual(candidates(parsed, 'cdp'), [])

    def test_zero_empty_disabled_and_header_only_are_unknown(self):
        for parser in (parse_xr_lldp, parse_xr_cdp):
            for text in ('', '\n\n', 'Fri Dec 11 12:34:56.789 UTC\n',
                         '% protocol is disabled\n', 'Total entries displayed: 0\n',
                         'Total cdp entries displayed : 0\n'):
                with self.subTest(parser=parser.__name__, text=text):
                    parsed = parser(text)
                    self.assertFalse(parsed['recognized'])
                    self.assertEqual(parsed['rows'], [])
                    self.assertGreater(parsed['unparsed_count'], 0)

    def test_lldp_count_mismatch_repeat_and_late_record_are_diagnostic(self):
        parsed = parse_xr_lldp(lldp() + 'Total entries displayed: 2\n')
        self.assertTrue(parsed['recognized'])
        self.assertTrue(any('count mismatch' in message for message in parsed['unparsed_lines']))
        parsed = parse_xr_lldp(lldp() + 'Total entries displayed: 1\n'
            'Total entries displayed: 1\n' + lldp(body='Management Addresses:\nIPv4 address: 192.0.2.99\n'))
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(candidates(parsed, 'lldp'), [])
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_timestamp_is_optional_leading_single_and_untrusted(self):
        for parser, fixture in ((parse_xr_lldp, lldp), (parse_xr_cdp, cdp)):
            parsed = parser('\nFri Dec 11 12:34:56.789 UTC\n' + fixture())
            self.assertEqual(parsed['unparsed_count'], 0)
            self.assertEqual(parsed['headers'][0]['source_span'], {'start_line': 2, 'end_line': 2})
            self.assertFalse(parsed['headers'][0]['clock_verified'])
            for stamp in ('Fri Dec 11 12:34:56 UTC', 'Fri Dec 32 12:34:56.789 UTC',
                          'Fri Dec 11 25:34:56.789 UTC', 'Fri Dec 11 12:34:56.789 utc'):
                with self.subTest(parser=parser.__name__, stamp=stamp):
                    parsed = parser(stamp + '\n' + fixture())
                    self.assertEqual(parsed['headers'], [])
                    self.assertGreater(parsed['unparsed_count'], 0)
            parsed = parser('Fri Dec 11 12:34:56.789 UTC\nFri Dec 11 12:34:56.789 UTC\n' + fixture())
            self.assertEqual(len(parsed['headers']), 1)
            self.assertGreater(parsed['unparsed_count'], 0)

    def test_control_and_overlong_lines_drop_current_record_before_stripping(self):
        rejected = ('\v', '\f', '\x00', '\x1b[31m', '\x7f', '\u0085', '\u2028',
                    ' ' * (MAX_LINE + 1), '\t' * (MAX_LINE + 1), 'embedded\rtail')
        for parser, fixture, protocol, section in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):')):
            for bad in rejected:
                with self.subTest(protocol=protocol, bad=repr(bad[:20])):
                    parsed = parser(fixture(body=f'{section}\nIPv4 address: 192.0.2.91\n') + bad + '\n'
                        + f'{section}\nIPv4 address: 192.0.2.99\n' + fixture(body=
                            f'{section}\nIPv4 address: 192.0.2.11\n'))
                    self.assertEqual(candidates(parsed, protocol), ['192.0.2.11'])
                    self.assertEqual(len(parsed['rows']), 1)
                    self.assertGreater(parsed['unparsed_count'], 0)

    def test_bad_description_line_cannot_reactivate_description_fields(self):
        for parser, fixture, protocol, section, desc in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:', 'System Description:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):', 'Version :')):
            text = fixture(body=desc + '\nOriginal description\n\v\n')
            text += fixture(body=f'{section}\nIPv4 address: 192.0.2.99\n')
            text += '\n' + fixture(body=f'{section}\nIPv4 address: 192.0.2.11\n')
            parsed = parser(text)
            self.assertEqual(candidates(parsed, protocol), ['192.0.2.11'])

    def test_text_and_line_budgets_reject_whole_output(self):
        for parser in (parse_xr_lldp, parse_xr_cdp):
            for text in (' ' * (MAX_TEXT + 1), '\n' * (MAX_LINES + 1)):
                parsed = parser(text)
                self.assertFalse(parsed['recognized'])
                self.assertEqual(parsed['rows'], [])
                self.assertEqual(parsed['unparsed_count'], 1)

    def test_record_line_budget_drops_record_and_recovers_at_new_header(self):
        text = lldp() + '\n' * MAX_RECORD_LINES + lldp(local='HundredGigE0/0/0/2')
        parsed = parse_xr_lldp(text)
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['local_port'], 'HundredGigE0/0/0/2')
        self.assertGreater(parsed['unparsed_count'], 0)

    def test_record_character_budget_cannot_be_evaded_by_blank_lines(self):
        text = cdp() + ((' ' * 4096) + '\n') * (MAX_RECORD_CHARS // 4096 + 1)
        parsed = parse_xr_cdp(text + cdp(name='recovered.example.invalid'))
        self.assertEqual(len(parsed['rows']), 1)
        self.assertEqual(parsed['rows'][0]['device_id'], 'recovered.example.invalid')

    def test_description_budgets_quarantine_until_a_real_terminator(self):
        for parser, fixture, protocol, section, desc in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:', 'System Description:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):', 'Version :')):
            for body in ('x\n' * (MAX_DESCRIPTION_LINES + 1),
                         ('x' * 2048 + '\n') * (MAX_DESCRIPTION_CHARS // 2048 + 1)):
                with self.subTest(protocol=protocol, body_length=len(body)):
                    text = fixture(body=desc + '\n' + body)
                    text += fixture(body=f'{section}\nIPv4 address: 192.0.2.99\n')
                    text += '\n' + fixture(body=f'{section}\nIPv4 address: 192.0.2.11\n')
                    parsed = parser(text)
                    self.assertEqual(candidates(parsed, protocol), ['192.0.2.11'])

    def test_address_record_budget_withholds_whole_address_set(self):
        for parser, fixture, protocol, section in (
                (parse_xr_lldp, lldp, 'lldp', 'Management Addresses:'),
                (parse_xr_cdp, cdp, 'cdp', 'Entry address(es):')):
            addresses = ''.join(f'IPv4 address: 192.0.2.{n + 1}\n' for n in range(MAX_ADDRESSES + 1))
            parsed = parser(fixture(body=section + '\n' + addresses))
            self.assertTrue(parsed['recognized'])
            self.assertEqual(candidates(parsed, protocol), [])
            self.assertEqual(parsed['rows'][0]['address_observations'], [])
            self.assertTrue(parsed['rows'][0]['addresses_withheld'])

    def test_command_address_budget_keeps_prior_rows_but_withholds_later_addresses(self):
        body = 'Management Addresses:\n' + ('IPv4 address: 192.0.2.11\n' * MAX_ADDRESSES)
        count = MAX_COMMAND_ADDRESSES // MAX_ADDRESSES
        parsed = parse_xr_lldp(lldp(body=body) * count + lldp(body=
            'Management Addresses:\nIPv4 address: 192.0.2.99\n'))
        self.assertEqual(len(parsed['rows']), count + 1)
        self.assertEqual(parsed['rows'][-1]['management_addresses'], [])
        self.assertTrue(parsed['rows'][-1]['addresses_withheld'])
        self.assertEqual(parsed['rows'][0]['management_addresses'], ['192.0.2.11'])

    def test_record_and_diagnostic_limits_are_bounded(self):
        parsed = parse_xr_cdp(cdp() * (MAX_RECORDS + 1))
        self.assertEqual(len(parsed['rows']), MAX_RECORDS)
        self.assertGreater(parsed['unparsed_count'], 0)
        parsed = parse_xr_lldp((('?' * 900) + '\n') * 150)
        self.assertEqual(parsed['unparsed_count'], 150)
        self.assertEqual(len(parsed['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in parsed['unparsed_lines']))

    def test_repeated_legend_headers_cannot_expand_header_retention(self):
        parsed = parse_xr_lldp(('Capability codes:\n' * 200) + lldp())
        self.assertLessEqual(len(parsed['headers']), 3)
        self.assertGreater(parsed['unparsed_count'], 0)


if __name__ == '__main__':
    unittest.main()
