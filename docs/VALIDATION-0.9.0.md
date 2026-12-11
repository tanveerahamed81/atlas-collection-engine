# Executed validation — v0.9.0

## Local result

The frozen v0.9 implementation passed **763 unittest methods with zero skips in 37.930 seconds**, with the optional SSH dependencies enabled. This includes **33 new finalization methods**; it does not add them again to the suite total. The separate focused finalization run passed 33 methods in 5.144 seconds.

| Evidence | Result |
|---|---|
| Full local suite | 763 passed, 0 failed, 0 errors, 0 skipped |
| Final full log | 126,203 bytes; SHA-256 `9b052ac3ef97029cca21d1e908c6fcb6ee9c6379f00e5eb1564c9856292f5707` |
| Package-file identity | `99147ae297e4e8f016f0f05130c0473998e46c5958f5188d2d3012bdbd6c2a43` |
| Independent actual CLI checks | 8 distinct cases passed; separate from unittest count |
| Fresh source producers | 3 completed REA analyses, 44 distinct fresh source identities |
| Source integrity reconciliation | 52 distinct fresh/reused source identities; 125 line-anchor occurrences; zero issues |

The [machine-readable result](validation-0.9.0-results.json) records exact implementation/test hashes, demo file identities, source totals, review receipt hashes and the hosted matrix status. Complete local logs and private reproductions are retained outside the public repository.

The first local implementation run exposed the initial mode-policy and integration issues. Two intermediate suites overlapped source edits and correctly hit the existing package-continuity guard. Those logs remain nonqualifying. The earlier frozen 763-test run passed before the hosted test-harness corrections. The new frozen full log above qualifies the corrected test tree. [Review and repairs](REVIEW-0.9.0.md)

## Behavior exercised

The new tests cover all five completed durable publication steps, repeated recovery, no additional sessions, exact accepted-state projection, old sealed/orphan behavior, conflicting publication, artifact changes, pending-task refusal, malformed and duplicate-key JSON, control-file bounds, unreadable subtrees and nonregular manifests. Existing regression tests still cover trusted local SSH, unknown/changed host keys, terminal fragmentation and paging, cancellation, leases, stale attempt fencing, package continuity, raw-byte hashes, named-VRF command binding, parsers, attributed models and the offline inspector.

Two existing tamper tests now assert the stronger refusal during constructor preflight for new seal-intent snapshots. Their integrity expectations remain intact. The engine's command plans and task-acceptance implementation did not change.

## Independent process and boundary review

Five fresh CLI runs were terminated with `os._exit(73)` immediately after successful publication of the staged report, seal intent, public report, manifest or completion receipt. Each resumed through the ordinary CLI with expected demo exit 2, then passed `verify` and `explain` with exit 0. A repeated resume also returned 2. Each retained 31 command attempts, 31 raw captures and three device artifacts; no new capture/device artifact was created, and existing publication bytes stayed unchanged.

Three additional actual CLI checks passed: a real POSIX FIFO manifest was refused without hanging; a conflicting report was refused without changing regular files; and an existing v0.8 sealed snapshot explained successfully without modification. The last case establishes read-only compatibility, not permission to resume old collection with a new package identity. [Exact cases and receipt](evidence/rea-review-v0.9.0.json)

These eight cases are separate from 763 test methods. Process exits were injected after atomic-write completion, not at every instruction within the write helper. A crash inside a write may leave temporary staging content that causes refusal; automatic cleanup is not qualified. Hardware power loss and arbitrary filesystem durability are outside these tests.

## Fresh CLI demonstrations

Both scenarios were generated from the frozen v0.9 package using the public CLI, then verified and explained successfully. They include an intentionally unknown device, so partial snapshot status and demo exit 2 are expected.

| Scenario | Device outcomes | Manifest entries | Raw captures / command attempts | Saved inspector |
|---|---|---:|---:|---|
| IOS XE | 2 complete, 1 unsupported | 67 | 31 | [demo-inspector.html](../examples/demo-inspector.html) |
| IOS XR | 2 complete, 1 unsupported | 31 | 13 | [demo-xr-inspector.html](../examples/demo-xr-inspector.html) |

Both runs contain the new staged report, seal intent and completion receipt. Their exact report/manifest/control-file/HTML hashes appear in the JSON result. Demos use authored documentation-address data and open no device socket. Generated inspector changes are data/build identity changes; the inspector implementation is unchanged.

## Hosted Ubuntu and Windows matrix

The corrected candidate passed **all six jobs** in [GitHub Actions run 48703475635](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48703475635), at exact tested commit [`374584fcb635e4fafaf836761fc89768c9638419`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/374584fcb635e4fafaf836761fc89768c9638419). Full run/job metadata, checkout identities and complete decoded logs were independently verified.

| Runner | Python | Tests reported | Passed | Skipped | Test duration |
|---|---|---:|---:|---:|---:|
| ubuntu-latest | 3.11 | 763 | 763 | 0 | 38.070 s |
| ubuntu-latest | 3.12 | 763 | 763 | 0 | 60.771 s |
| ubuntu-latest | 3.13 | 763 | 763 | 0 | 50.310 s |
| windows-latest | 3.11 | 763 | 762 | 1 | 388.984 s |
| windows-latest | 3.12 | 763 | 762 | 1 | 397.979 s |
| windows-latest | 3.13 | 763 | 762 | 1 | 478.250 s |

Every job executed all ten AsyncSSH-gated methods and passed the publication guard: **146 intended Git files, zero findings**. The only Windows skip is `test_no_overwrite_race_in_non_link_atomic_fallback`, which models POSIX rename replacement semantics. No SSH method was skipped. Log byte lengths, SHA-256 hashes, exact runtime versions and named skip details are retained in [validation-0.9.0-results.json](validation-0.9.0-results.json).

The initial failed matrix is preserved below and in the result receipt. The corrected tested commit changes only the finalization test harness relative to the first candidate; the collector package, examples and command plans are identical. Later commits update release documentation, review/result metadata and the protocol guide's test-source hash. Package, tests, fixtures, workflows, tools, launchers and examples must remain byte-identical to the tested commit, and the final checkout is verified against that boundary before packaging. The final metadata commit is not presented as a separately executed test tree.

## Source-review qualification

Three fresh producers processed 45 file memberships, deduplicated to 44 distinct files / 210,789 bytes. Eight distinct unchanged files reuse three complete v0.8 parents. The aggregate audit verified all 55 source memberships against retained bytes, source-index hashes, exact archive bytes and canonical REA modules. All 125 anchor occurrences were valid; all 61 published excerpt hashes matched, and hashes were computed for the remaining 64. [Deep reconstruction](REA-DEEP-RECONSTRUCTION-0.9.0.md)

The integrity audit is distinct from interpretation review. Independent source reviewers corrected seven draft overstatements, retaining the actual reviewed subsets. All three fresh analyses retain semantic unknowns. Full-index literal searches have a broader byte scope than the selected semantic analyses and are labeled accordingly. No source parser output is presented as proof of full product behavior.

## Material limits

The implemented seal records and manifests are unsigned local evidence. They cannot authenticate coordinated replacement or removal of every local authority file. There is no cross-process finalization lock or filesystem/SQLite distributed transaction. Legacy orphan reports without intent and completed seals with missing manifests remain refused.

No production Cisco hardware was used, no recovered vendor code was executed, and no Windows executable was packaged. The actual Platform artifact consumer, final model fold, imported schema bodies and original carrier/source-map provenance remain unclosed. The existing inspector has automated checks; no new real-browser visual, accessibility or layout certification is claimed.

## Initial hosted failure and narrow correction

The [initial run](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48702152753) is retained as failed evidence. Six new negative-state tests used SQLite transaction context managers without closing their own mutation connections. Windows then refused temporary-directory cleanup while those handles remained open. Production preflight already closes its read-only connection in `finally`; an independent refusal probe confirmed that behavior.

The seventh affected test compared the raw temporary path with the collector's resolved path. Windows short-name aliases could bypass the intended fake-FIFO interception, allowing a mock descriptor to reach `os.fdopen`. An independent path-alias analogue reproduced the miss. The correction resolves the test root before installing the mock, preserves the refusal assertion, and makes any payload-open attempt fail explicitly.

Windows 3.11 also reported a wrong refusal reason in the malformed-event method, which separately had a cleanup error. Its suppressed lower-level exception does not establish the exact operation responsible. The original `seal_state_projection_invalid` assertion remains. Error and failure counts can overlap the same method, so the failed-run receipt does not subtract them blindly to manufacture a passed-method count.

Only [test_finalization.py](../tests/test_finalization.py) changed for this correction. No collector implementation, scenario, example, test count, refusal expectation or skip policy changed. Three independent harness probes and all 33 focused methods passed, followed by the new 763-test local suite. The complete corrected hosted matrix above passed, including the preserved malformed-event diagnostic assertion on Windows 3.11. That passing fixture does not reveal the suppressed lower-level cause of the earlier failure.
