"""Independent, synthetic XR refinement contracts and changed failure inputs."""
from copy import deepcopy
import unittest

from atlas_collector.identity_refinement import derive_identity_refinement
from atlas_collector.xr_support import parse_xr_inventory
from derivation_support import XR, add_observation, index_for, make_device


def chassis(*, name='Rack 0', product='SYNTH-XR-48', description='Synthetic XR chassis', line=2):
    return {'name': name, 'description': description, 'product_id': product,
            'version_id': 'V01', 'serial_number': 'SYNTHETIC-001', 'chassis_id': None,
            'source_span': {'start_line': line, 'end_line': line + 1}}


def fixture(rows=None, *, model=None, status='success', unparsed_count=0):
    identity = {**XR, 'model': model}
    device = make_device(identity)
    add_observation(device, 'inventory', 'show inventory all', 'xr_inventory',
                    [chassis()] if rows is None else rows, status=status,
                    unparsed_count=unparsed_count)
    return device


def derive(device):
    return derive_identity_refinement(device['fingerprint'], index_for(device))


class IdentityRefinementTests(unittest.TestCase):
    def test_unique_chassis_fills_separate_effective_model_without_mutating_inputs(self):
        device = fixture()
        before = deepcopy(device)
        result = derive(device)
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['policy'], 'xr_inventory_chassis_v1')
        self.assertIsNone(result['base_model'])
        self.assertEqual(result['effective_model'], 'SYNTH-XR-48')
        self.assertEqual(result['basis'], 'inventory')
        self.assertEqual(result['candidate_count'], 1)
        self.assertEqual(result['omitted_candidates'], 0)
        self.assertEqual(result['reasons'], [])
        self.assertEqual(device, before)

    def test_exact_banner_model_is_corroborated(self):
        result = derive(fixture(model='SYNTH-XR-48'))
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['base_model'], result['effective_model'])
        self.assertEqual(result['basis'], 'corroborated')

    def test_conflicting_banner_keeps_both_observations_without_merged_conclusion(self):
        result = derive(fixture(model='SYNTH-XR-24'))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['base_model'], 'SYNTH-XR-24')
        self.assertIsNone(result['effective_model'])
        self.assertIsNone(result['basis'])
        self.assertIn('banner_inventory_model_conflict', result['reasons'])
        self.assertEqual(result['candidates'][0]['product_id'], 'SYNTH-XR-48')
        self.assertEqual(result['provenance'], [])

    def test_model_equivalence_is_exact_without_case_or_alias_normalization(self):
        for model in ('synth-xr-48', 'SYNTH_XR_48', 'SYNTH-XR-48 '):
            with self.subTest(model=model):
                result = derive(fixture(model=model))
                self.assertIn('banner_inventory_model_conflict', result['reasons'])
                self.assertIsNone(result['effective_model'])

    def test_provenance_is_exact_capture_and_decoded_body_row_reference(self):
        device = fixture()
        result = derive(device)
        source, = result['provenance']
        attempt = device['commands'][1]['attempts'][0]
        self.assertEqual(source['command_key'], 'inventory')
        self.assertEqual(source['command'], 'show inventory all')
        self.assertEqual(source['attempt_index'], 0)
        self.assertEqual(source['sha256'], attempt['sha256'])
        self.assertEqual(source['raw_path'], attempt['raw_path'])
        self.assertEqual(source['bytes'], attempt['bytes'])
        self.assertEqual(source['source_span'], {'start_line': 2, 'end_line': 3})
        self.assertEqual(source['row_index'], 0)
        self.assertEqual(source['line_rule'], 'lf')
        self.assertEqual(source['line_basis'], 'decoded_command_body')
        dependency, = result['dependencies']
        self.assertEqual(dependency['requirement'], 'required')
        self.assertEqual(dependency['state'], 'observed')
        self.assertNotIn('rows', dependency)

    def test_output_projection_does_not_share_source_span_with_fact(self):
        device = fixture()
        result = derive(device)
        result['candidates'][0]['source']['source_span']['start_line'] = 999
        self.assertEqual(device['facts']['inventory']['rows'][0]['source_span']['start_line'], 2)

    def test_non_chassis_component_does_not_supply_model(self):
        result = derive(fixture([chassis(description='Synthetic route processor')]))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['candidate_count'], 0)
        self.assertIn('inventory_chassis_not_observed', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_whole_word_policy_rejects_embedded_text_and_accepts_word_case(self):
        for description in ('Synthetic prechassis', 'Synthetic chassisboard', 'Synthetic chassis_0'):
            with self.subTest(description=description):
                result = derive(fixture([chassis(description=description)]))
                self.assertEqual(result['candidate_count'], 0)
                self.assertIsNone(result['effective_model'])
        result = derive(fixture([chassis(description='Synthetic CHASSIS (frame)')]))
        self.assertEqual(result['effective_model'], 'SYNTH-XR-48')

    def test_observed_empty_inventory_is_not_a_model_or_missing_command(self):
        result = derive(fixture([]))
        self.assertEqual(result['status'], 'partial')
        self.assertTrue(result['dependencies'][0]['recognized_empty'])
        self.assertEqual(result['reasons'], ['inventory_chassis_not_observed'])

    def test_supported_record_names_are_explicit_and_bounded(self):
        for name in ('Rack 0', 'rAcK 9', 'Rack 4095', 'Chassis', 'CHASSIS 0', 'Chassis 4095'):
            with self.subTest(name=name):
                result = derive(fixture([chassis(name=name)]))
                self.assertEqual(result['status'], 'complete')
                self.assertEqual(result['effective_model'], 'SYNTH-XR-48')

    def test_unknown_record_names_stay_attributed_candidates(self):
        for name in ('0/FT0', 'Frame 0', 'Rack0', 'Rack  0', 'Rack 00', 'Rack -1',
                     'Rack 4096', 'Rack 10000', 'Rack ١', 'Rack\u00a00', ' Rack 0',
                     'Rack 0 ', 'Chassis +1', 'Chassis 01', 'Chassis A', 'Chassİs', 'RacK 0'):
            with self.subTest(name=name):
                result = derive(fixture([chassis(name=name)]))
                self.assertEqual(result['status'], 'partial')
                self.assertIn('chassis_record_name_unqualified', result['reasons'])
                self.assertEqual(result['candidate_count'], 1)
                self.assertEqual(result['candidates'][0]['name'], name)
                self.assertIsNone(result['effective_model'])

    def test_component_terms_block_even_supported_name_and_matching_banner(self):
        for component in ('fan', 'Fan Tray', 'fantray', 'power supply', 'power supplies',
                          'PSU', 'line card', 'line-card', 'linecard', 'route processor',
                          'module', 'transceiver', 'adapter', 'sensor', 'controller'):
            with self.subTest(component=component):
                result = derive(fixture([chassis(description=f'Chassis {component}')],
                                        model='SYNTH-XR-48'))
                self.assertEqual(result['status'], 'partial')
                self.assertIn('chassis_component_ambiguous', result['reasons'])
                self.assertEqual(result['candidate_count'], 1)
                self.assertEqual(result['base_model'], 'SYNTH-XR-48')
                self.assertEqual(len(result['candidates']), 1)
                self.assertIsNone(result['effective_model'])

    def test_component_name_is_explicit_even_when_description_is_generic(self):
        result = derive(fixture([chassis(name='Chassis module', description='Synthetic chassis')]))
        self.assertIn('chassis_component_ambiguous', result['reasons'])
        self.assertIn('chassis_record_name_unqualified', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_modular_description_is_not_the_module_component_word(self):
        result = derive(fixture([chassis(description='Synthetic modular chassis')]))
        self.assertEqual(result['status'], 'complete')

    def test_independently_found_parsed_fan_tray_case_remains_candidate_only(self):
        text = ('NAME: "0/FT0", DESCR: "Chassis fan tray"\n'
                'PID: EXAMPLE-9000-FAN, VID: V01, SN: authored123\n')
        facts = parse_xr_inventory(text)
        self.assertTrue(facts['recognized'])
        self.assertEqual(facts['unparsed_count'], 0)
        device = make_device(XR)
        add_observation(device, 'inventory', 'show inventory all', 'xr_inventory',
                        facts['rows'], text=text)
        result = derive(device)
        self.assertEqual(result['status'], 'partial')
        self.assertIn('chassis_component_ambiguous', result['reasons'])
        self.assertEqual(result['candidates'][0]['product_id'], 'EXAMPLE-9000-FAN')
        self.assertEqual(result['candidates'][0]['source']['source_span'],
                         {'start_line': 1, 'end_line': 2})
        self.assertIsNone(result['effective_model'])

    def test_missing_product_id_preserves_attributed_candidate_without_promotion(self):
        result = derive(fixture([chassis(product=None)]))
        self.assertEqual(result['candidate_count'], 1)
        self.assertIsNone(result['candidates'][0]['product_id'])
        self.assertIn('chassis_product_id_unobserved', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_malformed_eligible_fields_are_distinct_from_no_match(self):
        for field, value in (('product_id', 42), ('product_id', ''), ('product_id', 'bad pid'),
                             ('product_id', ['SYNTH-XR-48']), ('product_id', 'X' * 257),
                             ('name', None), ('name', 'bad\nname')):
            with self.subTest(field=field, value=value):
                row = chassis()
                row[field] = value
                result = derive(fixture([row]))
                self.assertEqual(result['status'], 'partial')
                self.assertEqual(result['candidate_count'], 1)
                self.assertEqual(result['omitted_candidates'], 1)
                self.assertEqual(result['candidates'], [])
                self.assertIn('malformed_chassis_candidate', result['reasons'])
                self.assertNotIn('inventory_chassis_not_observed', result['reasons'])
                self.assertIsNone(result['effective_model'])

    def test_malformed_other_row_withholds_promotion(self):
        for field, value in (('description', {'text': 'chassis'}), ('description', 'x' * 2049),
                             ('name', None), ('product_id', True)):
            with self.subTest(field=field):
                other = chassis(name='Module 1', description='Synthetic processor', line=4)
                other[field] = value
                result = derive(fixture([chassis(), other]))
                self.assertEqual(result['candidate_count'], 1)
                self.assertIn('malformed_inventory_row', result['reasons'])
                self.assertIsNone(result['effective_model'])

    def test_two_identical_chassis_rows_remain_ambiguous(self):
        result = derive(fixture([chassis(), chassis(line=4)]))
        self.assertEqual(result['candidate_count'], 2)
        self.assertEqual(len(result['candidates']), 2)
        self.assertIn('duplicate_chassis_candidates', result['reasons'])
        self.assertIn('multiple_chassis_candidates', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_two_records_with_equal_pid_but_different_names_have_no_winner(self):
        result = derive(fixture([chassis(), chassis(name='Rack 1', line=4)]))
        self.assertIn('multiple_chassis_candidates', result['reasons'])
        self.assertNotIn('duplicate_chassis_candidates', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_conflicting_inventory_pids_are_not_overwritten_by_first_match(self):
        result = derive(fixture([chassis(), chassis(name='Rack 1', product='SYNTH-XR-96', line=4)]))
        self.assertIn('conflicting_chassis_product_ids', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_valid_candidate_plus_missing_or_malformed_pid_remains_ambiguous(self):
        for product in (None, False):
            with self.subTest(product=product):
                result = derive(fixture([chassis(), chassis(name='Rack 1', product=product, line=4)]))
                self.assertEqual(result['candidate_count'], 2)
                self.assertIn('multiple_chassis_candidates', result['reasons'])
                self.assertIsNone(result['effective_model'])

    def test_partial_parse_retains_candidate_but_never_effective_model(self):
        result = derive(fixture(model='SYNTH-XR-48', status='partial_parse', unparsed_count=1))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['candidate_count'], 1)
        self.assertEqual(result['base_model'], 'SYNTH-XR-48')
        self.assertIn('inventory_partial_parse', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_missing_inventory_blocks_and_keeps_base_model(self):
        result = derive(make_device({**XR, 'model': 'SYNTH-XR-48'}))
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['base_model'], 'SYNTH-XR-48')
        self.assertEqual(result['reasons'], ['inventory_unavailable'])
        self.assertIsNone(result['effective_model'])

    def test_failed_command_cannot_promote_stale_facts(self):
        for status in ('timeout', 'unsupported', 'parse_unknown', 'error'):
            with self.subTest(status=status):
                result = derive(fixture(model='SYNTH-XR-48', status=status))
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['candidates'], [])
                self.assertEqual(result['base_model'], 'SYNTH-XR-48')
                self.assertIsNone(result['effective_model'])

    def test_wrong_command_parser_or_attempt_attribution_blocks(self):
        for alteration in ('command', 'parser', 'snapshot', 'attempt_index', 'identity'):
            with self.subTest(alteration=alteration):
                device = fixture(model='SYNTH-XR-48')
                record = device['commands'][1]
                if alteration == 'command':
                    record['attempts'][0]['command'] = 'show inventory'
                elif alteration == 'parser':
                    record['parse_diagnostics']['parser'] = 'inventory'
                elif alteration == 'snapshot':
                    record['attempts'][0]['snapshot_id'] = 'f' * 32
                elif alteration == 'attempt_index':
                    record['parse_diagnostics']['attempt_index'] = 1
                else:
                    device['commands'][0]['status'] = 'failed'
                result = derive(device)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['reasons'], ['inventory_invalid'])
                self.assertEqual(result['base_model'], 'SYNTH-XR-48')
                self.assertIsNone(result['effective_model'])

    def test_invalid_candidate_source_span_is_not_published(self):
        for span in (None, {'start_line': 0, 'end_line': 2},
                     {'start_line': True, 'end_line': 2}, {'start_line': 3, 'end_line': 2}):
            with self.subTest(span=span):
                row = chassis()
                row['source_span'] = span
                result = derive(fixture([row]))
                self.assertIn('invalid_inventory_row_provenance', result['reasons'])
                self.assertEqual(result['candidates'], [])
                self.assertIsNone(result['effective_model'])

    def test_source_span_beyond_actual_body_cannot_promote(self):
        device = fixture()
        device['facts']['inventory']['rows'][0]['source_span']['end_line'] = 100
        result = derive(device)
        self.assertIn('invalid_inventory_row_provenance', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_candidate_limit_still_examines_later_contradiction(self):
        rows = [chassis(name=f'Rack {i}', line=i * 2 + 1) for i in range(40)]
        rows[-1]['product_id'] = 'SYNTH-XR-CONTRADICTION'
        result = derive(fixture(rows))
        self.assertEqual(result['candidate_count'], 40)
        self.assertEqual(len(result['candidates']), 32)
        self.assertEqual(result['omitted_candidates'], 8)
        self.assertIn('candidate_display_limit', result['reasons'])
        self.assertIn('conflicting_chassis_product_ids', result['reasons'])
        self.assertIsNone(result['effective_model'])

    def test_inventory_row_budget_blocks_instead_of_choosing_prefix(self):
        rows = [chassis() for _ in range(4097)]
        result = derive(fixture(rows))
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['dependencies'][0]['reason'], 'invalid_or_excessive_observation_rows')
        self.assertEqual(result['candidate_count'], 0)
        self.assertIsNone(result['effective_model'])

    def test_unqualified_identity_does_not_access_inventory(self):
        variants = ({'vendor': 'other'}, {'os': 'iosxe'}, {'version': '8.1.1'},
                    {'version': '7.8'}, {'version': 7}, {'confidence': 'ambiguous'},
                    {'confidence': 'unknown'})
        for changes in variants:
            with self.subTest(changes=changes):
                identity = {**XR, **changes}
                result = derive_identity_refinement(identity, None)
                self.assertEqual(result['status'], 'not_applicable')
                self.assertEqual(result['dependencies'], [])
                self.assertIsNone(result['effective_model'])

    def test_malformed_base_model_is_not_replaced_from_inventory(self):
        for model in (False, ['SYNTH-XR-48'], '', 'X' * 257, 'SYNTH\nXR'):
            with self.subTest(model=model):
                result = derive(fixture(model=model))
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['reasons'], ['invalid_base_model'])
                self.assertIsNone(result['base_model'])
                self.assertIsNone(result['effective_model'])


if __name__ == '__main__':
    unittest.main()
