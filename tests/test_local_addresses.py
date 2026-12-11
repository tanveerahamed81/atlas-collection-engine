"""Independent expected outcomes for attributed IPv4 candidate observations."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from atlas_collector.ip_interfaces import parse_ip_interfaces
from atlas_collector.local_addresses import derive_local_addresses
from derivation_support import XE, XR, add_observation, index_for, make_device


NUMBERED = '''Vlan100 is up, line protocol is up
  Internet address is 198.51.100.17/24
  Secondary address 203.0.113.9 255.255.255.0
  VPN Routing/Forwarding "blue"
'''


def fixture(body=NUMBERED, *, identity=None):
    device = make_device(identity)
    parsed = parse_ip_interfaces(body)
    status = 'success' if parsed['recognized'] and not parsed['unparsed_count'] else 'partial_parse'
    add_observation(device, 'ip_interfaces', 'show ip interface', 'ip_interfaces', parsed['rows'],
                    status=status, unparsed_count=parsed['unparsed_count'], text=body)
    return device


def derive(device):
    return derive_local_addresses(device['fingerprint'], index_for(device))


def record(device):
    return next(row for row in device['commands'] if row['key'] == 'ip_interfaces')


def fact(device):
    return device['facts']['ip_interfaces']['rows'][0]


class LocalAddressModelTests(unittest.TestCase):
    def test_address_and_context_fields_have_distinct_exact_capture_spans(self):
        device = fixture()
        result = derive(device)
        self.assertEqual((result['key'], result['status']), ('local_addresses', 'complete'))
        self.assertEqual(result['network_commands_added'], 0)
        self.assertFalse(result['eligible_for_correlation'])
        row, = result['rows']
        self.assertEqual(row['sources']['ip_interfaces']['source_span'], {'start_line': 1, 'end_line': 4})
        self.assertEqual(row['routing_context']['source']['source_span'], {'start_line': 4, 'end_line': 4})
        self.assertEqual(row['routing_context']['name'], 'blue')
        for address, number in zip(row['addresses'], (2, 3)):
            source = address['source']
            self.assertEqual(source['source_span'], {'start_line': number, 'end_line': number})
            self.assertEqual(source['command'], 'show ip interface')
            self.assertEqual(source['line_rule'], 'lf')
            self.assertEqual(source['sha256'], record(device)['attempts'][0]['sha256'])
            self.assertEqual(source['row_index'], 0)
            self.assertFalse(address['eligible_for_correlation'])
        self.assertEqual(result['counts']['addresses'], 2)
        self.assertEqual((result['counts']['primary'], result['counts']['secondary']), (1, 1))

    def test_unknown_vrf_is_complete_observation_without_default_identity(self):
        result = derive(fixture(NUMBERED.replace('  VPN Routing/Forwarding "blue"\n', '')))
        self.assertEqual(result['status'], 'complete')
        row, = result['rows']
        self.assertEqual(row['routing_context'], {'state': 'unknown', 'name': None})
        self.assertEqual(result['counts']['unknown_context'], 1)
        self.assertEqual(len(row['addresses']), 2)
        self.assertTrue(row['candidate_only'])

    def test_tunnel_scope_does_not_set_interface_scope(self):
        result = derive(fixture(NUMBERED.replace('VPN Routing/Forwarding "blue"',
                                                 'Tunnel VPN Routing/Forwarding "transport"')))
        row, = result['rows']
        self.assertEqual(row['routing_context']['state'], 'unknown')
        self.assertEqual(row['tunnel_context']['name'], 'transport')
        self.assertEqual(result['status'], 'complete')

    def test_same_address_in_distinct_named_vrfs_remains_distinct(self):
        body = NUMBERED + NUMBERED.replace('Vlan100', 'Vlan200').replace('"blue"', '"red"')
        result = derive(fixture(body))
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['counts']['addresses'], 4)
        self.assertEqual(result['counts']['ambiguous_candidates'], 0)
        self.assertEqual([r['routing_context']['name'] for r in result['rows']], ['blue', 'red'])

    def test_same_address_in_same_context_is_ambiguous_without_winner(self):
        body = NUMBERED + NUMBERED.replace('Vlan100', 'Vlan200')
        result = derive(fixture(body))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['counts']['ambiguous_candidates'], 4)
        self.assertEqual({a['state'] for r in result['rows'] for a in r['addresses']}, {'ambiguous'})
        self.assertIn('ambiguous_address_in_context', result['reason_counts'])

    def test_unknown_context_overlap_is_not_assigned_to_named_or_default_vrf(self):
        body = NUMBERED + NUMBERED.replace('Vlan100', 'Vlan200').replace('  VPN Routing/Forwarding "blue"\n', '')
        result = derive(fixture(body))
        self.assertEqual(result['counts']['addresses'], 4)
        self.assertEqual(result['counts']['ambiguous_candidates'], 4)
        self.assertEqual(result['reason_counts']['address_scope_overlap_unknown'], 4)
        self.assertEqual(result['rows'][1]['routing_context'], {'state': 'unknown', 'name': None})

    def test_borrowed_reference_never_enters_owned_address_collisions(self):
        body = ('Loopback0 is up, line protocol is up\n  Internet address is 192.0.2.1/32\n'
                'Tunnel1 is up, line protocol is up\n'
                '  Interface is unnumbered. Using address of Loopback0 (192.0.2.1)\n')
        result = derive(fixture(body))
        self.assertEqual(result['status'], 'complete')
        self.assertEqual((result['counts']['addresses'], result['counts']['unnumbered']), (1, 1))
        self.assertEqual(result['counts']['ambiguous_candidates'], 0)
        row = result['rows'][1]
        self.assertEqual(row['addresses'], [])
        self.assertFalse(row['unnumbered']['ownership'])
        self.assertEqual(row['unnumbered']['source']['source_span'], {'start_line': 4, 'end_line': 4})

    def test_disabled_and_unobserved_have_distinct_empty_address_reasons(self):
        body = ('Vlan1 is up, line protocol is up\n'
                'GigabitEthernet1/0/2 is up, line protocol is up\n'
                '  Internet protocol processing disabled\n')
        result = derive(fixture(body))
        self.assertEqual(result['status'], 'complete')
        self.assertEqual([r['ip_processing'] for r in result['rows']], ['unobserved', 'disabled'])
        self.assertEqual(result['rows'][1]['sources']['ip_processing']['source_span'],
                         {'start_line': 3, 'end_line': 3})

    def test_partial_parse_retains_only_explicit_partial_candidates(self):
        result = derive(fixture(NUMBERED + '  Unknown ancillary setting\n'))
        self.assertEqual(result['status'], 'partial')
        row, = result['rows']
        self.assertEqual(row['status'], 'partial')
        self.assertEqual(len(row['addresses']), 2)
        self.assertTrue(row['candidate_only'])
        self.assertFalse(row['eligible_for_correlation'])
        self.assertEqual(result['dependencies'][0]['state'], 'partial')

    def test_duplicate_interface_records_withhold_all_address_owners(self):
        result = derive(fixture(NUMBERED + NUMBERED))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['counts']['addresses'], 0)
        self.assertTrue(all('ambiguous_interface_record' in r['diagnostics'] for r in result['rows']))

    def test_withheld_duplicate_interface_remains_in_collision_denominator(self):
        body = ('Vlan10 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                '  VPN Routing/Forwarding "blue"\n'
                'Gi1 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                '  VPN Routing/Forwarding "blue"\n'
                'Gi1 is up, line protocol is up\n'
                '  Internet address is 192.0.2.11/24\n'
                '  VPN Routing/Forwarding "blue"\n')
        result = derive(fixture(body))
        self.assertEqual([len(row['addresses']) for row in result['rows']], [1, 0, 0])
        candidate, = result['rows'][0]['addresses']
        self.assertEqual((candidate['state'], candidate['reason']),
                         ('ambiguous', 'ambiguous_address_in_context'))
        self.assertEqual(result['counts']['ambiguous_candidates'], 1)
        self.assertFalse(candidate['eligible_for_correlation'])

    def test_withheld_unknown_scope_competitor_cannot_be_filtered_to_unique_owner(self):
        body = ('Vlan10 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                '  VPN Routing/Forwarding "blue"\n'
                'Gi1 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                'Gi1 is up, line protocol is up\n'
                '  Internet address is 192.0.2.11/24\n')
        result = derive(fixture(body))
        self.assertEqual([len(row['addresses']) for row in result['rows']], [1, 0, 0])
        candidate, = result['rows'][0]['addresses']
        self.assertEqual((candidate['state'], candidate['reason']),
                         ('ambiguous', 'address_scope_overlap_unknown'))
        self.assertEqual(result['rows'][0]['routing_context']['name'], 'blue')

    def test_available_conflicted_candidates_also_remain_in_collision_denominator(self):
        body = ('Vlan10 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                '  VPN Routing/Forwarding "blue"\n'
                'Vlan20 is up, line protocol is up\n'
                '  Internet address is 192.0.2.10/24\n'
                '  VPN Routing/Forwarding "blue"\n')
        device = fixture(body)
        device['facts']['ip_interfaces']['rows'][1]['conflicting_fields'] = ['addresses']
        result = derive(device)
        self.assertEqual([len(row['addresses']) for row in result['rows']], [1, 0])
        self.assertEqual(result['rows'][0]['addresses'][0]['state'], 'ambiguous')
        self.assertEqual(result['counts']['ambiguous_candidates'], 1)

    def test_conflicting_context_is_not_a_selected_vrf(self):
        result = derive(fixture(NUMBERED + '  VPN Routing/Forwarding "red"\n'))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['rows'][0]['routing_context'], {'state': 'conflicting', 'name': None})
        self.assertEqual(len(result['rows'][0]['addresses']), 2)

    def test_disabled_or_borrowed_conflict_cannot_resurrect_numbered_values(self):
        for tail in ('  Internet protocol processing disabled\n',
                     '  Interface is unnumbered. Using Loopback0 (192.0.2.1)\n'):
            result = derive(fixture(NUMBERED + tail))
            self.assertEqual(result['status'], 'partial')
            self.assertEqual(result['counts']['addresses'], 0)

    def test_failed_command_cannot_promote_stale_facts(self):
        for status in ('timeout', 'unsupported', 'parse_unknown', 'transport_error'):
            with self.subTest(status=status):
                device = fixture()
                record(device)['status'] = status
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['rows'], [])

    def test_capture_namespace_command_and_attempt_mismatches_block(self):
        mutations = [('snapshot_id', 'f' * 32), ('address', '192.0.2.2'), ('attempt', 2),
                     ('command', 'show interfaces'), ('ordinal', 1),
                     ('sha256', 'invalid'), ('raw_path', '../foreign')]
        for key, value in mutations:
            with self.subTest(key=key):
                device = fixture()
                record(device)['attempts'][0][key] = value
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['rows'], [])

    def test_partial_metadata_mismatch_and_duplicate_command_block(self):
        device = fixture()
        record(device)['parse_diagnostics']['unparsed_count'] = 1
        self.assertEqual(derive(device)['status'], 'blocked')
        device = fixture()
        device['commands'].append(deepcopy(record(device)))
        self.assertEqual(derive(device)['status'], 'blocked')

    def test_missing_or_wrong_source_spans_withhold_entire_input(self):
        for span in (None, {}, {'start_line': 0, 'end_line': 3},
                     {'start_line': 1, 'end_line': 99}):
            with self.subTest(span=span):
                device = fixture(NUMBERED + NUMBERED.replace('Vlan100', 'Vlan200').replace('"blue"', '"red"'))
                device['facts']['ip_interfaces']['rows'][1]['source_span'] = span
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['rows'], [])

    def test_address_point_must_be_within_own_record_not_only_command(self):
        device = fixture(NUMBERED + NUMBERED.replace('Vlan100', 'Vlan200').replace('"blue"', '"red"'))
        device['facts']['ip_interfaces']['rows'][1]['addresses'][0]['source_line'] = 2
        result = derive(device)
        self.assertEqual(result['reason'], 'invalid_address_source_attribution')
        self.assertEqual(result['rows'], [])

    def test_context_borrowed_and_disabled_sources_are_validated(self):
        for field in ('routing_context', 'tunnel_context', 'unnumbered', 'ip_processing_source_line'):
            with self.subTest(field=field):
                body = NUMBERED
                if field == 'tunnel_context':
                    body += '  Tunnel VPN Routing/Forwarding "transport"\n'
                elif field == 'unnumbered':
                    body = 'Tunnel1 is up, line protocol is up\n  Interface is unnumbered. Using (192.0.2.1)\n'
                elif field == 'ip_processing_source_line':
                    body = 'Vlan1 is up, line protocol is up\n  Internet protocol processing disabled\n'
                device = fixture(body)
                if field == 'ip_processing_source_line':
                    fact(device)[field] = 99
                else:
                    fact(device)[field]['source_line'] = 99
                self.assertEqual(derive(device)['status'], 'blocked')

    def test_typed_field_and_global_budget_failures_withhold_all_rows(self):
        mutations = [lambda r: r.update(addresses='bad'),
                     lambda r: r.update(complete=1),
                     lambda r: r.update(conflicting_fields='addresses'),
                     lambda r: r.update(diagnostics=['x' * 129]),
                     lambda r: r.update(duplicate_interface='true'),
                     lambda r: r['addresses'][0].update(prefix_length=True),
                     lambda r: r['addresses'][0].update(family=True),
                     lambda r: r['addresses'][0].update(address='256.0.0.1'),
                     lambda r: r['addresses'][0].update(network='198.51.100.17/24'),
                     lambda r: r['routing_context'].update(name=' blue'),
                     lambda r: r['routing_context'].update(name='bl\u200bue')]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                device = fixture()
                mutate(fact(device))
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['rows'], [])
        for constant in ('MAX_ADDRESSES_PER_ROW', 'MAX_TOTAL_ADDRESSES'):
            with patch('atlas_collector.local_addresses.' + constant, 1):
                result = derive(fixture())
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['rows'], [])

    def test_injected_duplicate_primary_or_address_withholds_record_candidates(self):
        device = fixture()
        fact(device)['addresses'][1]['role'] = 'primary'
        result = derive(device)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['rows'][0]['addresses'], [])

    def test_empty_recognized_fixture_does_not_become_ownership_success(self):
        device = fixture()
        device['facts']['ip_interfaces']['rows'] = []
        result = derive(device)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['reason'], 'no_local_interface_observations')

    def test_identity_admission_does_not_guess_platform_or_release(self):
        identities = [XR, {}, None, {**XE, 'confidence': 'unknown'}, {**XE, 'version': '99.9.9'}]
        for identity in identities:
            with self.subTest(identity=identity):
                result = derive_local_addresses(identity, index_for(fixture()))
                self.assertEqual(result['status'], 'not_applicable')
                self.assertEqual(result['rows'], [])
                self.assertEqual(result['dependencies'], [])

    def test_pure_model_is_deterministic_no_io_and_has_no_mutable_input_aliases(self):
        device = fixture()
        original = deepcopy(device)
        with patch('builtins.open', side_effect=AssertionError('unexpected file I/O')), \
             patch('socket.socket', side_effect=AssertionError('unexpected network I/O')):
            first = derive(device)
            self.assertEqual(first, derive(device))
        self.assertEqual(device, original)
        first['rows'][0]['addresses'][0]['source']['source_span']['start_line'] = 999
        first['rows'][0]['routing_context']['name'] = 'mutated'
        first['rows'][0]['sources']['ip_interfaces']['source_span']['end_line'] = 999
        first['dependencies'][0]['capture']['sha256'] = 'mutated'
        self.assertEqual(device, original)
        self.assertEqual(derive(device)['status'], 'complete')


if __name__ == '__main__':
    unittest.main()
