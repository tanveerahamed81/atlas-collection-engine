"""Synthetic, order-independent route identity groups and isolation checks."""
from copy import deepcopy
from itertools import permutations
import json
import shutil
import subprocess
import unittest

from atlas_collector.contracts import RouteContext
from atlas_collector.inspector import build_html, compact_report
from atlas_collector.routes import parse_routes


CONTEXTS = (None, RouteContext('ipv4', 'vrf', 'BLUE', 'show ip route vrf BLUE'),
            RouteContext('ipv4', 'vrf', 'default', 'show ip route vrf default'))


def route(metric=20, *, prefix='198.51.100.0/24', address='192.0.2.1',
          interface='Gi0/1', ad=110, vrf=None, code='O', age=None):
    context = f' (nexthop in vrf {vrf})' if vrf is not None else ''
    fields = (f', {age}' if age is not None else '') + f', {interface}'
    return f'{code} {prefix} [{ad}/{metric}] via {address}{context}{fields}'


def path(metric=20, **kwargs):
    return '    ' + route(metric, **kwargs).split(' ', 2)[2]


class RouteGroupTests(unittest.TestCase):
    def test_prefix_conflict_marks_every_member_in_every_order(self):
        for metrics in sorted(set(permutations((20, 20, 30)))):
            for context in CONTEXTS:
                with self.subTest(metrics=metrics, context=context):
                    rows = parse_routes('\n'.join(route(m) for m in metrics), context=context)['rows']
                    self.assertEqual([r['next_hops'][0]['metric'] for r in rows], list(metrics))
                    self.assertTrue(all(r.get('conflicting_observation') for r in rows))
                    self.assertTrue(all(r.get('duplicate_prefix') for r in rows))

    def test_next_hop_conflict_marks_every_member_in_every_order(self):
        for metrics in sorted(set(permutations((20, 20, 30)))):
            for context in CONTEXTS:
                with self.subTest(metrics=metrics, context=context):
                    row = parse_routes(route(metrics[0]) + '\n' + '\n'.join(path(m) for m in metrics[1:]),
                                       context=context)['rows'][0]
                    self.assertEqual([p['metric'] for p in row['next_hops']], list(metrics))
                    self.assertTrue(all(p.get('conflicting_observation') for p in row['next_hops']))
                    self.assertTrue(all(p.get('duplicate_path') for p in row['next_hops']))
                    self.assertFalse(row['complete'])

    def test_identical_repetitions_remain_duplicates_without_conflicts(self):
        for context in CONTEXTS:
            for repeated in ('\n'.join([route()] * 4), route() + '\n' + '\n'.join([path()] * 3)):
                with self.subTest(context=context, text=repeated):
                    rows = parse_routes(repeated, context=context)['rows']
                    self.assertFalse(any(r.get('conflicting_observation') for r in rows))
                    self.assertFalse(any(p.get('conflicting_observation') for r in rows for p in r['next_hops']))
                    self.assertEqual(sum(len(r['next_hops']) for r in rows), 4)

    def test_protocol_difference_conflicts_with_all_same_prefix_members(self):
        rows = parse_routes('\n'.join([route(), route(), route(code='S'), route()]))['rows']
        self.assertEqual([r['protocol_code'] for r in rows], ['O', 'O', 'S', 'O'])
        self.assertTrue(all(r.get('conflicting_observation') for r in rows))

    def test_prefix_groups_remain_separate_when_interleaved(self):
        lines = [route(), route(prefix='203.0.113.0/24'), route(),
                 route(30), route(prefix='203.0.113.0/24')]
        rows = parse_routes('\n'.join(lines))['rows']
        self.assertEqual([bool(r.get('conflicting_observation')) for r in rows],
                         [True, False, True, True, False])
        self.assertEqual([r['raw_lines'] for r in rows], [[x] for x in lines])
        self.assertEqual([r['source_span']['start_line'] for r in rows], list(range(1, 6)))

    def test_distance_difference_conflicts_with_all_next_hop_members(self):
        row = parse_routes(route(ad=110) + '\n' + path(ad=110) + '\n' + path(ad=115) + '\n' + path(ad=110))['rows'][0]
        self.assertTrue(all(p.get('conflicting_observation') for p in row['next_hops']))
        self.assertEqual([p['administrative_distance'] for p in row['next_hops']], [110, 110, 115, 110])

    def test_next_hop_groups_remain_separate_when_interleaved(self):
        lines = [route(), path(interface='Gi0/2'), path(), path(30), path(interface='Gi0/2')]
        row = parse_routes('\n'.join(lines))['rows'][0]
        self.assertEqual([bool(p.get('conflicting_observation')) for p in row['next_hops']],
                         [True, False, True, True, False])
        self.assertEqual([p['source_span']['start_line'] for p in row['next_hops']], list(range(1, 6)))
        self.assertEqual([p['raw_lines'] for p in row['next_hops']], [[x] for x in lines])

    def test_next_hop_vrf_is_part_of_identity_even_with_same_address(self):
        row = parse_routes(route(vrf='BLUE') + '\n' + path(vrf='BLUE') + '\n' + path(30, vrf='RED'))['rows'][0]
        self.assertFalse(any(p.get('conflicting_observation') for p in row['next_hops']))
        self.assertEqual([bool(p.get('duplicate_path')) for p in row['next_hops']], [True, True, False])

    def test_independent_command_results_do_not_share_group_state(self):
        conflicted = parse_routes('\n'.join([route(), route(), route(30)]), context=CONTEXTS[1])
        before = deepcopy(conflicted)
        for context in (None, CONTEXTS[2], CONTEXTS[1]):
            rows = parse_routes(route(), context=context)['rows']
            self.assertFalse(rows[0].get('conflicting_observation', False))
            self.assertFalse(rows[0].get('duplicate_prefix', False))
        self.assertEqual(conflicted, before)

    def test_age_changes_are_retained_without_becoming_metric_conflicts(self):
        row = parse_routes(route(age='00:01:00') + '\n' + path(age='00:02:00') + '\n' + path(age='00:03:00'))['rows'][0]
        self.assertFalse(any(p.get('conflicting_observation') for p in row['next_hops']))
        self.assertEqual([p['age_raw'] for p in row['next_hops']], ['00:01:00', '00:02:00', '00:03:00'])

    def test_last_admitted_path_can_mark_all_previous_group_members(self):
        row = parse_routes(route() + '\n' + '\n'.join([path()] * 62 + [path(30)]))['rows'][0]
        self.assertEqual(len(row['next_hops']), 64)
        self.assertTrue(all(p.get('conflicting_observation') for p in row['next_hops']))

    def test_omitted_path_cannot_establish_a_conflict_from_unparsed_data(self):
        result = parse_routes(route() + '\n' + '\n'.join([path()] * 63 + [path(30)]))
        row = result['rows'][0]
        self.assertEqual(len(row['next_hops']), 64)
        self.assertFalse(any(p.get('conflicting_observation') for p in row['next_hops']))
        self.assertFalse(row['complete'])
        self.assertTrue(any('path limit' in m for m in result['unparsed_lines']))

    def test_truncated_preview_keeps_conflict_from_later_retained_row(self):
        parsed = parse_routes('\n'.join([route()] * 100 + [route(30)]))
        report = {'devices': [{'facts': {'routes': parsed}, 'commands': []}]}
        before = deepcopy(report)
        preview = compact_report(report)['devices'][0]['facts']['routes']
        self.assertEqual(len(preview['rows']), 100)
        self.assertTrue(all(r.get('conflicting_observation') for r in preview['rows']))
        self.assertEqual(report, before)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; route conflict display check skipped')
    def test_saved_inspector_displays_conflicts_on_every_prefix_and_path(self):
        prefixes = parse_routes('\n'.join([route(), route(), route(30)]))['rows']
        hop_row = parse_routes(route() + '\n' + path() + '\n' + path(30))['rows'][0]
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        checks = ('const assert=require("node:assert/strict");\n'
                  f'const rows={json.dumps(prefixes)};\n'
                  'for(const row of rows)assert.ok(routeCells(row)[4].toLowerCase().includes("conflict"));\n'
                  f'const hopRow={json.dumps(hop_row)};\n'
                  'assert.equal((routeCells(hopRow)[3].toLowerCase().match(/conflict/g)||[]).length,3);\n'
                  'const old={complete:true,next_hops:[]};assert.equal(routeQuality(old),"Supported row parsed");\n'
                  'const later={complete:false,next_hops:[...Array.from({length:8},()=>({})),{conflicting_observation:true}]};\n'
                  'assert.ok(routeQuality(later).includes("Conflicting next-hop group"));\n'
                  'assert.ok(routePaths(later.next_hops).endsWith("1 additional paths in the full report"));\n'
                  'assert.equal(filterObservationRows(rows,routeCells,"conflict").length,3);\n')
        result = subprocess.run(['node', '-e', common + block + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
