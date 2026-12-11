# Validation — v0.11.0

The frozen local implementation passed **859 tests with zero skips**, including all **ten optional AsyncSSH methods**. This is 54 new methods above the v0.10 baseline: 21 parser methods, 26 model methods and seven delivery/preview methods. Independent source and implementation reviews passed after corrections. The [machine-readable result](validation-0.11.0-results.json) records the exact identities and scope.

## Qualification identity

| Item | Recorded value |
|---|---|
| Prior public baseline | `5dea282e4fdf223d240ee32de3e943f522887d50` |
| Release | `0.11.0`, engineering preview |
| Package identity | `bba44445536f2721770a21eb7b49a0b5eb05a24ad4abd2745bc732e512465309` |
| Package identity scope | Exact paths and bytes of 38 regular package files; not runtime or dependency attestation |
| Python | 3.12.16 |
| AsyncSSH / cryptography | 2.24.2 / 51.0.1 |
| Local full run | 859 methods, zero failures, zero errors, zero skips |
| Input stability | All 78 recorded implementation/test/workflow inputs unchanged across the run |
| Hosted matrix | [All six jobs passed](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806); exact methods, SSH execution, steps and full logs verified |
| Tested Git commit | [`083286727b152b1162b3f44d5cd37f4229018ac4`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/083286727b152b1162b3f44d5cd37f4229018ac4) |

The qualification command is `python -m unittest discover -s tests -v` with the pinned optional SSH dependencies installed. A separate reviewer independently matched all 859 unique method IDs and their successful outcomes to the retained log, derived the ten optional SSH methods from the gated test classes, and rechecked all 78 frozen input hashes.

All six hosted jobs passed at the exact tested commit. Each job reported 859 methods. Ubuntu passed all 859; Windows passed 858 and skipped only `test_no_overwrite_race_in_non_link_atomic_fallback`, with the exact reason `models POSIX rename replacement semantics`. Every job executed all ten SSH methods successfully and passed installation, the full suite and the 174-file publication guard.

| Runner | Python runtime | Passed | Skipped | SSH methods passed | Test seconds |
|---|---|---:|---:|---:|---:|
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988690344) | 3.11.18 | 859 | 0 | 10 | 55.228 |
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988690331) | 3.12.16 | 859 | 0 | 10 | 64.904 |
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988690520) | 3.13.18 | 859 | 0 | 10 | 44.355 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988689599) | 3.11.9 | 858 | 1 | 10 | 384.952 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988690150) | 3.12.10 | 858 | 1 | 10 | 364.168 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806/job/149988690235) | 3.13.17 | 858 | 1 | 10 | 457.005 |

The evidence check reparsed all 5,154 method outcomes across the six jobs, including 60 successful SSH executions. The complete provider run/job/step responses and exact decoded logs are retained with hashes. This total is six executions of the same 859-method inventory, not 5,154 distinct tests.

The final follow-up changes only this document, its JSON receipt and the README. Package code, tests, workflow, tooling and generated examples remain byte-identical to the tested commit. The exact final publication commit is bound externally by the private checkpoint receipt.

## What was exercised

The dedicated IPv4 parser tests cover prefix and dotted-mask forms, host-mask refusal, primary/secondary distinctions, ordinary/tunnel VRFs, borrowed references, disabled-IP records, malformed controls and boundaries, conflicting fields, duplicate records and whole-input limits.

The model tests cover command/attempt attribution, exact field lines, malformed source spans, invalid containers, context separation, duplicate/colliding addresses, withheld candidates remaining in the ambiguity denominator, partial evidence, non-mutation and bounded failure. Every derived address remains excluded from correlation.

The delivery tests pass through the public collector, raw capture, queue acceptance, device artifact, manifest, explanation and finalized-snapshot reopening. They verify the literal command/parser binding, unsupported-command behavior, exact address-source excerpts, saved-model preservation, legacy absence, bounded nested previews and distinct conflict/reference display. JavaScript helper tests and the full inspector syntax check run under Node. These checks do not constitute a visual browser certification.

The existing suite continues to cover trusted SSH, unknown/changed host keys, transport deadlines, paging, command fallback, unsupported identity, malformed input, device leases, scope limits, discovery cycles, named-VRF planning, XR collection, provenance, relationships and durable finalization recovery. The new feature does not change the topology matching policy.

## Generated examples

Both examples were generated through `python -m atlas_collector demo`, then passed the public `verify` and `explain` commands.

| Scenario | Accepted command captures | Local-address result | Relationship result | Exit behavior |
|---|---:|---|---|---|
| IOS XE | 33 | Two complete local-address features; five interface records, four numbered addresses and one borrowed reference per admitted device | Four resolved protocol observations, one reciprocal endpoint pair | Demo 2; verify 0; explain 0 |
| IOS XR | 13 | No new applicable local-address feature or XE command | Four resolved protocol observations, one reciprocal endpoint pair | Demo 2; verify 0; explain 0 |

The demo's third device is deliberately unsupported. The resulting partial snapshot and exit code 2 are expected. All fixture addresses are documentation addresses, and replay opens no network connection.

| Public example | Bytes | SHA-256 |
|---|---:|---|
| [XE inspector](../examples/demo-inspector.html) | 258,677 | `cf2ce7d32e65bb944c8a238775c05ff0cc6c589b0d7b8007afe2a5560540f8fe` |
| [XR inspector](../examples/demo-xr-inspector.html) | 148,442 | `48422026625551e6c940020366961c92a70f6c6d349bf7529f9213d1f9b24c9d` |

## Installed-package qualification

A wheel built from an isolated copy contains all 38 package source files with bytes equal to the frozen inputs. Every wheel `RECORD` digest and the console entry point passed inspection. An isolated installation generated the authored demo with its expected partial exit code 2, passed `verify` with exit code 0, and passed installed-module-origin, version, parser and implementation-identity checks. The build used no downloaded dependency.

The first installed-smoke wrapper had a Python string-quoting error. Its failed log is retained; correcting the wrapper required no product-code change. The corrected package qualification passed. The inspected wheel embeds the README from before hosted-result publication; its executable package files match the tested code. This is package delivery evidence, not a packaged Windows executable or hardware qualification.

## Actual saved-snapshot compatibility

An independent probe opened the restored v0.10 XE and XR snapshots with the new read-only explanation path. It verified 31 and 13 capture references respectively and preserved all 108 files byte for byte. Recorded derivations and topology remained unchanged apart from bounded preview metadata in the returned explanation. No new parser or model was run, and no new IP-address feature was invented. [Review details](REVIEW-0.11.0.md)

## Source qualification is separate

The fresh source work analyzed 29 selected bodies / 299,709 bytes in two REA parents. Seven unchanged source memberships reused prior parents. The public ledgers record 54 claims, of which 49 have 111 exact byte anchors. The root audit checked all source hashes, canonical module identities, line/byte mappings and slice hashes; independent reviewers checked the interpretations.

All 29 fresh files parsed, but REA application coverage remains partial and semantic coverage remains unknown. Retained semantic unknowns total 12,477. No recovered module or SQL was executed. Source-map and carrier identity remains inherited index metadata because those bytes are absent. These results do not establish the missing final completion coordinator, deployed database behavior or proprietary-engine equivalence.

## Preserved failures and repairs

The [first hosted candidate](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48784273922), commit `c540c6101b33ea8deeef3cef3f1a447ae209d756`, passed five jobs and failed Windows Python 3.13. Its named-VRF cancellation fixture timed out at the two-second readiness wait before reaching its cancellation assertions. Fixture workers then outlived database cleanup and produced secondary shutdown errors. The repair changes only that test: a bounded 15-second readiness/completion allowance and unconditional cancel/drain before cleanup. The receive-event synchronization and every cancellation, raw-evidence, context and later-command assertion remain intact. An independent probe added a three-second prerequisite delay: the old guard failed, while the repaired test passed all eight original assertions and drained its workers. A separate forced readiness failure also drained before database close. These are Linux replay probes; Windows qualification comes from the new hosted jobs. The repaired test inputs passed a fresh full local 859-method run with zero skips, then the six-job matrix above. The first run, all six original job logs and the original local qualification remain retained; the failed run is not relabeled successful.

The initial integration run executed 832 methods while the new test inventory was still being completed. Three older collector fixtures lacked a response for `show ip interface`, causing expected-complete assertions to fail. The fixtures and exact command lists were updated; their 50-method group passed. The final frozen run includes all 859 methods and passes.

Independent model review reproduced an ambiguity-report defect in which withheld duplicate-interface candidates disappeared from the collision denominator. The implementation was repaired and three regressions were added. The independent reviewer replayed the original and unknown-context counterexamples successfully. Display conflict states and nested-address preview bounds were also corrected before the final full run.

The initial local receipt's SSH-method classifier initially used an incorrect XR class and omitted the transport class. It was corrected by reading the same retained full log and checking all three optional-SSH classes; the test run was not repeated for a reporting-format correction. The independent reviewer separately derived and confirmed the ten-method set.

Initial logs, source-review findings, exact repairs and final receipts are retained. The remaining qualification work is an authorized hardware-lab corpus, broader real-output grammar and operational deployment testing. This release is not a packaged Windows executable or a fully reconstructed proprietary appliance.
