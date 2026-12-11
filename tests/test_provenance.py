from copy import deepcopy
import hashlib
import unittest

from atlas_collector.contracts import CollectionError
from atlas_collector.provenance import ObservationIndex, _body_lines
from derivation_support import (SID, TOKEN, ADDRESS, ATTEMPT, add_observation,
                                capture, index_for, make_device)


class ObservationAttributionTests(unittest.TestCase):
    def fixture(self):
        device = make_device()
        row = {'interface': 'Gi1/0/1', 'oper_state': 'up',
               'source_lines': {'start': 2, 'end': 3}}
        record = add_observation(device, 'interfaces', 'show interfaces', 'interfaces',
                                 [row], text='Header\nInterface fixture\nObserved field\n')
        return device, record

    def read(self, device):
        return index_for(device).get('interfaces', commands=('show interfaces',), parser='interfaces')

    def test_valid_input_has_exact_capture_and_row_source(self):
        device, record = self.fixture()
        value = self.read(device)
        self.assertEqual((value.state, value.reason, len(value.rows)), ('observed', 'attributed', 1))
        source = value.source(0)
        self.assertEqual(source['sha256'], record['attempts'][0]['sha256'])
        self.assertEqual(source['source_span'], {'start_line': 2, 'end_line': 3})
        self.assertEqual(source['snapshot_id'], SID)
        self.assertEqual(source['address'], ADDRESS)
        self.assertEqual(source['device_attempt'], ATTEMPT)
        self.assertEqual(source['line_rule'], 'splitlines')
        self.assertFalse(value.summary('required')['recognized_empty'])

    def test_source_and_summary_are_independent_metadata_copies(self):
        device, _ = self.fixture()
        value = self.read(device)
        source = value.source(0)
        source['command'] = 'changed'
        summary = value.summary('required')
        summary['capture']['command'] = 'changed again'
        self.assertEqual(value.capture['command'], 'show interfaces')

    def test_partial_input_remains_partial_and_not_verified_empty(self):
        device, record = self.fixture()
        record['status'] = 'partial_parse'
        record['parse_diagnostics']['unparsed_count'] = 1
        device['facts']['interfaces']['unparsed_count'] = 1
        value = self.read(device)
        self.assertEqual(value.state, 'partial')
        self.assertTrue(value.usable)
        self.assertEqual(value.summary('optional')['diagnostics'], ['partial_parse'])
        device['facts']['interfaces']['rows'] = []
        self.assertFalse(self.read(device).summary('optional')['recognized_empty'])

    def test_recognized_empty_is_explicit_only_for_attributed_success(self):
        device, _ = self.fixture()
        device['facts']['interfaces']['rows'] = []
        value = self.read(device)
        self.assertEqual(value.state, 'observed')
        self.assertTrue(value.summary('required')['recognized_empty'])
        with self.assertRaises(CollectionError):
            value.source(0)

    def test_missing_command_does_not_use_stale_facts(self):
        device, _ = self.fixture()
        device['commands'].pop()
        value = self.read(device)
        self.assertEqual((value.state, value.reason, value.rows),
                         ('unavailable', 'command_not_collected', ()))

    def test_failed_command_cannot_authorize_stale_rows(self):
        for status in ('denied', 'unsupported', 'timeout', 'disconnected', 'limit',
                       'cancelled', 'skipped', 'parse_unknown', 'command_context_mismatch'):
            with self.subTest(status=status):
                device, record = self.fixture()
                record['status'] = status
                value = self.read(device)
                self.assertEqual(value.state, 'unavailable')
                self.assertFalse(value.usable)
                self.assertEqual(value.rows, ())
                self.assertIsNone(value.capture)

    def test_identity_requires_one_successful_attributed_capture(self):
        for mutation in ('missing', 'duplicate', 'failed', 'wrong_command', 'wrong_token'):
            with self.subTest(mutation=mutation):
                device, _ = self.fixture()
                identity = device['commands'][0]
                if mutation == 'missing':
                    device['commands'].pop(0)
                elif mutation == 'duplicate':
                    device['commands'].insert(0, deepcopy(identity))
                elif mutation == 'failed':
                    identity['status'] = 'timeout'
                elif mutation == 'wrong_command':
                    identity['attempts'][0]['command'] = 'show inventory'
                else:
                    identity['attempts'][0]['raw_path'] = identity['attempts'][0]['raw_path'].replace(TOKEN, '3' * 32)
                self.assertEqual(self.read(device).state, 'invalid')

    def test_duplicate_command_records_have_no_winner(self):
        device, record = self.fixture()
        device['commands'].append(deepcopy(record))
        self.assertEqual(self.read(device).reason, 'ambiguous_command_records')

    def test_command_metadata_types_and_context_are_bound(self):
        changes = {'key': 'inventory', 'ordinal': True, 'command': 'show inventory',
                   'status': 'denied', 'snapshot_id': '4' * 32,
                   'address': '192.0.2.2', 'attempt': True}
        for field, wrong in changes.items():
            with self.subTest(field=field):
                device, record = self.fixture()
                record['attempts'][0][field] = wrong
                self.assertEqual(self.read(device).state, 'invalid')

    def test_requested_command_cannot_disagree(self):
        device, record = self.fixture()
        record['attempts'][0]['requested_command'] = 'show inventory'
        self.assertEqual(self.read(device).reason, 'capture_requested_command_mismatch')

    def test_same_address_different_attempt_namespace_is_refused(self):
        device, record = self.fixture()
        record['attempts'][0]['raw_path'] = record['attempts'][0]['raw_path'].replace(TOKEN, '4' * 32)
        self.assertEqual(self.read(device).reason, 'capture_lease_namespace_mismatch')

    def test_unsafe_or_unbound_raw_paths_are_refused(self):
        mutations = [lambda p: '/' + p, lambda p: '../' + p,
                     lambda p: p.replace('/', '\\'), lambda p: p.replace('/1-', '/2-'),
                     lambda p: p.replace('/artifacts/', '/./artifacts/'),
                     lambda p: p.replace('artifacts/', 'artifacts/./'),
                     lambda p: p + '\x00', lambda p: p.replace('.bin', '.json')]
        for mutate in mutations:
            device, record = self.fixture()
            original = record['attempts'][0]['raw_path']
            changed = mutate(original)
            if changed == original:
                continue
            with self.subTest(path=repr(changed)):
                record['attempts'][0]['raw_path'] = changed
                self.assertEqual(self.read(device).state, 'invalid')

    def test_hash_size_body_metadata_must_have_valid_types(self):
        for field, values in {'sha256': ['x' * 64, 'a' * 63, 7],
                              'bytes': [-1, True, 16_000_001, '12'],
                              'text': [None, b'bytes']}.items():
            for wrong in values:
                with self.subTest(field=field, value=wrong):
                    device, record = self.fixture()
                    record['attempts'][0][field] = wrong
                    self.assertEqual(self.read(device).state, 'invalid')

    def test_fact_and_parser_diagnostic_must_match(self):
        changes = [('parser', 'inventory'), ('attempt_index', 1), ('attempt_index', True),
                   ('recognized', 1), ('recognized', False), ('unparsed_count', 1),
                   ('unparsed_count', True)]
        for field, wrong in changes:
            with self.subTest(field=field, value=wrong):
                device, record = self.fixture()
                record['parse_diagnostics'][field] = wrong
                self.assertEqual(self.read(device).reason, 'parse_attribution_mismatch')

    def test_parse_status_cannot_hide_unknown_or_partial_input(self):
        for field, wrong in [('recognized', False), ('recognized', 1),
                             ('unparsed_count', -1), ('unparsed_count', True),
                             ('unparsed_count', 2)]:
            with self.subTest(field=field, value=wrong):
                device, _ = self.fixture()
                device['facts']['interfaces'][field] = wrong
                self.assertEqual(self.read(device).state, 'invalid')

    def test_missing_fact_or_diagnostic_is_invalid(self):
        for target in ('facts', 'diagnostics'):
            device, record = self.fixture()
            if target == 'facts':
                device['facts'].pop('interfaces')
            else:
                record.pop('parse_diagnostics')
            self.assertEqual(self.read(device).reason, 'missing_parse_attribution')

    def test_fallback_source_binds_to_final_attempt_only(self):
        device = make_device()
        # These are authored descriptor literals, not live device commands.
        primary, alternate = 'show authored-primary', 'show authored-alternative'
        attempts = [capture('example', primary, 'unsupported\n', status='unsupported'),
                    capture('example', alternate, 'Observation\n', ordinal=1)]
        device['commands'].append({'key': 'example', 'status': 'success', 'attempts': attempts,
            'parse_diagnostics': {'parser': 'authored', 'attempt_index': 1,
                                  'recognized': True, 'unparsed_count': 0}})
        device['facts']['example'] = {'recognized': True, 'unparsed_count': 0,
            'rows': [{'source_span': {'start_line': 1, 'end_line': 1}}]}
        value = index_for(device).get('example', commands=(primary, alternate), parser='authored')
        self.assertEqual(value.state, 'observed')
        self.assertEqual(value.source(0)['attempt_index'], 1)
        self.assertEqual(value.source(0)['command'], alternate)
        attempts[0]['status'] = 'denied'
        self.assertEqual(index_for(device).get('example', commands=(primary, alternate), parser='authored').state, 'invalid')

    def test_row_count_and_record_count_budgets_are_explicit(self):
        device, record = self.fixture()
        row = device['facts']['interfaces']['rows'][0]
        device['facts']['interfaces']['rows'] = [row] * 4097
        self.assertEqual(self.read(device).reason, 'invalid_or_excessive_observation_rows')
        device, record = self.fixture()
        device['commands'].extend([record] * 127)
        self.assertEqual(self.read(device).reason, 'invalid_or_excessive_command_records')

    def test_malformed_row_envelope_is_invalid(self):
        for rows in (None, {}, [None], [1]):
            device, _ = self.fixture()
            device['facts']['interfaces']['rows'] = rows
            self.assertEqual(self.read(device).state, 'invalid')

    def test_invalid_command_collection_is_explicit(self):
        for commands in (None, {}, [None], [{'key': '../bad'}]):
            device, _ = self.fixture()
            device['commands'] = commands
            self.assertEqual(self.read(device).state, 'invalid')

    def test_source_span_requires_real_integer_body_lines(self):
        for span in ({'start': 0, 'end': 2}, {'start': 2, 'end': 1},
                     {'start': True, 'end': 2}, {'start': 1, 'end': 4},
                     {'start': 1, 'end': None}):
            device, _ = self.fixture()
            device['facts']['interfaces']['rows'][0]['source_lines'] = span
            with self.subTest(span=span), self.assertRaises(CollectionError):
                self.read(device).source(0)

    def test_ambiguous_or_missing_source_spans_are_refused(self):
        device, _ = self.fixture()
        row = device['facts']['interfaces']['rows'][0]
        row['source_span'] = {'start_line': 2, 'end_line': 3}
        with self.assertRaisesRegex(CollectionError, 'ambiguous_observation_source_span'):
            self.read(device).source(0)
        row.pop('source_span')
        row.pop('source_lines')
        with self.assertRaisesRegex(CollectionError, 'missing_observation_source_span'):
            self.read(device).source(0)

    def test_source_index_has_no_boolean_or_negative_alias(self):
        device, _ = self.fixture()
        value = self.read(device)
        for index in (True, -1, 1, '0'):
            with self.subTest(index=index), self.assertRaises(CollectionError):
                value.source(index)

    def test_body_line_rules_match_existing_parser_boundaries(self):
        for text in ('', 'a', 'a\n', '\n', 'a\r\nb\r', 'a\x1cb\x85c\u2028d\u2029'):
            with self.subTest(text=repr(text)):
                self.assertEqual(_body_lines(text, 'splitlines'), len(text.splitlines()))
                self.assertEqual(_body_lines(text, 'lf'), len(text.split('\n')))

    def test_body_line_budget_is_explicit(self):
        device, record = self.fixture()
        body = '\v' * 50_001
        record['attempts'][0] = capture('interfaces', 'show interfaces', body)
        self.assertEqual(self.read(device).reason, 'observation_body_line_budget')

    def test_xr_inventory_wrapper_preserves_lf_lines_across_control_barrier(self):
        from atlas_collector.xr_support import parse_xr_inventory
        for separator in ('\x85', '\u2028'):
            body = ('Unsupported' + separator + 'footer\n'
                    'NAME: "Rack 0", DESCR: "Authored chassis"\n'
                    'PID: ASR-9001, VID: V01, SN: AUTHORED-01\n')
            parsed = parse_xr_inventory(body)
            self.assertTrue(parsed['recognized'])
            self.assertGreater(parsed['unparsed_count'], 0)
            device = make_device()
            add_observation(device, 'inventory', 'show inventory all', 'xr_inventory',
                            parsed['rows'], status='partial_parse',
                            unparsed_count=parsed['unparsed_count'], text=body)
            value = index_for(device).get('inventory', commands=('show inventory all',), parser='xr_inventory')
            source = value.source(0)
            self.assertEqual(source['line_rule'], 'lf')
            self.assertEqual(source['source_span'], {'start_line': 2, 'end_line': 3})
            lines = body.split('\n')
            self.assertEqual(lines[source['source_span']['start_line'] - 1], 'NAME: "Rack 0", DESCR: "Authored chassis"')
            self.assertTrue(lines[source['source_span']['end_line'] - 1].startswith('PID: ASR-9001'))

    def test_invalid_context_is_refused_before_reading_records(self):
        for changes in ({'snapshot_id': 'bad'}, {'address': 'example.test'},
                        {'device_attempt': True}, {'device_attempt': 6}):
            kwargs = {'snapshot_id': SID, 'address': ADDRESS, 'device_attempt': ATTEMPT, **changes}
            with self.subTest(changes=changes), self.assertRaises(CollectionError):
                ObservationIndex({}, **kwargs)

    def test_invalid_requests_are_programmer_errors(self):
        device, _ = self.fixture()
        for kwargs in ({'commands': ['show interfaces']}, {'commands': ()},
                       {'max_rows': True}, {'parser': ''}, {'commands': ('configure terminal',)}):
            args = {'commands': ('show interfaces',), 'parser': 'interfaces', **kwargs}
            with self.subTest(kwargs=kwargs), self.assertRaises(CollectionError):
                index_for(device).get('interfaces', **args)
        with self.assertRaises(CollectionError):
            self.read(device).summary('sometimes')

    def test_lookup_does_not_mutate_original_result(self):
        device, _ = self.fixture()
        before = deepcopy(device)
        value = self.read(device)
        value.source(0)
        value.summary('required')
        self.assertEqual(device, before)


if __name__ == '__main__':
    unittest.main()
