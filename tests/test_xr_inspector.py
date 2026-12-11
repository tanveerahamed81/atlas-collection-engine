"""Display bounds and absence semantics for the new shared observation tables."""
import shutil
import subprocess
import unittest

from atlas_collector.inspector import build_html


@unittest.skipUnless(shutil.which('node'), 'Node is optional; display contract check skipped')
class XRInspectorTests(unittest.TestCase):
    def test_hardware_counter_and_platform_limits_remain_visible(self):
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        checks = r'''
const assert=require('node:assert/strict');
const row={interface:'TenGigE0/0/0/0',oper_state:'up',protocol_state:'down',counters:{input_errors:0,input_packets:'18446744073709551615'},output_drops:{value:3,unit:'unknown'},source_lines:{start:2,end:12}};
const cells=interfaceCells(row);
assert.equal(cells[0],'TenGigE0/0/0/0');
assert.ok(cells[1].includes('Admin: Not observed'));
assert.equal(cells[2],'Not observed');
assert.ok(cells[6].includes('input errors: 0'));
assert.ok(cells[6].includes('18446744073709551615'));
assert.ok(cells[6].includes('output drops: 3 · unit: unknown'));
assert.equal(cells[8],'2–12');
assert.equal(interfaceCounters({}),'Not observed');
const damaged=interfaceCells({complete:false,conflicting_counters:['input_errors'],conflicting_fields:['mtu_bytes'],duplicate_interface:true});
assert.ok(damaged[7].includes('Counter conflict: input_errors'));
assert.ok(damaged[7].includes('Field conflict: mtu_bytes'));
assert.ok(damaged[7].includes('Duplicate interface record'));
assert.ok(damaged[7].includes('Incomplete supported row'));
assert.ok(!damaged[7].includes('No recorded conflict'));
const hardware=hardwareCells({name:'<script>literal</script>',serial_number:null,source_span:{start_line:2,end_line:3}});
assert.equal(hardware[0],'<script>literal</script>');
assert.equal(hardware[4],'Not observed');
assert.equal(hardware[5],'2–3');
assert.ok(vrfPlanExplanation({platform_supported:false}).includes('No route commands'));
assert.ok(vrfPlanExplanation({}).includes('accepted inventory'));
const many={counters:Object.fromEntries(Array.from({length:100},(_,i)=>['counter_'+i,i]))};
assert.ok(interfaceCounters(many).includes('84 additional counters'));
assert.equal(Object.keys(many.counters).length,100);
'''
        result = subprocess.run(['node', '-e', common + block + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("el('p','small-note',vrfPlanExplanation(p))", page)
        self.assertIn("'Hardware inventory observations'", page)
