"""Original synthetic default-IPv4 route records and hostile boundary probes."""
import unittest

from atlas_collector.routes import parse_routes


def route(prefix='198.51.100.0/24', address='192.0.2.254', code='O', metric=20):
    return f'{code} {prefix} [110/{metric}] via {address}, 00:03:12, Gi0/0'


class RouteParserTests(unittest.TestCase):
    def test_default_context_and_multipath(self):
        text = ('Codes: L - local, C - connected, S - static, O - OSPF\n'
                '       IA - OSPF inter area, E2 - OSPF external type 2\n'
                'Gateway of last resort is 192.0.2.1 to network 0.0.0.0\n\n'
                'S* 0.0.0.0/0 [1/0] via 192.0.2.1\n'
                'C 192.0.2.0/24 is directly connected, Gi0/0\n'
                'L 192.0.2.10/32 is directly connected, Gi0/0\n' + route() + '\n'
                '    [110/30] via 192.0.2.253, 00:03:12, Gi0/1\n')
        result = parse_routes(text)
        self.assertTrue(result['recognized'])
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['context'], {'address_family': 'ipv4', 'routing_table': 'default',
                                             'vrf': None, 'command': 'show ip route'})
        self.assertEqual(len(result['rows']), 4)
        for row in result['rows']:
            self.assertEqual((row['address_family'], row['routing_table'], row['vrf']),
                             ('ipv4', 'default', None))
            self.assertTrue(row['complete'])
        self.assertEqual([p['metric'] for p in result['rows'][-1]['next_hops']], [20, 30])
        self.assertEqual(result['rows'][0]['next_hops'][0]['interface'], None)
        self.assertTrue(result['rows'][0]['candidate_default'])
        self.assertEqual(result['rows'][2]['protocol'], 'local')
        self.assertNotIn('discovery_candidates', result)

    def test_missing_path_fields_stay_unknown(self):
        result = parse_routes('C 192.0.2.0/24 is directly connected, Gi0/0')
        path = result['rows'][0]['next_hops'][0]
        for key in ('address', 'administrative_distance', 'metric', 'age_raw', 'next_hop_vrf'):
            self.assertIsNone(path[key])
        self.assertEqual(path['interface_raw'], 'Gi0/0')
        self.assertEqual(path['interface'], 'GigabitEthernet0/0')

    def test_wrapped_prefix_keeps_exact_raw_and_spans(self):
        first = '  O E2 203.0.113.0/24'
        second = '       [110/40] via 192.0.2.1, 1w2d, Gi0/0'
        result = parse_routes(first + '\n' + second)
        row = result['rows'][0]
        self.assertEqual(row['raw_lines'], [first, second])
        self.assertEqual(row['source_span'], {'start_line': 1, 'end_line': 2})
        self.assertEqual(row['next_hops'][0]['source_span'], {'start_line': 2, 'end_line': 2})
        self.assertEqual(row['next_hops'][0]['raw_lines'], [second])
        self.assertEqual(row['next_hops'][0]['age_raw'], '1w2d')
        self.assertNotIn('age_seconds', row['next_hops'][0])
        self.assertEqual(row['protocol_detail'], 'E2')

    def test_wrapped_direct_clause(self):
        result = parse_routes('C 192.0.2.0/24\n    is directly connected, GigabitEthernet0/0')
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['rows'][0]['next_hops'][0]['kind'], 'connected')

    def test_attached_protocol_detail(self):
        for code in ('O*E2', 'O* E2', 'OE2'):
            with self.subTest(code=code):
                row = parse_routes(route('0.0.0.0/0', code=code))['rows'][0]
                self.assertEqual(row['protocol_detail'], 'E2')
                self.assertEqual(row['candidate_default'], '*' in code)

    def test_protocol_case_preserves_local_and_lisp_distinction(self):
        rows = parse_routes('L 192.0.2.1/32 is directly connected, Lo1\n' +
                            route('203.0.113.0/24', code='l'))['rows']
        self.assertEqual([r['protocol'] for r in rows], ['local', 'lisp'])

    def test_summary_and_interface_only_paths(self):
        result = parse_routes('D 10.0.0.0/8 is a summary, 2d3h, Null0\n'
                              'S 203.0.113.0/24 [1/0], Gi0/1')
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual([r['next_hops'][0]['kind'] for r in result['rows']], ['summary', 'interface'])
        self.assertIsNone(result['rows'][0]['next_hops'][0]['address'])

    def test_leaked_next_hop_context_never_changes_default_route_context(self):
        for annotation in ('(BLUE)', '(nexthop in vrf BLUE)'):
            with self.subTest(annotation=annotation):
                row = parse_routes(f'S 203.0.113.0/24 [1/0] via 192.0.2.1 {annotation}')['rows'][0]
                self.assertEqual(row['next_hops'][0]['next_hop_vrf'], 'BLUE')
                self.assertEqual(row['routing_table'], 'default')
                self.assertIsNone(row['vrf'])

    def test_direct_next_hop_vrf_before_or_after_interface(self):
        for body in ('is directly connected (BLUE), Gi0/1',
                     'is directly connected, Gi0/1 (nexthop in vrf BLUE)'):
            with self.subTest(body=body):
                row = parse_routes('C 203.0.113.0/24 ' + body)['rows'][0]
                self.assertEqual(row['next_hops'][0]['next_hop_vrf'], 'BLUE')

    def test_gateway_summaries_are_not_route_rows_or_empty_success(self):
        for line in ('Gateway of last resort is 192.0.2.1 to network 0.0.0.0',
                     'Gateway of last resort is not set', 'Default gateway is 192.0.2.1'):
            with self.subTest(line=line):
                result = parse_routes(line)
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertEqual(len(result['gateway_observations']), 1)
                self.assertGreater(result['unparsed_count'], 0)

    def test_header_only_and_empty_are_unknown(self):
        for text in ('', ' ', 'Codes: C - connected, L - local', 'No routes found'):
            with self.subTest(text=text):
                result = parse_routes(text)
                self.assertFalse(result['recognized'])
                self.assertGreater(result['unparsed_count'], 0)

    def test_explicit_non_variable_group_supplies_child_mask(self):
        result = parse_routes('10.0.0.0/24 is subnetted, 2 subnets\n'
                              'C 10.1.1.0 is directly connected, Gi0/0\n'
                              'C 10.2.2.0 is directly connected, Gi0/1')
        self.assertEqual([r['prefix'] for r in result['rows']], ['10.1.1.0/24', '10.2.2.0/24'])
        self.assertEqual(result['unparsed_count'], 0)
        for row in result['rows']:
            self.assertEqual(row['mask_source'], 'subnet_header')
            self.assertEqual(row['mask_source_span'], {'start_line': 1, 'end_line': 1})

    def test_variable_group_does_not_supply_a_child_mask(self):
        result = parse_routes('10.0.0.0/8 is variably subnetted, 2 subnets, 2 masks\n'
                              'C 10.1.1.0 is directly connected, Gi0/0\n'
                              'C 10.2.2.0/24 is directly connected, Gi0/1')
        self.assertEqual([r['prefix'] for r in result['rows']], ['10.2.2.0/24'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_no_classful_or_abbreviated_mask_guessing(self):
        for line in ('C 10.0.0.0 is directly connected, Gi0/0',
                     'C 10/8 is directly connected, Gi0/0',
                     'C 10.0/16 is directly connected, Gi0/0'):
            with self.subTest(line=line):
                self.assertEqual(parse_routes(line)['rows'], [])

    def test_masks_do_not_cross_blank_unknown_or_malformed_records(self):
        for barrier in ('', 'unknown text', 'O 203.0.113.0/99 [110/2] via 192.0.2.1',
                        '       [110/2] via 192.0.2.1'):
            with self.subTest(barrier=barrier):
                text = ('10.0.0.0/24 is subnetted, 2 subnets\n' + barrier + '\n'
                        'C 10.2.2.0 is directly connected, Gi0/0')
                self.assertEqual(parse_routes(text)['rows'], [])

    def test_explicit_mask_overrides_group_mask(self):
        row = parse_routes('10.0.0.0/24 is subnetted, 1 subnet\n'
                           'C 10.1.0.0/16 is directly connected, Gi0/0')['rows'][0]
        self.assertEqual(row['prefix'], '10.1.0.0/16')
        self.assertEqual(row['mask_source'], 'explicit')

    def test_dotted_masks_require_contiguous_network_masks(self):
        row = parse_routes('C 192.0.2.0 255.255.255.0 is directly connected, Gi0/0')['rows'][0]
        self.assertEqual(row['prefix'], '192.0.2.0/24')
        self.assertEqual(row['prefix_raw'], '192.0.2.0 255.255.255.0')
        for mask in ('255.0.255.0', '0.0.0.255', '255.255.255.999'):
            with self.subTest(mask=mask):
                self.assertEqual(parse_routes(f'C 192.0.2.0 {mask} is directly connected, Gi0/0')['rows'], [])

    def test_dotted_mask_header_and_zero_prefix_length(self):
        result = parse_routes('10.0.0.0 255.255.255.0 is subnetted, 1 subnet\n'
                              'C 10.1.1.0 is directly connected, Gi0/0\n'
                              'S* 0.0.0.0/0 [1/0] via 192.0.2.1')
        self.assertEqual([r['prefix_length'] for r in result['rows']], [24, 0])

    def test_invalid_prefixes_are_rejected_without_changing_valid_siblings(self):
        for prefix in ('300.0.0.0/8', '192.0.2.1/24', '192.00.2.0/24',
                       '192.0.2.0/33', '192.0.2.0/99999999999999999999999'):
            with self.subTest(prefix=prefix):
                result = parse_routes(route(prefix) + '\n' + route('203.0.113.0/24'))
                self.assertEqual([r['prefix'] for r in result['rows']], ['203.0.113.0/24'])
                self.assertGreater(result['unparsed_count'], 0)

    def test_invalid_next_hop_cannot_become_an_empty_valid_route(self):
        for address in ('192.0.2.999', '192.00.2.1', '2001:db8::1', 'unknown'):
            with self.subTest(address=address):
                result = parse_routes(route(address=address))
                self.assertEqual(result['rows'], [])
                self.assertFalse(result['recognized'])

    def test_numeric_bounds(self):
        for distance_metric in ('256/0', '1/4294967296', '-1/2', '1/-2', '999999999999999999/2'):
            with self.subTest(distance_metric=distance_metric):
                self.assertEqual(parse_routes(f'S 203.0.113.0/24 [{distance_metric}] via 192.0.2.1')['rows'], [])
        row = parse_routes('S 203.0.113.0/24 [255/4294967295] via 192.0.2.1')['rows'][0]
        self.assertEqual(row['next_hops'][0]['metric'], 4294967295)

    def test_unknown_interface_age_and_extra_tokens_do_not_look_complete(self):
        for tail in (', garbage42', ', 99:99:99, Gi0/0', ', not-an-age, Gi0/0',
                     ', Gi0/0, unsupported', ' unresolved', ', Gi0/0 (BLUE)'):
            with self.subTest(tail=tail):
                self.assertEqual(parse_routes('O 203.0.113.0/24 [110/2] via 192.0.2.1' + tail)['rows'], [])

    def test_no_implicit_next_hop_ad_metric_or_prefix_inheritance(self):
        result = parse_routes(route() + '\n    via 192.0.2.253, Gi0/1\n'
                              '    [110/20] via 192.0.2.252, Gi0/2')
        self.assertEqual(len(result['rows']), 1)
        self.assertEqual(len(result['rows'][0]['next_hops']), 1)
        self.assertFalse(result['rows'][0]['complete'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_malformed_continuation_retains_prior_path_as_partial(self):
        result = parse_routes(route() + '\n    [110/2] via 192.0.2.999\n'
                              '    [110/2] via 192.0.2.253\n' + route('203.0.113.0/24'))
        self.assertEqual(len(result['rows']), 2)
        self.assertFalse(result['rows'][0]['complete'])
        self.assertEqual(len(result['rows'][0]['next_hops']), 1)
        self.assertEqual(result['rows'][0]['source_span'], {'start_line': 1, 'end_line': 1})
        self.assertTrue(result['rows'][1]['complete'])

    def test_unknown_and_blank_barriers_break_multipath(self):
        for barrier in ('unknown text', ''):
            with self.subTest(barrier=barrier):
                result = parse_routes(route() + '\n' + barrier + '\n    [110/20] via 192.0.2.253')
                self.assertEqual(len(result['rows'][0]['next_hops']), 1)
                self.assertGreater(result['unparsed_count'], 0)

    def test_missing_wrapped_path_does_not_absorb_next_route(self):
        result = parse_routes('O 198.51.100.0/24\n' + route('203.0.113.0/24'))
        self.assertEqual([r['prefix'] for r in result['rows']], ['203.0.113.0/24'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_all_explicit_table_headers_stickily_fence_default_context(self):
        for heading in ('Routing Table: BLUE', 'Routing Table: default', 'VRF: RED',
                        'IPv6 Routing Table', 'IP Route Table for VRF BLUE', 'Address Family: IPv6'):
            with self.subTest(heading=heading):
                result = parse_routes(route() + '\n' + heading + '\n' + route('203.0.113.0/24') +
                                      '\nRouting Table: default\n' + route('10.0.0.0/8'))
                self.assertEqual([r['prefix'] for r in result['rows']], ['198.51.100.0/24'])
                self.assertFalse(result['rows'][0]['complete'])
                self.assertGreater(result['unparsed_count'], 0)

    def test_named_context_at_start_never_yields_default_rows(self):
        result = parse_routes('Routing Table: BLUE\n' + route())
        self.assertFalse(result['recognized'])
        self.assertEqual(result['rows'], [])

    def test_malformed_context_headers_cannot_bypass_sticky_fence(self):
        for heading in ('\tRouting Table: BLUE', 'Routing\tTable: BLUE',
                        'Routing Table: ' + 'b' * 4100,
                        'Routing\x1eTable: BLUE', 'Routing\vTable: BLUE',
                        '\x1bRouting Table: BLUE'):
            with self.subTest(heading=heading[:50]):
                result = parse_routes(heading + '\n' + route())
                self.assertEqual(result['rows'], [])
                self.assertFalse(result['recognized'])

    def test_crlf_records_preserve_raw_content(self):
        text = route() + '\r\n' + route('203.0.113.0/24') + '\r\n'
        result = parse_routes(text)
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['rows'][0]['raw_lines'], [route() + '\r'])

    def test_unknown_protocol_and_bad_details_are_diagnosed(self):
        for code in ('Q', 'O ZZ', 'C E2', 'O**', 'O+'):
            with self.subTest(code=code):
                result = parse_routes(route(code=code))
                self.assertEqual(result['rows'], [])
                self.assertGreater(result['unparsed_count'], 0)

    def test_possibly_down_route_is_not_a_connected_fact(self):
        result = parse_routes('C 192.0.2.0/24 is possibly down, routing via Gi0/0')
        self.assertEqual(result['rows'], [])
        self.assertGreater(result['unparsed_count'], 0)

    def test_duplicate_prefix_observations_retained_and_diagnosed(self):
        result = parse_routes(route() + '\n' + route())
        self.assertEqual(len(result['rows']), 2)
        self.assertTrue(all(row['duplicate_prefix'] for row in result['rows']))
        self.assertFalse(any(row.get('conflicting_observation') for row in result['rows']))

    def test_conflicting_prefix_observations_have_no_silent_winner(self):
        result = parse_routes(route() + '\n' + route(address='192.0.2.253'))
        self.assertEqual(len(result['rows']), 2)
        self.assertTrue(all(row['conflicting_observation'] for row in result['rows']))
        self.assertEqual([r['next_hops'][0]['address'] for r in result['rows']],
                         ['192.0.2.254', '192.0.2.253'])

    def test_duplicate_and_conflicting_next_hops_are_retained_as_partial(self):
        for metric in (20, 30):
            with self.subTest(metric=metric):
                result = parse_routes(route() + f'\n    [110/{metric}] via 192.0.2.254, Gi0/0')
                row = result['rows'][0]
                self.assertEqual(len(row['next_hops']), 2)
                self.assertTrue(all(p['duplicate_path'] for p in row['next_hops']))
                self.assertFalse(row['complete'])
                self.assertEqual(row['next_hops'][1].get('conflicting_observation', False), metric != 20)

    def test_invalid_vrf_annotation_does_not_override_context(self):
        for annotation in ('(nexthop in vrf bad name)', '(BLUE', '(BLUE) (RED)'):
            with self.subTest(annotation=annotation):
                result = parse_routes('S 203.0.113.0/24 [1/0] via 192.0.2.1 ' + annotation)
                self.assertEqual(result['rows'], [])

    def test_path_limit_marks_row_partial_and_retains_first_64(self):
        text = route() + ''.join(f'\n    [110/20] via 192.0.2.{i}' for i in range(1, 70))
        result = parse_routes(text)
        self.assertEqual(len(result['rows'][0]['next_hops']), 64)
        self.assertEqual(len(result['rows'][0]['raw_lines']), 64)
        self.assertFalse(result['rows'][0]['complete'])
        self.assertGreater(result['unparsed_count'], 0)

    def test_row_limit_diagnoses_omissions(self):
        text = '\n'.join(f'C 10.{i // 256}.{i % 256}.0/24 is directly connected, Gi0/0'
                         for i in range(4100))
        result = parse_routes(text)
        self.assertEqual(len(result['rows']), 4096)
        self.assertTrue(any('record limit' in x for x in result['unparsed_lines']))

    def test_diagnostic_budget_keeps_total_count(self):
        result = parse_routes('\n'.join('nonsense ' + str(i) + 'x' * 600 for i in range(150)))
        self.assertEqual(result['unparsed_count'], 150)
        self.assertEqual(len(result['unparsed_lines']), 100)
        self.assertTrue(all(len(x) <= 512 for x in result['unparsed_lines']))

    def test_input_and_line_budgets(self):
        for text in ('x' * 2_000_001, '\n' * 50_001, 'x' * 4097):
            with self.subTest(size=len(text)):
                result = parse_routes(text)
                self.assertEqual(result['rows'], [])
                self.assertFalse(result['recognized'])
                self.assertGreater(result['unparsed_count'], 0)

    def test_control_character_breaks_record_ownership(self):
        result = parse_routes(route() + '\n    \x1b[110/20] via 192.0.2.253\n'
                              '    [110/20] via 192.0.2.252')
        self.assertEqual(len(result['rows'][0]['next_hops']), 1)
        self.assertFalse(result['rows'][0]['complete'])

    def test_gateway_budget_and_invalid_gateway(self):
        result = parse_routes(('Gateway of last resort is not set\n' * 20) +
                              'Gateway of last resort is 192.0.2.999 to network 0.0.0.0')
        self.assertEqual(len(result['gateway_observations']), 16)
        self.assertEqual(result['rows'], [])
        self.assertGreater(result['unparsed_count'], 0)


if __name__ == '__main__':
    unittest.main()
