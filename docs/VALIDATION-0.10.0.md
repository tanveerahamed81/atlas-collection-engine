# Executed validation — v0.10.0

## Qualified local result

The frozen v0.10 package passed **805 unittest methods with zero failures, errors or skips in 38.647 seconds**. SSH dependencies were enabled: Python 3.12.16, AsyncSSH 2.24.2 and cryptography 51.0.1 on Linux. The package identity was identical before and after the run.

| Evidence | Observed result |
|---|---|
| Complete local suite | 805 passed; 0 skipped |
| New public methods | 34 projection methods and 8 delivery/integration methods; already included in 805 |
| Independent model probes | 24 passed; separate from the unittest count |
| Independent legacy probe | Saved explanation stayed `not_recorded`; all five saved file hashes unchanged |
| Full local log | 133,920 bytes; SHA-256 `28be4cc4e665bcea99624450ac439f2832a1ae16b88cd3ac63c9ae219285526f` |
| Package-file identity | `e06dbea353a864e7c18503929d5dcb45ba5d5a198cc0f95fcdc94cbc88565a9d` |
| Source identity audit | 22 source memberships; 46 claims; 94 anchor instances; 71 distinct byte ranges; zero issues |

The [machine-readable results](validation-0.10.0-results.json) retain exact implementation/test identities, source receipts, demo counts and the hosted matrix status. The [review record](REVIEW-0.10.0.md) explains the findings and repairs. Complete logs, REA outputs and private reproductions are retained separately.

## Behavior exercised

The new model tests cover accepted command/capture attribution, exact device and interface resolution, malformed address tails, multiple advertised peers, duplicate collection identities, self neighbors, partial parsing, unsupported devices, missing inline evidence, stale attempts, global budgets, one-sided versus reciprocal observations, repeated protocol rows and conflicting endpoint counterparts. They check deterministic output and input nonmutation.

The real collector integration tests run both synthetic platforms through collection and publication. They require four resolved protocol observations to become one reciprocal endpoint pair and require the original **31 XE** or **13 XR** captured attempts; the projection adds no device commands. The XE method additionally checks the two-direction count, saved projection, saved explanation and a restart that opens no connection and preserves report bytes. The XR method checks its recorded platform family and reciprocal evidence. Separately, both generated demos pass the public `verify` and `explain` commands. Legacy explanation does not silently apply the current model to an older saved snapshot.

The inspector checks exercise exact peer/capture navigation, ambiguous-device refusal, omission counts, inert embedded text, separate observation/direction counts and JavaScript syntax. These checks do not certify rendered browser geometry, accessibility conformance or device hardware.

## Generated examples

| Scenario | Raw captures | Eligible devices | Resolved observations | Endpoint pairs | Directions | CLI result |
|---|---:|---:|---:|---:|---:|---|
| IOS XE | 31 | 2 of 3 | 4 | 1 reciprocal | 2 | `demo=2`, `verify=0`, `explain=0` |
| IOS XR | 13 | 2 of 3 | 4 | 1 reciprocal | 2 | `demo=2`, `verify=0`, `explain=0` |

Both examples intentionally include an unsupported third device. Collection and projection therefore remain partial; the resolved endpoint pair does not change that outcome. Exit 2 is the expected partial-snapshot result. All example bytes were generated from the qualified package identity above. The output is synthetic, not a capture from production Cisco hardware.

## Preserved earlier observations and narrow test repair

The first whole-suite run passed 795 methods and skipped ten optional SSH methods because AsyncSSH was absent from that interpreter path. It ran 805 methods in 39.768 seconds. This dependency-limited run is not used as full SSH qualification.

The next run enabled the already available SSH dependencies. It ran all 805 methods in 41.687 seconds and failed the timeout subcase of `XRCollectionTests.test_timeout_or_disconnect_withholds_later_observations`: the saved assertion saw `lldp=skipped` instead of `timeout`. The failing report was not retained, so the exact earlier failed stage and runtime cause remain unknown. Its log is preserved with SHA-256 `f3180e75e8094d47d0c367fb5aa148a0fd744286592cf1991ebad29037a251d7`.

Four bounded replay probes then distinguished the test stages. With the original globally short deadlines, an injected 50 ms setup delay made setup time out and LLDP stay skipped. Scoping the short deadlines to LLDP allowed the same setup delay and reached the intended timeout or disconnect. The unmodified original timing case also reached the expected LLDP timeout. These probes demonstrate a harness mechanism; they do not prove the cause of the original failure. An auxiliary probe-receipt writer initially could not resolve dependency metadata. All four probe reports and logs had completed and were preserved; the receipt was recovered from those bytes without rerunning the probes.

The test-only correction applies 100 ms command and 20 ms idle limits to `show lldp neighbors detail`, while healthy identity and preparation keep the existing normal budgets. It restores limits in `finally`, explicitly requires successful preparation, and retains the original timeout/disconnect, later-command withholding and exact execution-sequence assertions. Real terminal execution remains in use. No production source, expected failure behavior or skip policy changed. An independent reviewer accepted the narrow correction. The final 805-method result above qualifies the repaired tree.

An earlier new-feature integration test also exposed `seal_state_projection_mismatch`: normal publication included topology while read-only finalization reconstruction did not. The projection was moved into the shared `EvidenceStore.build_report` path. The exact comparison was preserved. The repaired integration tests and the final suite exercise that shared path.

## Hosted matrix

[All six hosted jobs](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48710913036) passed at exact commit **`dc6788494a5c45dd6f67919970c8aaae8910022c`**. The saved run, job metadata and full decoded logs were independently checked against the six required OS/Python combinations, exact checkout, test totals, named skip policy and publication guard.

| Runner | Python runtime | Methods | Passed | Skipped | Test duration |
|---|---|---:|---:|---:|---:|
| ubuntu-latest | 3.11.18 | 805 | 805 | 0 | 44.775 s |
| ubuntu-latest | 3.12.16 | 805 | 805 | 0 | 62.720 s |
| ubuntu-latest | 3.13.18 | 805 | 805 | 0 | 49.115 s |
| windows-latest | 3.11.9 | 805 | 804 | 1 | 336.427 s |
| windows-latest | 3.12.10 | 805 | 804 | 1 | 372.655 s |
| windows-latest | 3.13.17 | 805 | 804 | 1 | 522.077 s |

Every job executed all **ten AsyncSSH-gated methods** and passed the publication guard: **159 intended Git files, zero findings**. Windows skips only `test_no_overwrite_race_in_non_link_atomic_fallback`, which models POSIX rename replacement semantics. No SSH method was skipped. Exact job IDs, durations, runtime versions, step results, named skip details and decoded-log hashes are retained in [validation-0.10.0-results.json](validation-0.10.0-results.json).

The final release documentation records these observed results after the tested candidate. Package, tests, workflows, tools, examples, packaging and launchers must remain byte-identical to that tested tree; the final checkout is verified against this boundary before packaging. A later metadata commit is not represented as a separately executed test tree.

## Source-review qualification and limits

Two fresh REA producers processed **18 distinct source files / 125,163 bytes**. Three files are explicitly historical emitted excerpts outside the indexed-original corpus; fifteen are indexed recovered originals. Four unchanged sources / 98,632 bytes reuse complete existing parents. All four required complete parent outputs are retained. The two new producers retain **765** and **630** semantic unknowns, respectively; complete selected-file parsing is not complete semantic recovery.

The independent audit verifies exact archive/index identity where applicable, canonical source nodes, selected bytes, slice hashes and byte-to-line mappings. Independent interpretation review is a separate activity with its actual scope recorded. Recovered vendor code and embedded SQL were not executed. Original carrier/source-map bytes, missing historical aliases and subscriptions, final graph orchestration, database custom functions/composite types and durable broker/database completion semantics remain unclosed.

The new Atlas relationship policy is independently authored and deliberately conservative. Reciprocal observations do not certify a physical link, simultaneous collection or forwarding reachability. Local manifests are unsigned. The package fingerprint does not attest Python, dependencies or device authenticity. No Windows executable, complete appliance replacement or production hardware certification is claimed.
