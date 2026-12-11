# Executed validation — v0.9.0

## Local result

The frozen v0.9 implementation passed **763 unittest methods with zero skips in 36.353 seconds**, with the optional SSH dependencies enabled. This includes **33 new finalization methods**; it does not add them again to the suite total. The separate focused finalization run passed 33 methods in 5.537 seconds.

| Evidence | Result |
|---|---|
| Full local suite | 763 passed, 0 failed, 0 errors, 0 skipped |
| Final full log | 125,770 bytes; SHA-256 `471a3fa4cd5003865c1edbde7875b006e458fedd46e34d25f6470a44ccd451d4` |
| Package-file identity | `99147ae297e4e8f016f0f05130c0473998e46c5958f5188d2d3012bdbd6c2a43` |
| Independent actual CLI checks | 8 distinct cases passed; separate from unittest count |
| Fresh source producers | 3 completed REA analyses, 44 distinct fresh source identities |
| Source integrity reconciliation | 52 distinct fresh/reused source identities; 125 line-anchor occurrences; zero issues |

The [machine-readable result](validation-0.9.0-results.json) records exact implementation/test hashes, demo file identities, source totals, review receipt hashes and the hosted matrix status. Complete local logs and private reproductions are retained outside the public repository.

The first local implementation run exposed the initial mode-policy and integration issues. Two intermediate suites overlapped source edits and correctly hit the existing package-continuity guard. Those logs remain nonqualifying. Only the frozen full log above supports this release's complete local-suite claim. [Review and repairs](REVIEW-0.9.0.md)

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

**Pending publication of the exact candidate.** The existing workflow will test Ubuntu and Windows on Python 3.11, 3.12 and 3.13 with SSH dependencies enabled, then run the intended-file publication guard. This paragraph will be replaced only after exact-commit run/job/log evidence is collected. Prior v0.8 results are retained in [VALIDATION-0.8.0.md](VALIDATION-0.8.0.md) and do not qualify the new implementation.

## Source-review qualification

Three fresh producers processed 45 file memberships, deduplicated to 44 distinct files / 210,789 bytes. Eight distinct unchanged files reuse three complete v0.8 parents. The aggregate audit verified all 55 source memberships against retained bytes, source-index hashes, exact archive bytes and canonical REA modules. All 125 anchor occurrences were valid; all 61 published excerpt hashes matched, and hashes were computed for the remaining 64. [Deep reconstruction](REA-DEEP-RECONSTRUCTION-0.9.0.md)

The integrity audit is distinct from interpretation review. Independent source reviewers corrected seven draft overstatements, retaining the actual reviewed subsets. All three fresh analyses retain semantic unknowns. Full-index literal searches have a broader byte scope than the selected semantic analyses and are labeled accordingly. No source parser output is presented as proof of full product behavior.

## Material limits

The implemented seal records and manifests are unsigned local evidence. They cannot authenticate coordinated replacement or removal of every local authority file. There is no cross-process finalization lock or filesystem/SQLite distributed transaction. Legacy orphan reports without intent and completed seals with missing manifests remain refused.

No production Cisco hardware was used, no recovered vendor code was executed, and no Windows executable was packaged. The actual Platform artifact consumer, final model fold, imported schema bodies and original carrier/source-map provenance remain unclosed. The existing inspector has automated checks; no new real-browser visual, accessibility or layout certification is claimed.
