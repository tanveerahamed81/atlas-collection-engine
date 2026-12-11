"""Namespace separation, source navigation and bounded planning previews."""
from copy import deepcopy
import shutil
import subprocess
import unittest

from atlas_collector.inspector import build_html, compact_report


class VrfInspectorTests(unittest.TestCase):
    def run_helpers(self, checks):
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        result = subprocess.run(['node', '-e', common + block + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; named-context display check skipped')
    def test_named_default_is_distinct_and_context_requires_command_and_basis(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const context={address_family:'ipv4',routing_table:'vrf',vrf:'default',command:'show ip route vrf default'};
const row={...context,context_provenance:{basis:'planned_command',observed_context:null},prefix:'198.51.100.0/24'};
assert.equal(routeContext(row),'VRF default · IPv4 · issued command');
assert.equal(routeContext({address_family:'ipv4',routing_table:'default',vrf:null}),'Default · IPv4');
for(const altered of [{command:'show ip route'}, {context_provenance:{}}, {address_family:'ipv6'}, {vrf:'all'}, {vrf:'BLUE\nshow version'}]){
 assert.ok(routeContext({...row,...altered}).startsWith('Unqualified context'));
}
assert.equal(commandLabel({key:'routes_vrf_0001',context}),'Routes · VRF default');
assert.equal(commandLabel({key:'routes_vrf_bad',context}),'routes_vrf_bad');
assert.equal(commandLabel({key:'vrf_route_plan'}),'VRF route plan');
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; namespace grouping check skipped')
    def test_same_prefix_stays_in_its_command_namespace_and_mismatch_is_visible(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const ctx=name=>({address_family:'ipv4',routing_table:'vrf',vrf:name,command:'show ip route vrf '+name});
const row=(name,metric)=>({...ctx(name),prefix:'198.51.100.0/24',context_provenance:{basis:'planned_command'},next_hops:[{address:'192.0.2.1',metric}]});
const blue=row('BLUE',20),green=row('GREEN',0),commands=[{key:'routes_vrf_0001',context:ctx('BLUE')},{key:'routes_vrf_0002',context:ctx('GREEN')}];
const facts={routes_vrf_0001:{context:ctx('BLUE'),context_provenance:{basis:'planned_command'},rows:[blue]},routes_vrf_0002:{context:ctx('GREEN'),context_provenance:{basis:'planned_command'},rows:[green]}};
assert.deepEqual(namedRouteTables({commands,facts}).map(c=>c.key),['routes_vrf_0001','routes_vrf_0002']);
assert.ok(boundRouteCells(blue,ctx('BLUE'))[3].includes('Metric: 20'));
assert.ok(boundRouteCells(green,ctx('GREEN'))[3].includes('Metric: 0'));
assert.equal(boundRouteCells(green,ctx('BLUE'))[0],'Context does not match this command');
assert.equal(filterObservationRows([blue],routeCells,'GREEN').length,0);
facts.routes_vrf_0002.context=ctx('BLUE');
assert.deepEqual(namedRouteTables({commands,facts}).map(c=>c.key),['routes_vrf_0001']);
assert.equal(namedRouteTables({commands:[...commands,commands[0]],facts}).length,1);
assert.deepEqual(blue,row('BLUE',20));
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; inventory navigation check skipped')
    def test_inventory_navigation_selects_exact_fallback_attempt_and_rejects_wrong_identity(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const source={command_key:'vrfs',attempt_index:1,command:'show ip vrf detail',raw_path:'artifacts/vrfs-1.bin',sha256:'a'.repeat(64),snapshot_id:'b'.repeat(32),address:'192.0.2.1',device_attempt:2};
const accepted={key:'vrfs',ordinal:1,command:source.command,raw_path:source.raw_path,sha256:source.sha256,snapshot_id:source.snapshot_id,address:source.address,attempt:2};
const d={commands:[{key:'identity',attempts:[]},{key:'vrfs',attempts:[{command:'show vrf detail',status:'unsupported'},accepted]}]};
assert.deepEqual(inventoryAttempt(d,source),{commandIndex:1,attemptIndex:1});
for(const change of [{attempt_index:0},{sha256:'wrong'},{raw_path:'wrong'},{snapshot_id:'wrong'},{address:'192.0.2.2'},{device_attempt:1},{command:'show vrf detail'},{command_key:'identity'}])assert.equal(inventoryAttempt(d,{...source,...change}),null);
assert.equal(inventoryAttempt({commands:[]},source),null);
assert.equal(planningCells({name:'<script>literal</script>',status:'omitted',reason:'unsafe_vrf_name'})[0],'<script>literal</script>');
''')

    def test_plan_compaction_is_visible_and_preserves_source_and_original(self):
        source = {'command_key': 'vrfs', 'attempt_index': 1, 'raw_path': 'artifacts/vrfs-1.bin',
                  'sha256': 'a' * 64, 'command': 'show ip vrf detail'}
        plan = {'candidate_count': 140, 'planned_count': 16, 'omitted_count': 124,
                'inventory_source': source, 'candidate_outcomes': [
                    {'row_index': i, 'name': f'VRF{i}', 'status': 'omitted',
                     'reason': 'vrf_route_budget_exceeded'} for i in range(140)]}
        report = {'devices': [{'facts': {'vrf_route_plan': plan}, 'commands': [
            {'key': 'vrf_route_plan', 'phase': 'planning', 'planning': plan, 'attempts': []}]}]}
        before = deepcopy(report)
        compact = compact_report(report)
        fact_plan = compact['devices'][0]['facts']['vrf_route_plan']
        command_plan = compact['devices'][0]['commands'][0]['planning']
        for value in (fact_plan, command_plan):
            self.assertEqual(len(value['candidate_outcomes']), 100)
            self.assertEqual(value['ui_candidates_omitted'], 40)
            self.assertEqual(value['ui_candidates_total'], 140)
            self.assertEqual(value['candidate_count'], 140)
            self.assertEqual(value['omitted_count'], 124)
            self.assertEqual(value['inventory_source'], source)
        self.assertEqual(compact['ui_limits']['planning_lists_trimmed'], 2)
        self.assertEqual(compact['ui_limits']['planning_entries_omitted'], 80)
        self.assertTrue(compact['ui_limits']['active'])
        self.assertEqual(report, before)
        self.assertIn('Read report.json for the full list.', build_html(compact))


if __name__ == '__main__':
    unittest.main()
