# Validation — Atlas Collection Engine 0.6.0

Recorded on **11 December 2026** (Asia/Qatar). This release extends the working IOS XE collection path with opt-in named-VRF IPv4 observations. The exact behavior and limits are in [REA-NAMED-VRF-ROUTES.md](REA-NAMED-VRF-ROUTES.md); [REVIEW-0.6.0.md](REVIEW-0.6.0.md) contains the independent findings.

## Final local result

The full suite passed **502 tests, zero failures, zero errors and zero skips**, in **20.792 seconds**, with optional AsyncSSH installed. The command was `python -m unittest discover -s tests -v`. Tests cover the core, durable queue, scope, terminal, parser subsets, local SSH emulators, evidence integrity, cancellation, device deadlines, stale leases, resume identity, inspector and CLI entry points.

Final package-file identity: `81c6bf149cc45ca3effcf7fef38cf01c698337fdc6b052a7d4e84fa3504db6c5`.

The machine-readable [validation receipt](validation-0.6.0-results.json) records the local Python version and exact log digest. The SSH dependency set remains in [requirements-ssh-tested.txt](../requirements-ssh-tested.txt).

## Hosted matrix

The six Ubuntu/Windows Python 3.11–3.13 jobs are pending publication of this exact release. This paragraph will be replaced with observed job outcomes, the tested commit and run URL after those jobs complete. The successful 0.5.0 matrix is historical evidence only and does not qualify 0.6.0.

## Independent review

The reviewer passed **176 distinct checks**:

| Boundary | Distinct checks | Evidence |
|---|---:|---|
| Route parser | 74 | Context/heading adversaries, default compatibility, raw-line controls, masks, paths and limits |
| Planner | 59 | Safe names, collisions, deterministic budgets, typed command/context bindings and provenance |
| Collection and evidence | 19 | Full synthetic journeys, fallback attribution, command mismatch, cancellation/failure, retry/resume and stale fencing |
| Inspector | 24 | Context separation, exact inventory navigation, per-path values, compaction and injection handling |

The final 19-journey replay ran on the final package identity and passed in 4.027 seconds. Repeated runs are not counted as additional distinct checks. The parser/planner checks preceded a final docstring clarification; executable AST equality excluding docstrings was verified, and the final whole suite and independent replay ran afterward. This preserves the distinction between tested behavior and exact package-file identity.

## Findings and repairs

1. The archived default route parser handled blank text before raw line admission. Control-only and overlong whitespace lines could be ignored without a scope diagnostic. Both default and named modes now admit raw lines before stripping, so uncertain records fence subsequent routes.
2. A named route command without typed context could pass the generic plan validator and inherit default parser scope. Context-free route specs now require the exact default command; named specs require coherent context, inventory source and dependencies.
3. Returned-command attribution initially covered only named routes and inventory. The engine now checks the issued/returned pair at identity, preparation and every observation. It retains raw evidence and mismatch metadata before withholding facts and invalidating the shell.
4. The first whole-suite run exposed two legacy tests that assumed the last command was a consumer and that device facts had no planning stage. The tests now select their target by key and assert the new disabled planning record. Collection behavior did not need a change for these failures.
5. A final wording review narrowed the unclassified-text fence description. Recognized malformed legend/gateway/subnet forms retain their diagnostic behavior; they are not all unconditional scope fences. This changed documentation only.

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
| Saved inspector | 168,488 bytes; JavaScript syntax check passed |

The [saved inspector](../examples/demo-inspector.html) SHA-256 is `4ee3623b3df27f23e502f2e89190c9198eceb7e9badb3958a40c9f39325ceb5c`. It is generated from the final implementation identity. Its byte, source and context records come from the actual collector run.

The release guard checked **91 intended Git files with zero findings**. It is a targeted repository-publication check, not a universal secret scanner or a hardware certification.

## Scope of the evidence

These results establish the authored cases and supported output subset. The named-route extension is tested through replay; existing local SSH tests exercise the real transport against local emulators. No customer or production device was contacted. Live IOS XE hardware/release qualification remains open.

Inspector checks execute display logic and validate generated HTML, JSON escaping, compaction and JavaScript syntax. They do not establish a complete visual browser, screen-reader or accessibility audit. The public application remains Python with a standalone offline HTML inspector; a bundled Windows executable is not included.

REA is static evidence. Selected-source identity, complete syntax and exhausted views do not establish runtime equivalence. Original carrier/source-map bytes were absent, and semantics remain partial or unknown as specified in the receipts. Full proprietary-engine parity, all VRFs/output forms, IPv6 routing, FIB computation and packet reachability remain unproven.
