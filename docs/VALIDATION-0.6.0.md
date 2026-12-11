# Validation — Atlas Collection Engine 0.6.0

Recorded on **11 December 2026** (Asia/Qatar). This release extends the working IOS XE collection path with opt-in named-VRF IPv4 observations. The exact behavior and limits are in [REA-NAMED-VRF-ROUTES.md](REA-NAMED-VRF-ROUTES.md); [REVIEW-0.6.0.md](REVIEW-0.6.0.md) contains the independent findings.

## Final local result

The full suite passed **503 tests, zero failures, zero errors and zero skips**, in **21.361 seconds**, with optional AsyncSSH installed. The command was `python -m unittest discover -s tests -v`. Tests cover the core, durable queue, scope, terminal, parser subsets, local SSH emulators, evidence integrity, cancellation, device deadlines, stale leases, resume identity, inspector and CLI entry points.

Final package-file identity: `aa72e680fa54f61983f57aee00761c291cf5e421ba7b845ef9d4c9e9e62cb594`.

The machine-readable [validation receipt](validation-0.6.0-results.json) records the local Python version and exact log digest. The SSH dependency set remains in [requirements-ssh-tested.txt](../requirements-ssh-tested.txt).

## Hosted matrix

The corrected [run 48679824999](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48679824999) completed successfully at tested commit `1dd2bdca558fb255eb8ff861eb8153d9a2a3a687`. All six jobs passed. The package, tests, workflow, release guard, project configuration, pinned SSH dependencies and launcher match that tested commit; subsequent publication changes only validation documentation.

| OS | Python | Run | Passed | Skipped | Test duration |
|---|---|---:|---:|---:|---:|
| ubuntu-latest | 3.11 | 503 | 503 | 0 | 23.169 s |
| ubuntu-latest | 3.12 | 503 | 503 | 0 | 28.630 s |
| ubuntu-latest | 3.13 | 503 | 503 | 0 | 22.845 s |
| windows-latest | 3.11 | 503 | 502 | 1 | 117.039 s |
| windows-latest | 3.12 | 503 | 502 | 1 | 133.491 s |
| windows-latest | 3.13 | 503 | 502 | 1 | 103.105 s |

All six jobs reported zero failures and errors. Every SSH test executed. The one Windows skip is `test_no_overwrite_race_in_non_link_atomic_fallback`, whose exact reason is `models POSIX rename replacement semantics`. Each job independently checked 91 intended Git files with zero release-guard findings. Run/head identity, job identity, complete decoded log bytes, test summaries and guard results were verified against retained GitHub metadata. The machine-readable receipt includes each job URL, duration and log SHA-256.

The initial [run 48678178653](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48678178653) at commit `80d907b7ed87128e728b54c0ba0542c2f5479b0c` passed its three Ubuntu jobs but failed all three Windows jobs. Each Windows job ran 502 tests with five failures, ten errors and one POSIX-only skip. Those results remain retained. The corrected matrix above verifies the subsequent path-separator repair and added regression.

## Independent review

The reviewer passed **191 distinct checks**:

| Boundary | Distinct checks | Evidence |
|---|---:|---|
| Route parser | 74 | Context/heading adversaries, default compatibility, raw-line controls, masks, paths and limits |
| Planner | 59 | Safe names, collisions, deterministic budgets, typed command/context bindings and provenance |
| Collection and evidence | 19 | Full synthetic journeys, fallback attribution, command mismatch, cancellation/failure, retry/resume and stale fencing |
| Inspector | 24 | Context separation, exact inventory navigation, per-path values, compaction and injection handling |
| Path semantics | 15 | Exact old/new comparison under POSIX, Windows drive and UNC models; same-attempt acceptance and stale identity rejection |

The final 19-journey replay ran on the final package identity and passed in 4.461 seconds. Repeated runs are not counted as additional distinct checks. The parser/planner checks preceded a final docstring clarification; executable AST equality excluding docstrings was verified, and the final whole suite and independent replay ran afterward. This preserves the distinction between tested behavior and exact package-file identity.

## Findings and repairs

1. The archived default route parser handled blank text before raw line admission. Control-only and overlong whitespace lines could be ignored without a scope diagnostic. Both default and named modes now admit raw lines before stripping, so uncertain records fence subsequent routes.
2. A named route command without typed context could pass the generic plan validator and inherit default parser scope. Context-free route specs now require the exact default command; named specs require coherent context, inventory source and dependencies.
3. Returned-command attribution initially covered only named routes and inventory. The engine now checks the issued/returned pair at identity, preparation and every observation. It retains raw evidence and mismatch metadata before withholding facts and invalidating the shell.
4. The first whole-suite run exposed two legacy tests that assumed the last command was a consumer and that device facts had no planning stage. The tests now select their target by key and assert the new disabled planning record. Collection behavior did not need a change for these failures.
5. A final wording review narrowed the unclassified-text fence description. Recognized malformed legend/gateway/subnet forms retain their diagnostic behavior; they are not all unconditional scope fences. This changed documentation only.

6. The first hosted matrix exposed Windows path separators in inventory-source validation. A native `Path` string was compared with a persisted POSIX path. The repair interprets the stored path as `PurePosixPath` and compares POSIX representations on both sides. The added real evidence-assembly regression and 15 independent path-model cases accept a valid attempt and continue to reject a different lease. The corrected hosted matrix above confirms the repaired path on Windows Python 3.11, 3.12 and 3.13; the path-model checks remain separately identified.

The retained review also records one corrected reviewer expectation about interface canonicalization and one corrected isolated test fixture. Neither is counted as a product defect.

## Actual CLI demo and evidence

`python -m atlas_collector demo` explicitly enables named-VRF collection on authored responses and writes a real snapshot. It reports two complete devices, one deliberately unsupported device and a partial aggregate status. Exit code **2** is expected for that coverage.

| Check | Observed result |
|---|---|
| Devices | 3: two complete, one unsupported |
| Stage records | 32, including three non-executing planning records |
| Command attempts | 31 |
| Manifest verification | 67 files verified, zero failures |
| Routes on each supported device | 5 default observations, 2 BLUE observations, 2 GREEN observations |
| Same-prefix namespace check | `198.51.100.0/24` remains distinct in all three contexts |
| Saved inspector | 168,487 bytes; JavaScript syntax check passed |

The [saved inspector](../examples/demo-inspector.html) SHA-256 is `d6d4e1e7004ab81f5e2396f87cf5110a7ebe61356b27adb9d09e8cefac5ff26f`. It is generated from the final implementation identity. Its byte, source and context records come from the actual collector run.

The release guard checked **91 intended Git files with zero findings**. It is a targeted repository-publication check, not a universal secret scanner or a hardware certification.

## Scope of the evidence

These results establish the authored cases and supported output subset. The named-route extension is tested through replay; existing local SSH tests exercise the real transport against local emulators. No customer or production device was contacted. Live IOS XE hardware/release qualification remains open.

Inspector checks execute display logic and validate generated HTML, JSON escaping, compaction and JavaScript syntax. They do not establish a complete visual browser, screen-reader or accessibility audit. The public application remains Python with a standalone offline HTML inspector; a bundled Windows executable is not included.

REA is static evidence. Selected-source identity, complete syntax and exhausted views do not establish runtime equivalence. Original carrier/source-map bytes were absent, and semantics remain partial or unknown as specified in the receipts. Full proprietary-engine parity, all VRFs/output forms, IPv6 routing, FIB computation and packet reachability remain unproven.
