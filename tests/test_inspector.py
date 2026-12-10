"""Public-boundary checks for offline inspector generation and injection safety."""
import json
import math
import shutil
import subprocess
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from atlas_collector.inspector import build_html, compact_report, write_inspector


class InspectorTests(unittest.TestCase):
    def report(self):
        return {
            "mode": "synthetic_replay",
            "snapshot": {"id": "test-01", "status": "partial", "counts": {"partial": 1}},
            "devices": [{"address": "192.0.2.10", "state": "partial", "commands": []}],
            "events": [],
        }

    def embedded_data(self, page):
        match = re.search(r'<script id="atlas-report" type="application/json">(.*?)</script>', page, re.S)
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_preserves_complete_report(self):
        report = self.report()
        report["devices"][0]["commands"] = [{"key": "show", "attempts": [
            {"command": "show version", "raw_b64": "YWJjAP8=", "text": "abc\x00\ufffd", "sha256": "a" * 64}
        ]}]
        self.assertEqual(self.embedded_data(build_html(report)), report)

    def test_large_counters_display_exact_decimal_without_mutating_report(self):
        large = 18446744073709551614
        report = self.report()
        report['devices'][0]['facts'] = {'interfaces': {'rows': [
            {'counters': {'input_bytes': large, 'output_packets': 123}, 'present': True}
        ]}}
        embedded = self.embedded_data(build_html(report))
        row = embedded['devices'][0]['facts']['interfaces']['rows'][0]
        self.assertEqual(row['counters']['input_bytes'], str(large))
        self.assertEqual(row['counters']['output_packets'], 123)
        self.assertIs(row['present'], True)
        self.assertEqual(report['devices'][0]['facts']['interfaces']['rows'][0]['counters']['input_bytes'], large)

    def test_script_closing_and_html_metacharacters_are_inert(self):
        report = self.report()
        payload = '</script><img src=x onerror="alert(1)">&\u2028\u2029<!--'
        report["devices"][0]["address"] = payload
        report["events"] = [{"detail": payload}]
        page = build_html(report)
        self.assertNotIn(payload, page)
        self.assertEqual(self.embedded_data(page), report)
        self.assertEqual(page.count('</script>'), 2)
        self.assertIn('\\u003c/script\\u003e', page)
        self.assertIn('\\u2028', page)
        self.assertIn('\\u0026', page)

    def test_no_network_or_html_injection_sinks(self):
        page = build_html(self.report())
        self.assertNotRegex(page, r'<(?:script|link|iframe)[^>]+(?:src|href)=["\']https?://')
        self.assertNotIn('fetch(', page)
        self.assertNotIn('XMLHttpRequest', page)
        self.assertNotIn('.innerHTML', page)
        self.assertNotIn('insertAdjacentHTML', page)
        self.assertNotIn('document.write(', page)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("object-src 'none'", page)
        self.assertIn('.textContent=', page)

    def test_limit_checks_serialized_utf8_bytes(self):
        with patch('atlas_collector.inspector.MAX_REPORT_BYTES', 64):
            with self.assertRaisesRegex(ValueError, 'inspector limit'):
                build_html({"text": "\u03a9" * 40})
            build_html({"text": "ok"})

    def test_nonfinite_and_non_dictionary_inputs_rejected(self):
        for value in [math.nan, math.inf, -math.inf]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_html({"duration": value})
        with self.assertRaises(TypeError):
            build_html([])

    def test_empty_report_still_has_valid_data_and_empty_state(self):
        page = build_html({})
        self.assertEqual(self.embedded_data(page), {})
        self.assertIn('No device evidence is available', page)
        self.assertIn('No matching events were recorded', page)

    def test_write_inspector_creates_output_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'nested' / 'snapshot'
            result = write_inspector(output, self.report())
            self.assertEqual(result, (output / 'index.html').resolve())
            self.assertEqual(self.embedded_data(result.read_text(encoding='utf-8')), compact_report(self.report()))
            changed = self.report()
            changed['snapshot']['id'] = 'test-02'
            self.assertEqual(write_inspector(output, changed), result)
            self.assertEqual(self.embedded_data(result.read_text(encoding='utf-8')), compact_report(changed))
            self.assertEqual([p.name for p in output.iterdir()], ['index.html'])

    def test_invalid_report_does_not_replace_existing_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            result = write_inspector(output, self.report())
            before = result.read_bytes()
            with self.assertRaises(ValueError):
                write_inspector(output, {"value": math.nan})
            self.assertEqual(result.read_bytes(), before)

    def test_report_placeholder_inside_data_is_not_reinterpreted(self):
        report = {"label": "__ATLAS_REPORT_JSON__"}
        self.assertEqual(self.embedded_data(build_html(report)), report)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; runtime JS helper check skipped')
    def test_epoch_seconds_display_matches_iso_time_and_missing_time(self):
        page = build_html(self.report())
        helper = next(line for line in page.splitlines() if 'const shortDate = ' in line)
        result = subprocess.run(['node', '-e', helper + "\n"
            "if(shortDate(1700000000)!==shortDate('2023-11-14T22:13:20Z'))process.exit(1);"
            "if(shortDate(null)!=='Time not recorded')process.exit(2);"],
            # Hosted Windows can spend over 10s starting Node/locale data.
            # This is a correctness check, not a process-startup benchmark.
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; runtime JS helper check skipped')
    def test_omitted_raw_record_cannot_download_as_empty_bytes(self):
        page = build_html(self.report())
        helper = next(line for line in page.splitlines() if 'function rawBytes(attempt)' in line)
        code = "const object=v=>v&&typeof v==='object'?v:{};\n" + helper
        code += "\nif(rawBytes({raw_b64:'',inline_omitted:true})!==null)process.exit(1);"
        code += "if(rawBytes({raw_b64:''}).length!==0)process.exit(2);"
        result = subprocess.run(['node', '-e', code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_compact_report_bounds_counts_and_preserves_original(self):
        report = self.report()
        report['devices'] = [dict(report['devices'][0], facts={'arp': {'rows': list(range(140))}}) for _ in range(520)]
        report['events'] = [{'seq': i} for i in range(5012)]
        compact = compact_report(report)
        self.assertEqual(len(compact['devices']), 512)
        self.assertEqual(len(compact['events']), 5000)
        self.assertEqual(len(compact['devices'][0]['facts']['arp']['rows']), 100)
        self.assertEqual(compact['ui_limits']['devices_total'], 520)
        self.assertEqual(compact['ui_limits']['events_total'], 5012)
        self.assertEqual(compact['ui_limits']['fact_rows_omitted'], 512 * 40)
        self.assertTrue(compact['ui_limits']['active'])
        self.assertEqual(len(report['devices']), 520)
        self.assertEqual(len(report['events']), 5012)
        self.assertEqual(len(report['devices'][0]['facts']['arp']['rows']), 140)
        self.assertNotIn('ui_limits', report)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; diagnostic attribution check skipped')
    def test_parser_diagnostics_are_bound_to_their_recorded_attempt(self):
        page = build_html(self.report())
        helper = next(line for line in page.splitlines() if 'function parseDiagnosticsForAttempt(' in line)
        common = next(line for line in page.splitlines() if 'const object = ' in line)
        code = common + helper + r'''
const assert=require('node:assert/strict');
const command={parse_diagnostics:{attempt_index:1,recognized:false,unparsed_count:1,unparsed_lines:['unsupported record']}};
assert.equal(parseDiagnosticsForAttempt(command,0),null);
assert.deepEqual(parseDiagnosticsForAttempt(command,1),command.parse_diagnostics);
assert.equal(parseDiagnosticsForAttempt(command,2),null);
assert.equal(parseDiagnosticsForAttempt({parse_diagnostics:{recognized:false}},0),null);
assert.equal(parseDiagnosticsForAttempt({},0),null);
'''
        result = subprocess.run(['node', '-e', code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; display contract check skipped')
    def test_observation_tables_keep_incomplete_unknown_and_conflicting_values_visible(self):
        page = build_html(self.report())
        helpers = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        helpers = helpers[helpers.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        checks = r'''
const assert=require('node:assert/strict');
assert.equal(allowedVlans({state:'explicit',ids:[10],complete:false}),'Unknown / incomplete');
assert.equal(allowedVlans({state:'unknown',ids:[10],complete:true}),'Unknown / incomplete');
assert.equal(allowedVlans({state:'none',ids:[],complete:true}),'None (explicit)');
assert.equal(allowedVlans({state:'unobserved',ids:null,complete:false}),'Not observed');
assert.equal(allowedVlans({state:'all',ids:[],complete:false}),'Unknown / incomplete');
assert.equal(allowedVlans({state:'all',ids:null,complete:true}),'All VLANs (1–4094)');
assert.equal(observedVlan(null,null),'Not observed');
assert.equal(observedVlan(null,'none'),'none (no VLAN ID)');
assert.equal(observedVlan(10,null),'10');
const port=switchportCells({interface:'Gi1/0/1',operational_mode:'unknown',operational_mode_raw:'future-mode',conflicting_fields:['native_vlan'],source_span:{start_line:2,end_line:8}});
assert.equal(port[1],'unknown · future-mode');
assert.equal(port[2],'Not observed');
assert.equal(port[6],'Unknown / incomplete');
assert.equal(port[7],'Conflict: native_vlan');
assert.equal(port[8],'2–8');
const vlan=vlanCells({vlan_id:20,name:'<script>literal</script>',status:'future-status',status_normalized:'unknown'});
assert.equal(vlan[1],'<script>literal</script>');
assert.equal(vlan[3],'unknown');
'''
        result = subprocess.run(['node', '-e', common + helpers + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_compact_report_omits_largest_payload_and_keeps_evidence_metadata(self):
        report = self.report()
        report['devices'][0]['commands'] = [{'key': 'identity', 'attempts': [
            {'raw_b64': 'A' * 12000, 'text': 'output' * 1000, 'raw_path': 'artifacts/raw.bin', 'bytes': 9000, 'sha256': 'abc'},
            {'raw_b64': 'YWJj', 'text': 'abc', 'raw_path': 'artifacts/small.bin', 'bytes': 3, 'sha256': 'def'}]}]
        with patch('atlas_collector.inspector.MAX_REPORT_BYTES', 8192):
            compact = compact_report(report)
            build_html(compact)
        first, second = compact['devices'][0]['commands'][0]['attempts']
        self.assertTrue(first['inline_omitted'])
        self.assertEqual(first['raw_b64'], '')
        self.assertEqual(first['raw_path'], 'artifacts/raw.bin')
        self.assertEqual(first['sha256'], 'abc')
        self.assertEqual(first['bytes'], 9000)
        self.assertEqual(second['raw_b64'], 'YWJj')
        self.assertEqual(compact['ui_limits']['inline_attempts_omitted'], 1)
        self.assertEqual(report['devices'][0]['commands'][0]['attempts'][0]['raw_b64'], 'A' * 12000)

    @unittest.skipUnless(shutil.which('node'), 'Node is optional; routing display contract check skipped')
    def test_route_and_vrf_display_preserves_context_path_attribution_and_unknown_values(self):
        page = build_html(self.report())
        helpers = page.split('// Observation display helpers', 1)[1].split('// End observation display helpers.', 1)[0]
        helpers = helpers[helpers.index('\n'):]
        common = '\n'.join(line for line in page.splitlines()
                           if any(marker in line for marker in ('const object = ', 'const asArray = ', 'const str = ')))
        checks = r'''
const assert=require('node:assert/strict');
const route={address_family:'ipv4',routing_table:'default',vrf:null,prefix:'0.0.0.0/0',protocol_code:'S',candidate_default:true,complete:false,next_hops:[{kind:'via',address:'192.0.2.1',interface:'GigabitEthernet1/0/1',administrative_distance:1,metric:0},{kind:'via',address:'192.0.2.2',administrative_distance:110,metric:20,next_hop_vrf:'BLUE'}]};
const cells=routeCells(route);
assert.equal(cells[0],'Default · IPv4');
assert.equal(cells[4],'Incomplete / unknown');
const paths=cells[3].split('\n');
assert.ok(paths[0].includes('192.0.2.1')&&paths[0].includes('AD: 1 · Metric: 0'));
assert.ok(paths[1].includes('192.0.2.2')&&paths[1].includes('AD: 110 · Metric: 20'));
assert.ok(paths[1].includes('Interface: Not observed')&&paths[1].includes('Next-hop VRF: BLUE'));
assert.ok(routeContext({...route,vrf:'BLUE'}).startsWith('Unqualified context'));
assert.ok(routeContext({...route,address_family:'ipv6'}).startsWith('Unqualified context'));
assert.ok(routeContext({...route,routing_table:'BLUE'}).startsWith('Unqualified context'));
assert.equal(observedScalar(0),'0');
assert.equal(routePaths(Array.from({length:10},()=>({}))).split('\n').at(-1),'2 additional paths in the full report');
const notSeen={state:'unobserved',values:null,complete:false};
const observed={state:'observed',values:['64512:10'],complete:true};
assert.equal(observedCollection({state:'observed',values:['RT:64512:10'],complete:true}),'RT:64512:10');
assert.equal(observedCollection(notSeen),'Not observed');
assert.equal(observedCollection({state:'observed',values:[],complete:true}),'Unknown / incomplete');
assert.equal(observedCollection({state:'unknown',values:['64512:10'],observed_count:1,complete:false}),'Unknown / incomplete (1 token observations)');
assert.equal(observedCollection({state:'explicit_none',values:[],complete:true}),'None (explicit)');
const vrf=vrfCells({name:'<script>literal</script>',interfaces:notSeen,address_families:[{family:'ipv4',import_targets:observed,export_targets:notSeen},{family:'ipv6',import_targets:notSeen,export_targets:observed}],conflicting_fields:['route_distinguisher']});
assert.equal(vrf[0],'<script>literal</script>');
assert.equal(vrf[1],'Not observed');
assert.equal(vrf[3],'Not observed');
assert.equal(vrf[4].split('\n')[0],'IPv4 · Import: 64512:10 · Export: Not observed');
assert.equal(vrf[4].split('\n')[1],'IPv6 · Import: Not observed · Export: 64512:10');
assert.equal(vrf[5],'Conflict: route_distinguisher');
assert.equal(filterObservationRows([route],routeCells,' BLUE ').length,1);
assert.equal(filterObservationRows([route],routeCells,'192.0.2.254').length,0);
assert.equal(filterObservationRows([route],routeCells,'').length,1);
assert.equal(route.next_hops.length,2);
'''
        result = subprocess.run(['node', '-e', common + helpers + checks],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Filter displayed values', page)
        self.assertIn('Use report.json for all collected rows.', page)

    def test_compaction_refuses_unbounded_non_preview_fields(self):
        with patch('atlas_collector.inspector.MAX_REPORT_BYTES', 4096):
            with self.assertRaisesRegex(ValueError, 'after preview compaction'):
                compact_report({'unknown_payload': 'x' * 5000})

    def test_accessible_controls_and_provenance_labels_present(self):
        page = build_html(self.report())
        for marker in ['aria-live="polite"', 'aria-pressed="true"', 'prefers-reduced-motion',
                       'Synthetic replay evidence.', 'Raw channel bytes', 'Needs attention',
                       'aria-label="Choose command attempt"']:
            if marker == 'aria-label="Choose command attempt"':
                self.assertIn("setAttribute('aria-label','Choose command attempt')", page)
            else:
                self.assertIn(marker, page)


if __name__ == '__main__':
    unittest.main()
