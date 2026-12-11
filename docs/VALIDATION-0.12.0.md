# Validation — v0.12.0

**LOCAL-AND-HOSTED-QUALIFIED / TESTED IMPLEMENTATION PUBLISHED.** The repaired inputs passed a fresh full local run of **874 unittest methods with zero failures, errors or skips**, including all **10 optional AsyncSSH methods**. At [tested commit `bd03c6eb36d69c58042d25a6f9ab73e3fbbec436`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/bd03c6eb36d69c58042d25a6f9ab73e3fbbec436), [GitHub run 48818670726](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726) passed all six Ubuntu/Windows jobs on Python 3.11, 3.12 and 3.13. Each job reported all 874 expected method identities, all ten SSH methods passed, and the 188-file publication guard was clean. The failed earlier matrix, bounded two-test fixture repair and both local qualification histories remain preserved below. Package and replay-demo evidence is unchanged. The [machine-readable result](validation-0.12.0-results.json) binds the exact current local inputs, hosted jobs and retained evidence identities.

## Qualification identity

| Item | Recorded value |
|---|---|
| Prior public baseline | [`407bd98d739745f0b404fb145406da79d21f0df0`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/407bd98d739745f0b404fb145406da79d21f0df0) |
| Release | `0.12.0`, engineering preview |
| Local qualification | 874 methods; 874 passed; zero skips; 10 successful SSH methods |
| Python | 3.12.16 |
| AsyncSSH / cryptography | 2.24.2 / 51.0.1 |
| Test-reported duration | 78.194 seconds |
| Wrapper duration | 78.605 seconds |
| Frozen input stability | All 80 inputs unchanged during the fresh run; only the reviewed test file differs from the initial local qualification |
| Package identity | `e8eabdee047d2380e7c6fbafeec5898a37cf5428ae64e9336fd30d0fc099b12c` |
| Package identity scope | Exact relative paths and bytes of 38 regular package files; not dependency or runtime attestation |
| Prior complete v0.12 candidate | [`dd98e3ae75d14aa1d2edb88737324240b9009ec0`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/dd98e3ae75d14aa1d2edb88737324240b9009ec0); hosted matrix failed |
| Published test-only repair | [`a9d10659a3881bbe3764bbe16c25c73c9ae38336`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/a9d10659a3881bbe3764bbe16c25c73c9ae38336), with CI skipped; not a qualified complete release |
| v0.12 tested repaired implementation | [`bd03c6eb36d69c58042d25a6f9ab73e3fbbec436`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/bd03c6eb36d69c58042d25a6f9ab73e3fbbec436) |
| Current repaired hosted matrix | [Run 48818670726, attempt 1](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726); six successful jobs; 188 files / zero guard findings |

The full command was `python -m unittest discover -s tests -v`, with the optional SSH dependencies installed. An independent reviewer matched every terminal outcome to its exact method ID, compared the resulting 874 identities with the saved inventory and an inert enumeration of the test source, and rehashed all 80 recorded inputs. The qualified implementation is a change from the named baseline; the baseline itself is not presented as the v0.12 tested commit.

The repaired exact commit met the Ubuntu/Windows × Python 3.11/3.12/3.13 hosted gate detailed below. Earlier release results and the five successful jobs from the failed v0.12 matrix remain historical and were not inherited.

| Current repaired local evidence | Bytes | SHA-256 |
|---|---:|---|
| Full unittest log | 168,637 | `ee382c3c74c351a35ce6330502faa6614041d296eca1b0a7065f6003bed59f0f` |
| Local receipt with all method outcomes | 159,211 | `faf573d530bac16c8d4ad04018cc590e952ae9c7e65566f6be92e2ef366e8886` |
| Current exact CI method inventory | 221,005 | `d1a0d9f41184de817a7a65971b5dc8b1d7866644f916186b9a4b58d33f531b10` |
| Independent repaired-log/input review | 5,149 | `1a1ffc4f60df62df1a18067f1c969a3aab6bea65620dc62482f81eefd9aaff33` |

## Hosted CI at the exact tested revision

[Run 48818670726](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726) is a completed successful `push` run at `bd03c6eb36d69c58042d25a6f9ab73e3fbbec436`, attempt 1. All six job heads and checkout literals match this SHA. Full provider run/jobs responses, complete decoded logs, full steps and independent step summaries were retained and reconciled. Each log was reparsed against the frozen 874-method inventory; a summary line alone was not accepted as proof.

| Job | Requested / actual Python | Methods passed / skipped | SSH passed | Test seconds | Guard files / findings |
|---|---|---:|---:|---:|---:|
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219495) | 3.11 / 3.11.18 | 874 / 0 | 10 | 40.692 | 188 / 0 |
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219347) | 3.12 / 3.12.16 | 874 / 0 | 10 | 68.842 | 188 / 0 |
| [ubuntu-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219761) | 3.13 / 3.13.18 | 874 / 0 | 10 | 44.576 | 188 / 0 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219450) | 3.11 / 3.11.9 | 873 / 1 | 10 | 413.449 | 188 / 0 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101218788) | 3.12 / 3.12.10 | 873 / 1 | 10 | 400.942 | 188 / 0 |
| [windows-latest](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219463) | 3.13 / 3.13.17 | 873 / 1 | 10 | 403.178 | 188 / 0 |

Across the six jobs, **5,244 named method results** were checked: **5,241 passed and three were skipped**. Each Windows job skips only `test_no_overwrite_race_in_non_link_atomic_fallback`, with the exact reason `models POSIX rename replacement semantics`. Ubuntu skips none. All **60 SSH method executions** passed; no SSH skip was accepted. These remain authored loopback-emulator tests, not hardware certification.

The strict CI receipt is `rea-v120/ci/final/ci-results.json` (45,482 bytes), SHA-256 `498835b832c02b7fa49fdfde021d84b831ea555e88ef2f09aa149ec0571813fc`. The full logs remain private; the following identities bind the exact UTF-8 encoding of the connector-returned decoded logs, not compressed HTTP archive bytes. Public job links above provide the hosted context.

| Job ID | Log bytes | SHA-256 |
|---|---:|---|
| [150101219495](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219495) | 191,414 | `fd825822f128d8bf23ac545c517611d316ee9574cc4ea291ffaa73a2a953dee6` |
| [150101219347](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219347) | 203,554 | `aab9387ef3f6c556f2927632b5bf87c0ea92220f7d3c83139b1d25cdc94d4aad` |
| [150101219761](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219761) | 193,297 | `f49f89ec254940d3ca8debff1ce82f43344df144cbecb5b2ef4ea1ab9c30b41e` |
| [150101219450](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219450) | 404,995 | `a2ee1dda0476ff332d1591050b74974fc01d8cf83d8ba5c33695d05aaf525fc7` |
| [150101218788](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101218788) | 268,995 | `86e869e5ffd4b8e8d4c20af0810558c22c7974985de86d86efeb9f18c823ede1` |
| [150101219463](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726/job/150101219463) | 296,501 | `1a1aa1dfe01f7b39b5e273d1d2c4670d0c360be4333c76d639ed105739096ccd` |

The first publication candidate was excluded after the exact two-example byte comparison described below. The later complete candidate dd98e3ae failed its matrix and remains separately recorded. This successful qualification applies only to the fresh repaired commit and run named above; no successful job from a previous run was inherited.

## What changed and what was exercised

The [route contradiction policy](route-conflicts-v0.12.0.md) fixes an order-dependent omission in the original Atlas parser. Repeated observations could belong to a contradictory prefix or next-hop group while some earlier or later equal members lacked the conflict flag. The repair marks every retained member once a contradiction exists, preserves observations and source spans, and keeps separate command contexts isolated. It selects no winning route.

The inspector now displays recorded duplicate and conflict flags, including a row-level summary when a conflicting path is beyond its eight-path preview. Parsing completeness remains a distinct fact. A syntactically complete row can carry contradictory observations; its display must preserve both facts.

Fifteen new unittest methods were added above the 859-method baseline: **14 route-group methods and one saved-result delivery method**. They exercise observation order, equal repetitions, protocol/distance changes, interleaved groups, normalized identity and VRF separation, command isolation, age retention, retained-path limits, preview truncation and JavaScript display projection. The delivery test drives synthetic default and named-VRF contradictions through the real original-Atlas collector, raw capture storage, report sealing, verification, explanation and reopening without another session. [Tests](../tests/test_route_groups.py) · [Delivery test](../tests/test_route_group_delivery.py)

The existing suite continues to exercise transport deadlines, trusted/unknown/changed SSH host keys, command fallback, unsupported identity, malformed input, scope limits, discovery cycles, named-VRF planning, IOS XR collection, provenance, local-address observations, relationships and durable finalization. These are tests of the independent Atlas implementation. The loopback SSH methods use authored emulators and do not establish hardware behavior. JavaScript checks exercise generated display helpers and do not constitute visual browser certification.

## Finite behavior probes have their own denominator

| Executed original-Atlas check | Before repair | After repair | Scope |
|---|---:|---:|---|
| Finite group oracle | 252/648 passed; 396 failed | 648/648 passed | Metric tuples of length three or four from `{20, 30, 40}`, prefix/next-hop groups, default/BLUE/literally named `default` contexts |
| Independent boundary probes | 4/8 passed | 8/8 passed | Final admitted versus first omitted prefix row, interleaved groups, normalized interfaces, next-hop VRFs, age-only differences, candidate-default changes and a late context fence |
| Independent display assertions | Not used as a before total | 6/6 passed | Strict recorded booleans, duplicate-only paths, complete-but-conflicting rows and a conflict beyond the path preview |

The 648 cases are a finite product of authored choices, not 648 unittest methods or appliance paths. The eight independent cases deliberately add boundary checks, including row 4,096 and omitted row 4,097. These counts are not added to the 874-method inventory, and no universal grammar or forwarding-equivalence claim follows from them.

The initial independent boundary wrapper incorrectly expected a late record-limit string to survive the existing 100-message diagnostic cap. Both old and repaired code retained the intended 4,096 rows and zero flags for the omitted contradiction. The reviewer preserved that first wrapper and corrected the expectation to require the full 4,096 diagnostic event count plus exactly 100 retained messages. No product code changed for this review-wrapper correction. [Review](REVIEW-0.12.0.md)

## Failed hosted candidate and bounded fixture repair

[Run 48810704104, attempt 1](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48810704104) tested exact candidate `dd98e3ae75d14aa1d2edb88737324240b9009ec0`. Five matrix jobs passed. Windows/Python 3.12 completed with **871 successful methods, two errors and the one permitted POSIX-only skip**. Across all six jobs, the retained full logs reconcile **5,244 named method outcomes: 5,239 `ok`, two `ERROR`, and three permitted Windows skips**. All **60 SSH method executions passed**. The strict six-job success gate refused qualification; no rerun, cancellation or success-metadata promotion occurred for this candidate. The failed job did not reach its repository guard step; the five successful jobs each reported 188 intended files and zero findings.

| Failed Windows/Python 3.12 method | Retained error |
|---|---|
| `test_preparation_actual_command_mismatch_invalidates_session` | The expected `session_paging` command was absent; the helper's `next(...)` raised `StopIteration`, surfaced as `RuntimeError: coroutine raised StopIteration` |
| `test_vrf_ip_like_name_and_route_next_hops_never_expand_discovery` | `KeyError: 'neighbors'` when reading the expected device result |

These tracebacks prove missing expected result fields. They do **not** uniquely establish lease expiry, an earlier identity timeout, or another lifecycle cause. Slow asyncio callback reports are observations, not a causal proof. Controlled fixture probes are separately recorded and are not substituted for the failed hosted log.

Only those two non-timing semantic tests now use an authored deterministic `DeviceSession` boundary and a fixed clock on their own `StateStore`. The real collector, evidence storage, accepted-artifact attribution, identity checks, route planning, parsers, derivations and discovery-scope logic remain exercised. The repair preserves every original semantic assertion and adds explicit prerequisites for accepted state/artifact/identity/route evidence. Its helper refuses unknown commands, unopened sessions, delayed/non-text replies and success fixtures containing failure headers; the existing unsupported MAC-command alternative remains an explicit unsupported result.

Independent review found the other **24 test-method ASTs in that module unchanged**, including dedicated ReplaySession deadline, cancellation and stale-completion tests. The original Replay and collector factories remain unchanged. Nine bounded guard probes passed. No production timeout, lease policy, package source, configuration or workflow changed. A new full local run then passed the same 874 named methods and all ten SSH methods with the exact repaired test input; this later execution is distinct from the initial same-log verifier correction below.

| Failure/repair evidence | Bytes | SHA-256 |
|---|---:|---|
| Failed Windows/Python 3.12 full log | 339,693 | `ba4fa8bdec8c7d964dd22344863848d82513b2e50876ed485e5dd713f37fb0a8` |
| Complete failed-matrix analysis | 11,594 | `fd5cc0e58fdaef1e82f5664a62c21e20644cbfc5afd08faaaf188e7bd7e9c630` |
| Failed-candidate archive index | 13,796 | `01beb617a1ec42ce6f3fada83f65b24514676624871997e0ff8d5a99ae95f16f` |
| Repaired test file | 31,978 | `f9d14c06c6c7e77e9751ac30d9b1fe0c8d645f94c20002f3a7938c1d0ac1ab74` |
| Independent fixture repair review | 11,830 | `0a42fa82a78963aa68fcc1c151e76c6afc92918d694aa9f67c30fb29eb64443c` |

## The initial local verifier correction preserved its actual test run

For the initial 86.078-second local test run, the first qualification receipt marked the verification result false even though the test process exited 0 and the complete log ended with `Ran 874 tests` and `OK`. Its SSH classifier expected success on the same line as the method header. Warning/debug output split two successful SSH methods across multiple lines.

The corrected verifier read the **same retained raw log**. It required an exact method header and one terminal result before the next header, rather than accepting a header or the overall summary as a pass. The independent reviewer reproduced the complete 874-method result and verified all ten SSH outcomes. In particular, the authentication-failure method starts at log line 163 and terminates `ok` at line 174; the full SSH collection method starts at line 175 and terminates at line 176.

The initial false receipt and its verifier remain retained. They bind the same raw log and frozen inputs as the corrected receipt. The test suite was not rerun, product inputs were not changed, and no skip or retry was used to repair the reporting assumption.

| Initial local evidence, preserved unchanged | Bytes | SHA-256 |
|---|---:|---|
| Full unittest log | 178,180 | `bf306e244f545f85581a6ac5b19e7f4863ff5aba85d80867856552dc7c7c2b4e` |
| Exact method inventory | 131,703 | `e4e19b659655cec551895d8a7de4ab369aee05f1b0a392339f70877a0bafc22b` |
| Corrected local receipt | 29,678 | `01223da8398c113fd53a5b3b906309c741d918d6b78f8d5fd2466d55bfe6595e` |
| Independent implementation/log review | 27,470 | `20c169327b55d2251c73837e380d2e26844f6c3785de5f0175af15ffc0b7a115` |

The JSON result preserves the original complete local object unchanged under `qualification_history.initial_local`, including all 80 original input identities, the original verifier receipt and the separate pre-repair/parser-only failure receipts. Its `local` field binds the later repaired run and current inputs. The two runs and their log line references are not conflated.

## Package qualification

A wheel built from an isolated source copy contains **38 package source files** with bytes equal to the frozen inputs. Inspection checked all wheel `RECORD` hashes, the console entry point, metadata version `0.12.0`, and 43 total archive members. The package receipt separately binds the 38 package files and `pyproject.toml`.

The isolated installation ran the authored demo with its expected partial exit code 2 and passed `verify` with exit code 0. The installed smoke check confirmed its module origin, version, route-group fix, IP-interface parser and exact implementation identity. No build dependency was downloaded for this qualification, and the demo opened no device connection.

| Package artifact | Bytes | SHA-256 |
|---|---:|---|
| `atlas_collection_engine-0.12.0-py3-none-any.whl` | 167,007 | `e89a1485f49e9cd44daa606f0c5062f61363c8e2227dde89f23957350b0b48f3` |
| Package qualification receipt | 8,394 | `db918b2a624dc865b02255816b8f690bd6af4abb20b0ebe41a348e4890414c8e` |
| README snapshot embedded at build time | 36,871 | `1927332d31233455058618192c6ff05ed0788340fb09d2b9afa41c82afb89cdb` |

The wheel contains the README snapshot from build time. Later documentation-only updates may change the repository README; this receipt does not pretend those metadata bytes are identical. The 38 executable package file identities are independently bound and remain the authority for code equality. This is a Python-wheel qualification, not a packaged Windows executable or operational deployment certification.

## Authored replay demos

Both scenarios were generated with `python -m atlas_collector demo`, then checked with the public `verify` and `explain` commands. Each has two complete devices and one deliberately unsupported device. The snapshot is therefore partial and the demo exits **2 by design**; `verify` and `explain` each exit **0**. Both runs opened zero network connections.

| Scenario | Accepted command captures | Files verified by the public command | Relationship observations | Demo / verify / explain exits |
|---|---:|---:|---|---|
| IOS XE | 33 | 71 | Four resolved protocol observations; one reciprocal endpoint pair | 2 / 0 / 0 |
| IOS XR | 13 | 31 | Four resolved protocol observations; one reciprocal endpoint pair | 2 / 0 / 0 |

The XE example retains the existing complete local-address feature on each admitted device: five interface records, four numbered addresses and one borrowed reference. XR does not gain an XE-only local-address feature or command. Fixture addresses are documentation addresses; these examples are not captured hardware output.

The first Git publication added exactly one terminal LF (`0a`) after `</html>` in each saved example. Full Git comparison rejected that revision as byte-identical to the original frozen candidate. The revised publication candidate records both identities explicitly: `generated_example` and `sealed_files` retain the original demo bytes; `public_example` binds the files below. The complete generated byte sequence is an unchanged prefix of each published file. This is a bounded text publication transform, not a regenerated demo or an appliance execution. The machine-readable result binds the exact normalization receipt.

| Public example | Bytes | SHA-256 |
|---|---:|---|
| [XE inspector](../examples/demo-inspector.html) | 259,190 | `6c23e1fad3b354d0600ec9d3ea16a18f387d6c9e4e6abb172dc3542250f8d755` |
| [XR inspector](../examples/demo-xr-inspector.html) | 148,952 | `4d013434274b86c7390c07b4cb8fb81b4772c86234471ed367c4eeaf33e6f920` |

## Source reconstruction is qualified separately

The two new behavioral studies used actual REA retained-parent analysis and independent source review. They add **26 fresh selected sources / 185,721 bytes**, reuse seven previous source memberships, and publish **58 claims with 111 claim-anchor instances**. The 24 conditional source scenarios remain **static, unexecuted appliance scenarios**; they are not added to any Atlas runtime test count. [Deep reconstruction](REA-DEEP-RECONSTRUCTION-0.12.0.md)

| Behavioral study | Fresh sources / bytes | Reused sources | Claims / anchors | Static scenarios | Semantic unknowns |
|---|---:|---:|---:|---:|---:|
| [Route application](reconstruction-route-application-v0.12.0.md) | 17 / 162,032 | 5 | 31 / 69 | 12 | 5,672 |
| [Replay and cleanup boundaries](reconstruction-replay-boundaries-v0.12.0.md) | 9 / 23,689 | 2 | 27 / 42 | 12 | 482 |

All 26 fresh selected bodies parsed, but semantic coverage remains unknown. Route-application coverage is partial; replay application coverage is complete only within its selected input set. Independent reviews passed after recorded corrections, including normalization timing/type precision and the distinction between successful JSON parsing and successful field extraction before deletion. No recovered JavaScript, SQL, broker or appliance process was executed.

The separate [coverage census](REA-COVERAGE-v0.12.0.md) inventories retained syntax and verifies source/function-range records. Its denominator is not a semantic audit, runtime-reachability proof, or execution of every function. It does not establish coverage of all 757 packages. Original carrier/source-map provenance and the missing database/alias/caller boundaries remain qualified in the source ledgers.

## Delivery and remaining limits

The tested implementation is published at [`bd03c6eb36d69c58042d25a6f9ab73e3fbbec436`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/bd03c6eb36d69c58042d25a6f9ab73e3fbbec436) and its exact six-job hosted run is qualified above. This metadata update changes only `README.md`, this validation chapter and its JSON result; execution, tests, workflows, source-study artifacts and generated/published demo identities remain unchanged. The exact metadata-final main SHA is bound by the separate final Git-tree/checkpoint receipt and delivery report, avoiding a self-reference inside a committed file.

The [review record](REVIEW-0.12.0.md) remains an unchanged, dated prepublication checkpoint. Its statements that delivery and hosted CI were pending **at that checkpoint** remain historical facts; this validation record supplies the later delivery result. Both local test/log/input histories, the failed hosted run and two-test fixture repair, the wheel's build-time README snapshot qualification, the initial byte-equality rejection, and both generated and normalized public example identities are preserved. Authorized hardware output, operational deployment behavior and full proprietary-engine parity remain outside this qualification.
