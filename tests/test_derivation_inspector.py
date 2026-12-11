"""Saved-model display, exact capture navigation and line-rule boundaries."""
from copy import deepcopy
import json
import re
import shutil
import subprocess
import unittest

from atlas_collector.inspector import build_html, compact_report


class DerivationInspectorTests(unittest.TestCase):
    def run_helpers(self, checks):
        page = build_html({})
        block = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        block = block[block.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        result = subprocess.run(['node', '-e', common + block + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; derived source navigation skipped')
    def test_capture_navigation_requires_unique_command_and_exact_context(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const source={command_key:'inventory',attempt_index:1,command:'show inventory all',raw_path:'artifacts/capture.bin',sha256:'a'.repeat(64),bytes:42,snapshot_id:'b'.repeat(32),address:'192.0.2.1',device_attempt:2};
const capture={key:'inventory',ordinal:1,command:source.command,raw_path:source.raw_path,sha256:source.sha256,bytes:42,snapshot_id:source.snapshot_id,address:source.address,attempt:2,status:'success'};
const d={snapshot_id:source.snapshot_id,address:source.address,attempt:2,commands:[{key:'identity',attempts:[]},{key:'inventory',status:'partial_parse',attempts:[{status:'unsupported'},capture]}]};
const before=JSON.stringify(d);
assert.deepEqual(derivedAttempt(d,source),{commandIndex:1,attemptIndex:1});
for(const change of [{attempt_index:0},{attempt_index:true},{bytes:43},{bytes:'42'},{sha256:'b'.repeat(64)},{raw_path:'wrong'},{snapshot_id:'c'.repeat(32)},{address:'192.0.2.2'},{device_attempt:1},{command:'show inventory'},{command_key:'identity'}])assert.equal(derivedAttempt(d,{...source,...change}),null);
for(const change of [{snapshot_id:'c'.repeat(32)},{address:'192.0.2.2'},{attempt:1}])assert.equal(derivedAttempt({...d,...change},source),null);
assert.equal(derivedAttempt({...d,commands:[...d.commands,d.commands[1]]},source),null);
assert.equal(derivedAttempt({...d,commands:[{...d.commands[1],status:'denied'}]},source),null);
assert.equal(derivedAttempt({...d,commands:[{...d.commands[1],attempts:[{}, {...capture,status:'timeout'}]}]},source),null);
assert.equal(derivedAttempt({...d,commands:[{...d.commands[1],attempts:[{}, {...capture,requested_command:'other'}]}]},source),null);
assert.equal(JSON.stringify(d),before);
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; line-rule equivalence skipped')
    def test_browser_line_splitting_matches_python_contract_and_xr_lf(self):
        examples = ['', '\n', 'a\r\nb\n', 'a\rb\vc\fd\x1ce\x1df\x1eg\x85h\u2028i\u2029',
                    'Unsupported\x85footer\nNAME: "Rack 0", DESCR: "Chassis"\nPID: TEST-9000\n']
        payload = [{'text': text, 'lf': text.split('\n'), 'splitlines': text.splitlines()} for text in examples]
        self.run_helpers('const assert=require("node:assert/strict");\nconst cases=' + json.dumps(payload) + r''';
for(const value of cases){assert.deepEqual(decodedSourceLines(value.text,'lf'),value.lf);assert.deepEqual(decodedSourceLines(value.text,'splitlines'),value.splitlines);}
assert.equal(decodedSourceLines('a','other'),null);
assert.equal(decodedSourceLines('\n'.repeat(50001),'lf'),null);
assert.equal(decodedSourceLines('a'.repeat(16000001),'lf'),null);
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; row excerpt check skipped')
    def test_excerpt_keeps_xr_record_lines_and_refuses_unavailable_or_invalid_span(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const source={line_basis:'decoded_command_body',line_rule:'lf',source_span:{start_line:2,end_line:3}};
const attempt={text:'Unsupported\x85footer\nNAME: "Rack 0", DESCR: "Chassis"\nPID: TEST-9000\n'};
assert.equal(derivedExcerpt(attempt,source).text,'2  NAME: "Rack 0", DESCR: "Chassis"\n3  PID: TEST-9000');
for(const change of [{line_basis:'raw_bytes'},{line_rule:'unknown'},{source_span:{start_line:0,end_line:2}},{source_span:{start_line:3,end_line:2}},{source_span:{start_line:true,end_line:2}},{source_span:{start_line:2,end_line:5}}])assert.equal(derivedExcerpt(attempt,{...source,...change}),null);
assert.equal(derivedExcerpt({...attempt,inline_omitted:true},source),null);
assert.equal(derivedExcerpt({...attempt,ui_payload_omitted:true},source),null);
assert.equal(derivedExcerpt({},source),null);
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; bounded excerpt check skipped')
    def test_excerpt_declares_line_and_character_omissions(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
const source={line_basis:'decoded_command_body',line_rule:'lf',source_span:{start_line:1,end_line:30}};
const excerpt=derivedExcerpt({text:Array.from({length:30},(_,i)=>String(i)).join('\n')},source);
assert.equal(excerpt.shownEnd,20);assert.equal(excerpt.omittedLines,10);assert.ok(excerpt.text.endsWith('20  19'));assert.equal(excerpt.charactersOmitted,false);
const large=derivedExcerpt({text:'x'.repeat(25000)},{...source,source_span:{start_line:1,end_line:1}});
assert.equal(large.text.length,20000);assert.equal(large.charactersOmitted,true);
''')

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; dependency display check skipped')
    def test_dependency_and_model_values_keep_unknown_empty_and_ambiguous_distinct(self):
        self.run_helpers(r'''
const assert=require('node:assert/strict');
assert.equal(dependencyCells({row_count:0,state:'unavailable',recognized_empty:false})[4],'0');
assert.equal(dependencyCells({row_count:0,state:'observed',recognized_empty:true})[4],'0 · recognized empty');
const partial=derivedInterfaceCells({interface:'Gi1/0/1',status:'partial',interface_observation:{oper_state:'up',protocol_state:'up'},switchport:{state:'ambiguous',reason:'ambiguous_switchport_name',observation:null},diagnostics:['ambiguous_switchport_name']});
assert.ok(partial[2].includes('Admin: Not observed'));assert.ok(partial[3].startsWith('ambiguous'));assert.equal(partial[4],'Not observed');assert.ok(partial[5].includes('Access: Not observed'));assert.equal(partial[7],'ambiguous_switchport_name');
const none=derivedInterfaceCells({switchport:{state:'observed',observation:{trunk_allowed_vlans:{state:'none',ids:[],complete:true}}}});
assert.equal(none[6],'None (explicit)');
''')

    def test_models_compact_independently_and_preserve_full_saved_input(self):
        rows = [{'interface': f'Gi1/0/{i}', 'sources': {'interfaces': {'sha256': 'a' * 64}}} for i in range(140)]
        candidates = [{'name': f'Rack {i}'} for i in range(125)]
        report = {'devices': [{'derivations': {'schema_version': 1, 'features': [
            {'key': 'interface_model', 'rows': rows}, {'key': 'identity_refinement', 'candidates': candidates}]}}]}
        before = deepcopy(report)
        preview = compact_report(report)
        models = preview['devices'][0]['derivations']['features']
        self.assertEqual(len(models[0]['rows']), 100)
        self.assertEqual(models[0]['preview_rows_omitted'], 40)
        self.assertEqual(models[1]['preview_candidates_total'], 125)
        self.assertEqual(preview['ui_limits']['derived_rows_omitted'], 65)
        self.assertEqual(preview['ui_limits']['derived_lists_trimmed'], 2)
        self.assertTrue(preview['ui_limits']['active'])
        models[0]['rows'][0]['sources']['interfaces']['sha256'] = 'changed'
        self.assertEqual(report, before)

    def test_model_text_stays_inert_in_embedded_data_and_zero_large_values_survive(self):
        payload = '</script><img src=x onerror=alert(1)>\u2028'
        report = {'devices': [{'derivations': {'features': [{'key': 'interface_model', 'rows': [
            {'interface': payload, 'interface_observation': {'counters': {'zero': 0, 'large': 18446744073709551615}}}]}]}}]}
        page = build_html(compact_report(report))
        self.assertNotIn(payload, page)
        self.assertEqual(page.count('</script>'), 2)
        self.assertNotIn('.innerHTML', page)
        embedded = json.loads(re.search(r'<script id="atlas-report" type="application/json">(.*?)</script>', page, re.S).group(1))
        row = embedded['devices'][0]['derivations']['features'][0]['rows'][0]
        self.assertEqual(row['interface'], payload)
        self.assertEqual(row['interface_observation']['counters'], {'zero': 0, 'large': '18446744073709551615'})

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; full inspector syntax check skipped')
    def test_complete_inspector_script_has_valid_javascript_syntax(self):
        script = re.findall(r'<script>(.*?)</script>', build_html({}), re.S)[0]
        result = subprocess.run(['node', '--check'], input=script, capture_output=True,
                                text=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
