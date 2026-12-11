"""Original adversarial fixtures for bounded inventory-derived route plans."""
from __future__ import annotations

from dataclasses import FrozenInstanceError, asdict, replace
import json
from pathlib import Path
import tempfile
import unittest

from atlas_collector.config import Config
from atlas_collector.contracts import (CollectionError, CommandSpec, InventorySource,
                                       RouteContext, safe_vrf_name)
from atlas_collector.profiles import order_plan
from atlas_collector.scope import Scope
from atlas_collector.vrf_routes import plan_vrf_routes
from atlas_collector.vrfs import parse_vrfs


def inventory(*names):
    return parse_vrfs(''.join(f'VRF {name} (VRF Id = {index}); default RD 64512:{index}\n'
                            for index, name in enumerate(names, 1)))


def attempt(index=0):
    return {'status': 'success', 'key': 'vrfs', 'ordinal': index,
            'command': ('show vrf detail', 'show ip vrf detail')[index],
            'raw_path': 'artifacts/' + 'a' * 32 + '/device/1-' + 'b' * 32 + '/vrfs-0-' + 'c' * 64 + '.bin',
            'sha256': 'c' * 64, 'snapshot_id': 'a' * 32,
            'address': '192.0.2.1', 'attempt': 1}


def plan(*names, **overrides):
    kwargs = {'enabled': True, 'max_vrf_routes': 16, 'inventory_status': 'success',
              'inventory': inventory(*names), 'inventory_attempt': attempt(), 'inventory_attempt_index': 0}
    kwargs.update(overrides)
    return plan_vrf_routes(**kwargs)


class VrfPlanningTests(unittest.TestCase):
    def test_config_is_explicit_opt_in_with_bounded_integer_budget(self):
        base = Config(('192.0.2.1',), Scope(('192.0.2.0/24',)))
        self.assertFalse(base.collect_vrf_routes)
        self.assertEqual(base.max_vrf_routes, 16)
        self.assertNotEqual(base.digest, replace(base, collect_vrf_routes=True).digest)
        self.assertNotEqual(base.digest, replace(base, max_vrf_routes=1).digest)
        for value in (0, 65, -1, True, 1.5, '16', None):
            with self.subTest(value=value), self.assertRaisesRegex(CollectionError, 'invalid_max_vrf_routes'):
                replace(base, max_vrf_routes=value)
        for value in (1, 'true', [], None):
            with self.subTest(value=value), self.assertRaisesRegex(CollectionError, 'invalid_collect_vrf_routes'):
                replace(base, collect_vrf_routes=value)
        self.assertEqual(replace(base, max_vrf_routes=64).max_vrf_routes, 64)

    def test_json_policy_loads_only_exact_boolean_and_integer_types(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'config.json'
            data = {'seeds': ['192.0.2.1'], 'scope': {'include': ['192.0.2.0/24']},
                    'collect_vrf_routes': True, 'max_vrf_routes': 3}
            path.write_text(json.dumps(data))
            config = Config.load(path)
            self.assertTrue(config.collect_vrf_routes)
            self.assertEqual(config.max_vrf_routes, 3)
            data['collect_vrf_routes'] = 'true'
            path.write_text(json.dumps(data))
            with self.assertRaises(CollectionError):
                Config.load(path)

    def test_safe_names_are_exact_ascii_tokens_without_wildcard_all(self):
        for name in ('BLUE', 'blue', 'default', 'Mgmt-vrf', 'A.b:c_7', '1', 'A' * 64):
            self.assertTrue(safe_vrf_name(name), name)
        for name in ('all', 'ALL', 'aLl', '*', '', 'A' * 65, 'two words', 'BLUE\nshow run',
                     'A;show', 'A|show', 'A&show', 'A`show`', 'A$(show)', 'A?',
                     '../BLUE', '-BLUE', '_BLUE', 'A/BLUE', 'A\\BLUE', 'BŁUE',
                     'A\u2028B', '\tBLUE', 'BLUE ', None, 0):
            self.assertFalse(safe_vrf_name(name), repr(name))

    def test_disabled_policy_is_visible_without_generated_commands(self):
        specs, summary = plan('BLUE', enabled=False)
        self.assertEqual(specs, ())
        self.assertEqual((summary['enabled'], summary['status'], summary['reason']),
                         (False, 'disabled', 'policy_disabled'))
        self.assertEqual((summary['candidate_count'], summary['planned_count'], summary['omitted_count']), (1, 0, 1))
        self.assertEqual(summary['candidate_outcomes'][0]['reason'], 'policy_disabled')

    def test_named_default_and_other_contexts_use_separate_opaque_keys(self):
        specs, summary = plan('BLUE', 'default', 'Mgmt-vrf')
        self.assertEqual([spec.key for spec in specs], ['routes_vrf_0001', 'routes_vrf_0002', 'routes_vrf_0003'])
        self.assertEqual([spec.alternatives for spec in specs],
                         [('show ip route vrf BLUE',), ('show ip route vrf default',), ('show ip route vrf Mgmt-vrf',)])
        self.assertTrue(all(spec.context.routing_table == 'vrf' for spec in specs))
        self.assertTrue(all(spec.requires == ('identity', 'vrfs') for spec in specs))
        self.assertEqual(summary['status'], 'planned')
        self.assertEqual(summary['coverage'], 'observed_inventory_only')
        self.assertNotIn('complete', summary)
        self.assertEqual(order_plan(specs, satisfied=('identity', 'vrfs')), specs)

    def test_context_and_inventory_provenance_are_immutable_and_copy_by_value(self):
        parsed = inventory('BLUE')
        specs, summary = plan(inventory=parsed)
        spec, = specs
        with self.assertRaises(FrozenInstanceError):
            spec.context.vrf = 'GREEN'
        with self.assertRaises(FrozenInstanceError):
            spec.inventory_source.row_index = 2
        parsed['rows'][0]['name'] = 'GREEN'
        parsed['rows'][0]['source_span']['start_line'] = 99
        self.assertEqual(spec.context.vrf, 'BLUE')
        self.assertEqual(spec.inventory_source.start_line, 1)
        self.assertEqual(summary['candidate_outcomes'][0]['name'], 'BLUE')
        self.assertEqual(spec.inventory_source.row_index, 0)
        self.assertEqual(spec.inventory_source.snapshot_id, 'a' * 32)
        self.assertEqual(spec.inventory_source.address, '192.0.2.1')
        self.assertEqual(spec.inventory_source.device_attempt, 1)

    def test_fallback_inventory_provenance_uses_actual_second_attempt(self):
        source = attempt(1)
        specs, summary = plan('BLUE', inventory_attempt=source, inventory_attempt_index=1)
        self.assertEqual(specs[0].inventory_source.attempt_index, 1)
        self.assertEqual(summary['inventory_source']['command'], 'show ip vrf detail')
        self.assertEqual(summary['inventory_source']['sha256'], source['sha256'])

    def test_duplicate_casefold_groups_are_all_omitted_before_budget(self):
        specs, summary = plan('Blue', 'BLUE', 'GREEN', 'green', 'ORANGE', max_vrf_routes=1)
        self.assertEqual([s.context.vrf for s in specs], ['ORANGE'])
        self.assertEqual([row['reason'] for row in summary['candidate_outcomes'][:4]],
                         ['ambiguous_vrf_name'] * 4)
        self.assertEqual(summary['status'], 'partial')

    def test_identical_duplicate_rows_never_choose_an_arbitrary_winner(self):
        parsed = inventory('BLUE')
        parsed['rows'].append(dict(parsed['rows'][0]))
        specs, summary = plan(inventory=parsed)
        self.assertEqual(specs, ())
        self.assertEqual([r['reason'] for r in summary['candidate_outcomes']], ['ambiguous_vrf_name'] * 2)

    def test_conflicting_identity_is_not_turned_into_a_command(self):
        parsed = inventory('BLUE')
        parsed['rows'][0]['conflicting_fields'] = ['vrf_id']
        specs, summary = plan(inventory=parsed)
        self.assertEqual(specs, ())
        self.assertEqual(summary['candidate_outcomes'][0]['reason'], 'ambiguous_vrf_name')

    def test_shared_rd_does_not_merge_independent_names(self):
        parsed = inventory('BLUE', 'GREEN')
        parsed['rows'][1]['route_distinguisher'] = parsed['rows'][0]['route_distinguisher']
        specs, summary = plan(inventory=parsed)
        self.assertEqual([s.context.vrf for s in specs], ['BLUE', 'GREEN'])
        self.assertEqual(summary['planned_count'], 2)

    def test_unsafe_names_stay_visible_but_never_enter_a_command(self):
        specs, summary = plan('x;$(inert)', 'ALL', 'BLUE', 'x' * 65, 'BŁUE')
        self.assertEqual([s.context.vrf for s in specs], ['BLUE'])
        self.assertEqual([r['reason'] for r in summary['candidate_outcomes'] if r['status'] == 'omitted'],
                         ['unsafe_vrf_name'] * 4)
        self.assertEqual(summary['omitted_count'], 4)

    def test_limit_preserves_inventory_order_and_records_each_excess(self):
        specs, summary = plan('ZETA', 'ALPHA', 'BETA', max_vrf_routes=2)
        self.assertEqual([s.context.vrf for s in specs], ['ZETA', 'ALPHA'])
        self.assertEqual(summary['candidate_outcomes'][2]['reason'], 'vrf_route_budget_exceeded')
        self.assertEqual(summary['omitted_count'], 1)
        maximum, result = plan(*(f'V{i}' for i in range(65)), max_vrf_routes=64)
        self.assertEqual(len(maximum), 64)
        self.assertEqual(maximum[-1].key, 'routes_vrf_0064')
        self.assertEqual(result['omitted_count'], 1)

    def test_failed_partial_and_unknown_inventory_cannot_authorize_routes(self):
        for status in ('denied', 'unsupported', 'timeout', 'disconnected', 'limit',
                       'cancelled', 'partial_parse', 'parse_unknown', 'skipped'):
            with self.subTest(status=status):
                specs, summary = plan('BLUE', inventory_status=status)
                self.assertEqual(specs, ())
                self.assertEqual(summary['status'], 'blocked')
                self.assertEqual(summary['candidate_outcomes'][0]['reason'], 'inventory_' + status)

    def test_success_label_cannot_override_parser_uncertainty(self):
        for field, value in (('recognized', False), ('unparsed_count', 1),
                             ('unparsed_count', False), ('skipped_internal_count', 1)):
            parsed = inventory('BLUE'); parsed[field] = value
            with self.subTest(field=field, value=value):
                specs, summary = plan(inventory=parsed)
                self.assertEqual(specs, ())
                self.assertEqual(summary['status'], 'blocked')

    def test_no_inventory_and_empty_inventory_are_not_complete_empty_plans(self):
        for parsed in (None, {}, {'rows': [], 'recognized': True, 'unparsed_count': 0}):
            specs, summary = plan(inventory=parsed)
            self.assertEqual(specs, ())
            self.assertEqual(summary['status'], 'blocked')
            self.assertEqual(summary['planned_count'], 0)

    def test_invalid_attempt_identity_never_authorizes_commands(self):
        for field, value in (('command', 'show ip vrf detail'), ('key', 'routes'), ('ordinal', 1),
                             ('status', 'denied'), ('sha256', 'bad'), ('raw_path', '../escape.bin'),
                             ('snapshot_id', 'bad'), ('attempt', True), ('address', 'host.example')):
            source = attempt(); source[field] = value
            with self.subTest(field=field):
                specs, summary = plan('BLUE', inventory_attempt=source)
                self.assertEqual(specs, ())
                self.assertEqual(summary['reason'], 'inventory_provenance_invalid')

    def test_missing_or_invalid_row_span_is_visible_and_does_not_consume_budget(self):
        parsed = inventory('BLUE', 'GREEN')
        parsed['rows'][0]['source_span'] = {'start_line': 0, 'end_line': 1}
        specs, summary = plan(inventory=parsed, max_vrf_routes=1)
        self.assertEqual([s.context.vrf for s in specs], ['GREEN'])
        self.assertEqual(summary['candidate_outcomes'][0]['reason'], 'inventory_row_provenance_invalid')

    def test_planner_reports_its_own_inventory_row_limit(self):
        parsed = inventory('BLUE')
        parsed['rows'] = parsed['rows'] * 4100
        specs, summary = plan(inventory=parsed)
        self.assertEqual(specs, ())
        self.assertEqual(summary['reason'], 'inventory_row_budget_exceeded')
        self.assertEqual(summary['candidate_count'], 4100)
        self.assertEqual(len(summary['candidate_outcomes']), 4096)
        self.assertEqual(summary['unlisted_candidate_count'], 4)

    def test_invalid_contexts_fail_before_any_command_can_be_ordered(self):
        for fields in (('ipv6', 'vrf', 'BLUE', 'show ip route vrf BLUE'),
                       ('ipv4', 'default', 'default', 'show ip route'),
                       ('ipv4', 'vrf', 'BLUE', 'show ip route vrf GREEN'),
                       ('ipv4', 'vrf', 'all', 'show ip route vrf all'),
                       ('ipv4', 'vrf', 'BLUE', 'show ip route vrf BLUE | include x')):
            with self.subTest(fields=fields), self.assertRaises(CollectionError):
                RouteContext(*fields)
        class Coercing(str):
            pass
        with self.assertRaises(CollectionError):
            RouteContext(Coercing('ipv4'), 'vrf', 'BLUE', 'show ip route vrf BLUE')

    def test_context_specs_cannot_substitute_a_different_command_or_parser(self):
        spec, = plan('BLUE')[0]
        for invalid in (replace(spec, alternatives=('show ip route vrf GREEN',)),
                        replace(spec, parser='arp'), replace(spec, inventory_source=None),
                        replace(spec, requires=('identity',)), replace(spec, context=None)):
            with self.subTest(invalid=invalid), self.assertRaises(CollectionError):
                order_plan((invalid,), satisfied=('identity', 'vrfs'))

    def test_mutated_frozen_context_is_revalidated_at_execution_plan_boundary(self):
        spec, = plan('BLUE')[0]
        object.__setattr__(spec.context, 'command', 'show running-config')
        with self.assertRaises(CollectionError):
            order_plan((spec,), satisfied=('identity', 'vrfs'))

    def test_named_command_without_context_cannot_enter_default_route_parser(self):
        spec = CommandSpec('custom', ('show ip route vrf BLUE',), ('identity',), 'routes')
        with self.assertRaisesRegex(CollectionError, 'route_command_context_required'):
            order_plan((spec,))


if __name__ == '__main__':
    unittest.main()
