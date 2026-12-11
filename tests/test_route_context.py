"""Authored command-bound named-VRF fixtures and adversarial scope boundaries."""
from dataclasses import FrozenInstanceError, asdict
import unittest

from atlas_collector.contracts import CollectionError, RouteContext
from atlas_collector.routes import parse_routes


def named(name='BLUE'):
    return RouteContext('ipv4', 'vrf', name, 'show ip route vrf ' + name)


def route(prefix='198.51.100.0/24', address='192.0.2.254'):
    return f'O {prefix} [110/20] via {address}, 00:03:12, Gi0/0'


class RouteContextTests(unittest.TestCase):
    def test_default_call_schema_and_explicit_default_are_unchanged(self):
        text = route() + '\n    [110/30] via 192.0.2.253, Gi0/1'
        legacy = parse_routes(text)
        self.assertEqual(legacy, parse_routes(text, context=None))
        self.assertEqual(legacy, parse_routes(text, context=RouteContext(
            'ipv4', 'default', None, 'show ip route')))
        self.assertEqual(set(legacy), {'rows', 'recognized', 'context',
                                      'gateway_observations', 'unparsed_lines', 'unparsed_count'})
        self.assertNotIn('command', legacy['rows'][0])
        self.assertNotIn('context_provenance', legacy['rows'][0])
        self.assertEqual(legacy['context'], {'address_family': 'ipv4',
                                           'routing_table': 'default', 'vrf': None,
                                           'command': 'show ip route'})

    def test_headerless_named_rows_are_bound_to_exact_command(self):
        context = named('Blue-Transit_7')
        text = ('C 192.0.2.0/24 is directly connected, Gi0/0\n'
                'L 192.0.2.10/32 is directly connected, Gi0/0\n' + route())
        result = parse_routes(text, context=context)
        self.assertTrue(result['recognized'])
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['context'], asdict(context))
        self.assertEqual(result['context_provenance'], {
            'basis': 'planned_command', 'observed_context': None, 'fenced_from_line': None})
        self.assertEqual(len(result['rows']), 3)
        for row in result['rows']:
            self.assertEqual((row['address_family'], row['routing_table'], row['vrf']),
                             ('ipv4', 'vrf', 'Blue-Transit_7'))
            self.assertEqual(row['command'], 'show ip route vrf Blue-Transit_7')
            self.assertEqual(row['context_provenance'], {
                'basis': 'planned_command', 'observed_context': None})
            self.assertNotIn('inventory_source', row)
            self.assertTrue(row['complete'])

    def test_identical_bodies_do_not_independently_identify_the_namespace(self):
        body = route()
        default = parse_routes(body)
        blue = parse_routes(body, context=named())
        red = parse_routes(body, context=named('RED'))
        self.assertEqual([r['rows'][0]['vrf'] for r in (default, blue, red)], [None, 'BLUE', 'RED'])
        self.assertIsNone(blue['context_provenance']['observed_context'])
        self.assertIsNone(red['context_provenance']['observed_context'])
        self.assertEqual(blue['rows'][0]['raw_lines'], red['rows'][0]['raw_lines'])

    def test_literal_default_is_a_named_vrf(self):
        result = parse_routes(route(), context=named('default'))
        self.assertEqual(result['context'], {'address_family': 'ipv4', 'routing_table': 'vrf',
                                             'vrf': 'default', 'command': 'show ip route vrf default'})
        self.assertEqual(result['rows'][0]['vrf'], 'default')
        self.assertEqual(result['rows'][0]['routing_table'], 'vrf')
        self.assertIsNone(parse_routes(route())['rows'][0]['vrf'])

    def test_one_exact_matching_heading_is_retained_as_concordance(self):
        context = named('Blue-Transit_7')
        header = 'Routing Table: Blue-Transit_7'
        text = '\n' + header + '\r\n' + route() + '\r\n'
        result = parse_routes(text, context=context)
        self.assertEqual(result['unparsed_count'], 0)
        self.assertTrue(result['recognized'])
        observed = {'routing_table': 'vrf', 'vrf': 'Blue-Transit_7',
                    'source_span': {'start_line': 2, 'end_line': 2},
                    'raw_lines': [header + '\r']}
        row = result['rows'][0]
        self.assertEqual(result['context'], asdict(context))
        self.assertEqual(result['context_provenance'], {
            'basis': 'planned_command', 'observed_context': observed, 'fenced_from_line': None})
        self.assertEqual(row['context_provenance'], {
            'basis': 'planned_command', 'observed_context': observed})
        self.assertEqual(row['source_span'], {'start_line': 3, 'end_line': 3})
        self.assertEqual(row['raw_lines'], [route() + '\r'])
        self.assertNotIn('address_family', observed)

    def test_default_command_never_accepts_even_literal_default_heading(self):
        for header in ('Routing Table: BLUE', 'Routing Table: default'):
            for context in (None, RouteContext('ipv4', 'default', None, 'show ip route')):
                with self.subTest(header=header, context=context):
                    result = parse_routes(header + '\n' + route(), context=context)
                    self.assertEqual(result['rows'], [])
                    self.assertFalse(result['recognized'])
                    self.assertNotIn('context_provenance', result)
        result = parse_routes('Routing Table: default\n' + route(), context=named('default'))
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['rows'][0]['vrf'], 'default')

    def test_matching_heading_after_legend_is_before_route_data(self):
        body = 'Codes: O - OSPF, C - connected\nRouting Table: BLUE\n' + route()
        result = parse_routes(body, context=named())
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(result['rows'][0]['source_span']['start_line'], 3)
        self.assertEqual(result['context_provenance']['observed_context']['source_span']['start_line'], 2)

    def test_late_matching_heading_fences_after_route_prefix_path_or_gateway_data(self):
        for first in (route(), 'O 198.51.100.0/24',
                      '10.0.0.0/24 is subnetted, 1 subnet',
                      '    [110/20] via 192.0.2.1', 'Gateway of last resort is not set'):
            with self.subTest(first=first):
                body = first + '\nRouting Table: BLUE\n' + route('203.0.113.0/24')
                result = parse_routes(body, context=named())
                self.assertEqual([r['prefix'] for r in result['rows']],
                                 ['198.51.100.0/24'] if first == route() else [])
                self.assertEqual(result['context_provenance']['fenced_from_line'], 2)
                self.assertIsNone(result['context_provenance']['observed_context'])
                if result['rows']:
                    self.assertFalse(result['rows'][0]['complete'])

    def test_duplicate_matching_heading_fences_without_resetting_concordance(self):
        header = 'Routing Table: BLUE'
        for middle in ('', route() + '\n'):
            with self.subTest(middle=middle):
                body = header + '\n' + middle + header + '\n' + route('203.0.113.0/24')
                result = parse_routes(body, context=named())
                self.assertEqual([r['prefix'] for r in result['rows']],
                                 ['198.51.100.0/24'] if middle else [])
                self.assertEqual(result['context_provenance']['fenced_from_line'], 3 if middle else 2)
                self.assertEqual(result['context_provenance']['observed_context']['source_span'],
                                 {'start_line': 1, 'end_line': 1})
                if result['rows']:
                    self.assertFalse(result['rows'][0]['complete'])

    def test_context_provenance_does_not_alias_other_observations(self):
        body = 'Routing Table: BLUE\n' + route() + '\n' + route('203.0.113.0/24')
        result = parse_routes(body, context=named())
        result['rows'][0]['context_provenance']['observed_context']['raw_lines'][0] = 'changed'
        result['rows'][0]['context_provenance']['observed_context']['source_span']['start_line'] = 900
        for provenance in (result['context_provenance'], result['rows'][1]['context_provenance']):
            self.assertEqual(provenance['observed_context']['raw_lines'], ['Routing Table: BLUE'])
            self.assertEqual(provenance['observed_context']['source_span']['start_line'], 1)

    def test_context_must_be_exact_immutable_validated_contract(self):
        for context in ({}, asdict(named()), 'BLUE', 'show ip route vrf BLUE', object()):
            with self.subTest(context=repr(context)):
                with self.assertRaises(CollectionError):
                    parse_routes(route(), context=context)

        class DerivedContext(RouteContext):
            pass

        with self.assertRaises(CollectionError):
            parse_routes(route(), context=DerivedContext('ipv4', 'vrf', 'BLUE',
                                                       'show ip route vrf BLUE'))
        context = named()
        with self.assertRaises(FrozenInstanceError):
            context.vrf = 'RED'
        object.__setattr__(context, 'command', 'show ip route vrf RED')
        with self.assertRaises(CollectionError):
            parse_routes(route(), context=context)

    def test_invalid_context_and_command_pairs_never_reach_parsing(self):
        cases = [
            ('ipv6', 'vrf', 'BLUE', 'show ip route vrf BLUE'),
            ('ipv4', 'default', 'default', 'show ip route'),
            ('ipv4', 'vrf', None, 'show ip route'),
            ('ipv4', 'vrf', 'BLUE', 'show ip route'),
            ('ipv4', 'vrf', 'BLUE', 'show ip route vrf blue'),
            ('ipv4', 'vrf', 'BLUE', 'show ip route vrf BLUE summary'),
            ('ipv4', 'vrf', 'BLUE', 'show ip route vrf BLUE\nshow version'),
        ]
        for fields in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(CollectionError):
                    parse_routes(route(), context=RouteContext(*fields))

    def test_unsafe_and_wildcard_names_never_become_contexts(self):
        for name in ('', 'all', 'ALL', 'All', '*', 'BLUE RED', 'BLUE\nRED',
                     '-all', 'BLUE;show', 'BLUE|include', 'BLUE/RED', 'BLUE@RED',
                     'BLUE\t', 'Bl\u00fae', 'b' * 65):
            with self.subTest(name=name):
                with self.assertRaises(CollectionError):
                    named(name)

    def test_command_echo_is_not_a_context_authority(self):
        result = parse_routes('show ip route vrf RED\n' + route(), context=named())
        self.assertEqual(result['rows'], [])
        self.assertEqual(result['context']['vrf'], 'BLUE')
        self.assertEqual(result['context_provenance']['fenced_from_line'], 1)

    def test_next_hop_vrf_is_separate_from_requested_route_vrf(self):
        for annotation in ('(RED)', '(nexthop in vrf RED)'):
            with self.subTest(annotation=annotation):
                result = parse_routes('S 203.0.113.0/24 [1/0] via 192.0.2.1 ' + annotation,
                                      context=named())
                row = result['rows'][0]
                self.assertEqual(row['vrf'], 'BLUE')
                self.assertEqual(row['next_hops'][0]['next_hop_vrf'], 'RED')
                self.assertEqual(row['command'], 'show ip route vrf BLUE')
                self.assertIsNone(row['context_provenance']['observed_context'])

    def test_named_masks_ecmp_raw_lines_and_spans_remain_intact(self):
        body = ('10.0.0.0/24 is subnetted, 1 subnet\n'
                '  O E2 10.1.1.0\n'
                '       [110/40] via 192.0.2.1, 1w2d, Gi0/0\n'
                '       [110/50] via 192.0.2.2, 00:03:12, Gi0/1')
        result = parse_routes(body, context=named())
        row = result['rows'][0]
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(row['prefix'], '10.1.1.0/24')
        self.assertEqual(row['mask_source'], 'subnet_header')
        self.assertEqual(row['mask_source_span'], {'start_line': 1, 'end_line': 1})
        self.assertEqual(row['source_span'], {'start_line': 2, 'end_line': 4})
        self.assertEqual(row['raw_lines'], body.split('\n')[1:])
        self.assertEqual([p['metric'] for p in row['next_hops']], [40, 50])
        self.assertEqual([p['source_span']['start_line'] for p in row['next_hops']], [3, 4])
        self.assertEqual(row['next_hops'][1]['interface'], 'GigabitEthernet0/1')

    def test_named_malformed_route_sibling_does_not_erase_valid_rows(self):
        body = (route() + '\n    [110/20] via 192.0.2.999\n' +
                route('203.0.113.0/24'))
        result = parse_routes(body, context=named())
        self.assertEqual([r['prefix'] for r in result['rows']], ['198.51.100.0/24', '203.0.113.0/24'])
        self.assertEqual([r['complete'] for r in result['rows']], [False, True])
        self.assertIsNone(result['context_provenance']['fenced_from_line'])

    def test_named_duplicate_conflicts_are_retained(self):
        result = parse_routes(route() + '\n' + route(address='192.0.2.253'), context=named())
        self.assertEqual(len(result['rows']), 2)
        self.assertTrue(all(r['duplicate_prefix'] for r in result['rows']))
        self.assertTrue(all(r['conflicting_observation'] for r in result['rows']))
        self.assertEqual(result['unparsed_count'], 2)
        self.assertTrue(all(r['vrf'] == 'BLUE' for r in result['rows']))

    def test_named_malformed_case_conflicting_and_ambiguous_headers_fence(self):
        headings = [
            'Routing Table: RED', 'Routing Table: blue', 'Routing Table: BLUE RED',
            'Routing Table: BLUE, RED', 'Routing Table: ', 'Routing Table BLUE',
            'Routing Table: ' + 'B' * 65, 'routing table: BLUE', 'VRF: BLUE',
            ' Routing Table: BLUE', 'Routing Table: BLUE ', 'Routing  Table: BLUE',
            'Routing Table:  BLUE', 'Routing Table: BLUE (id 1)',
            'IP Route Table for VRF BLUE', 'IPv6 Routing Table', 'Address Family: IPv4',
            'Routing\nTable: BLUE', 'Routing Table:\nBLUE', 'RoutingTable: BLUE',
            'Rout\u0456ng Table: BLUE', 'Routing\u00a0Table: BLUE', '\u202eRouting Table: BLUE',
        ]
        for heading in headings:
            with self.subTest(heading=heading):
                body = heading + '\n' + route() + '\nRouting Table: BLUE\n' + route('203.0.113.0/24')
                result = parse_routes(body, context=named())
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertEqual(result['context']['vrf'], 'BLUE')
                self.assertEqual(result['context_provenance']['fenced_from_line'], 1)

    def test_default_blank_control_and_length_guard_regression(self):
        for bad in ('\v', '\f', '\t', ' ' * 4097):
            with self.subTest(bad=repr(bad[:40])):
                result = parse_routes(route() + '\n' + bad + '\n' + route('203.0.113.0/24'))
                self.assertEqual([r['prefix'] for r in result['rows']], ['198.51.100.0/24'])
                self.assertFalse(result['rows'][0]['complete'])
                self.assertGreater(result['unparsed_count'], 0)
                self.assertNotIn('context_provenance', result)

    def test_named_control_and_whitespace_bounds_are_checked_before_stripping(self):
        for bad in ('\v', '\f', '\t', '\x1e', '\x1b', '\x7f', ' ' * 4097,
                    '\tRouting Table: BLUE', 'Routing\tTable: BLUE', '\rRouting Table: BLUE'):
            with self.subTest(bad=repr(bad[:40])):
                result = parse_routes(bad + '\n' + route(), context=named())
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertEqual(result['context_provenance']['fenced_from_line'], 1)

    def test_named_uncertain_line_retains_only_prior_rows_as_partial(self):
        for bad in ('unknown text', 'Routing Table: RED', 'x' * 4097, '\v'):
            with self.subTest(bad=bad[:40]):
                result = parse_routes(route() + '\n' + bad + '\n' + route('203.0.113.0/24'),
                                      context=named())
                self.assertEqual([r['prefix'] for r in result['rows']], ['198.51.100.0/24'])
                self.assertFalse(result['rows'][0]['complete'])
                self.assertEqual(result['context_provenance']['fenced_from_line'], 2)

    def test_named_empty_legend_and_gateway_only_output_are_unknown(self):
        for body in ('', ' ', '\r\n', 'Codes: C - connected, L - local',
                     'Gateway of last resort is not set', 'Routing Table: BLUE'):
            with self.subTest(body=body):
                result = parse_routes(body, context=named())
                self.assertFalse(result['recognized'])
                self.assertEqual(result['rows'], [])
                self.assertGreater(result['unparsed_count'], 0)

    def test_named_crlf_preserves_exact_route_lines(self):
        text = route() + '\r\n\r\n' + route('203.0.113.0/24') + '\r\n'
        result = parse_routes(text, context=named())
        self.assertEqual(result['unparsed_count'], 0)
        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['rows'][0]['raw_lines'], [route() + '\r'])
        self.assertEqual(result['rows'][1]['source_span'], {'start_line': 3, 'end_line': 3})

    def test_named_record_path_input_and_diagnostic_budgets(self):
        for body in ('x' * 2_000_001, '\n' * 50_001):
            with self.subTest(length=len(body)):
                self.assertEqual(parse_routes(body, context=named())['rows'], [])
        rows = '\n'.join(f'C 10.{i // 256}.{i % 256}.0/24 is directly connected, Gi0/0'
                         for i in range(4100))
        result = parse_routes(rows, context=named())
        self.assertEqual(len(result['rows']), 4096)
        self.assertTrue(any('record limit' in d for d in result['unparsed_lines']))
        paths = route() + ''.join(f'\n    [110/20] via 192.0.2.{i}' for i in range(1, 70))
        result = parse_routes(paths, context=named())
        self.assertEqual(len(result['rows'][0]['next_hops']), 64)
        self.assertFalse(result['rows'][0]['complete'])
        result = parse_routes('\n'.join('unknown ' + 'x' * 600 for _ in range(150)), context=named())
        self.assertEqual(result['unparsed_count'], 150)
        self.assertEqual(len(result['unparsed_lines']), 100)
        self.assertTrue(all(len(line) <= 512 for line in result['unparsed_lines']))


if __name__ == '__main__':
    unittest.main()
