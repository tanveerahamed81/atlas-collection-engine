# Validation — 0.7.0

Date: **2026-12-11**. This release adds an original, bounded IOS XR 7.x collection profile and interface/hardware observation tables. Tests use authored synthetic data and a local SSH emulator. No hardware qualification or vendor-runtime equivalence is claimed.

## Local executed result

| Check | Result |
|---|---|
| Complete SSH-enabled Python suite | **608 tests passed, zero skips** |
| Test runner duration | **24.478 seconds** |
| Implementation files before/after suite | Identical |
| XR-focused collection journeys | 22 test methods passed, included in the complete suite |
| XR neighbor parser | 31 test methods passed, included in the complete suite |
| XR interface parser | 51 test methods passed, included in the complete suite |
| New inspector helper contract | Passed, included in the complete suite |
| Independent review | **264 checks passed**: 143 root contracts, 94 parser checks, 8 replay journeys and 19 UI checks |
| Independent recovered-source reconciliation | **23 distinct copies agree**: 21 fresh selected sources and 2 reused helpers |

The exact package-file identity is:

`ca3a93f15725b1510a31b3667696c6272581f0955f9b9c8f1484a8479662e9da`

The complete local suite log is retained privately. Its SHA-256 is:

`888ebb746282c78a17c8b28baf84ef6011f24f919f7291f0699f6c664ddffa1a`

Focused and independent counts are separate evidence sets and are not added to the 608-test total. Independent checks include assertions and complete replay journeys; they are not presented as 264 additional unittest methods. The initial XR integration run had two test assertions that omitted zero-valued queue states from the expected dictionary. Correcting those expectations required no collector change; the first output is retained.

## Actual CLI demonstrations

Both demos ran through `python -m atlas_collector demo`, generated a real snapshot and inspector, then passed `verify`. Each intentionally contains two supported devices and one unknown device, so the expected exit code is **2** and snapshot status is `partial`.

| Scenario | Device outcomes | Verified manifest files | Command attempts | Saved inspector |
|---|---|---:|---:|---|
| IOS XE | 2 complete, 1 unsupported | 67 | 31 | [demo-inspector.html](../examples/demo-inspector.html) |
| IOS XR | 2 complete, 1 unsupported | 31 | 13 | [demo-xr-inspector.html](../examples/demo-xr-inspector.html) |

The XR devices each execute identity, session paging and the exact four observation commands. Each records one LLDP neighbor, one CDP neighbor, three interface rows and three hardware rows. The unknown device receives only `show version`. The two neighbor protocols converge on one queued address, and the return edge does not open another session.

The IOS XE demo retains default, BLUE and GREEN route namespaces, the deliberate MAC syntax fallback and its existing feature set. The two demo modes have distinct resume metadata. Generated inspector hashes and detailed outcomes are in [validation-0.7.0-results.json](validation-0.7.0-results.json).

## Cross-platform CI

[GitHub Actions run 48686081638](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48686081638) completed successfully on **2026-12-11**. The retrieved run, all six job records and each complete decoded log were verified against tested commit `fff1a9ab4b9334c9b5070cdb66b30f9640d8f934`.

| Runner | Python | Tests reported | Passed | Skipped | Test duration | Repository guard |
|---|---|---:|---:|---:|---:|---|
| ubuntu-latest | 3.11 | 608 | 608 | 0 | 28.621 s | 109 intended files; 0 findings |
| ubuntu-latest | 3.12 | 608 | 608 | 0 | 38.439 s | 109 intended files; 0 findings |
| ubuntu-latest | 3.13 | 608 | 608 | 0 | 24.996 s | 109 intended files; 0 findings |
| windows-latest | 3.11 | 608 | 607 | 1 | 115.695 s | 109 intended files; 0 findings |
| windows-latest | 3.12 | 608 | 607 | 1 | 82.368 s | 109 intended files; 0 findings |
| windows-latest | 3.13 | 608 | 607 | 1 | 104.013 s | 109 intended files; 0 findings |

Each Windows job skips exactly one POSIX-specific test: `test_no_overwrite_race_in_non_link_atomic_fallback`, whose reason is `models POSIX rename replacement semantics`. The SSH-dependent tests execute on all six jobs. The matrix repeats the same suite across environments; these counts are not combined into a larger set of distinct tests.

The final publication adds these verified results to `README.md`, this document and `validation-0.7.0-results.json`. Those metadata-only commits use `[skip ci]`. Execution files, tests, fixtures, dependency pins, launchers, tools and the workflow remain the bytes tested in the commit above. The final repository head may therefore differ from the tested SHA.

Per-job identifiers, timestamps, log byte lengths and SHA-256 values are recorded in [validation-0.7.0-results.json](validation-0.7.0-results.json). Complete decoded logs and the verification receipt are retained in the private evidence checkpoint. The release guard is a targeted repository check, not a general security certification.

## What the current tests establish

The XR collection suite includes positive platform selection, exact command/parser binding, conflict refusal, timestamp range and framing rules, original line attribution, mixed XE/XR selection, scope/cycle handling, explicit XR route exclusion, denied/unsupported observation continuation, unsafe-session stopping, requested/returned command mismatches, exact raw-byte hashes, completed resume, scenario mismatch and a complete profile over a trusted loopback SSH connection.

The parser tests and independent probes challenge record boundaries, missing sibling fields, description injection, malformed or repeated address sections, label/address-family mismatches, unsupported interface types/forms, control and Unicode separators, oversized lines, record/field/diagnostic budgets, numeric overflow, atomic counter groups, contradictory values and duplicate records. The UI tests execute actual display helpers in Node and check exact large-number display, zero versus absence, unknown drop units, counter conflicts, incomplete/duplicate rows, inert descriptions and explicit preview limits.

The full existing suite also retains queue leases, stale completion, cancellation, implementation continuity, manifest integrity, trusted-host behavior, terminal fragmentation/paging, named-VRF command context, persisted POSIX evidence paths and the existing parser contracts.

## Repaired independent findings

1. **Conflicting same-family release banners:** identification previously selected the first match. It now retains distinct family/version matches and refuses ambiguity in either order. Identical repeated banners remain one identity.
2. **Hidden interface counter conflicts:** the new display initially examined only ordinary field conflicts. It now exposes counter conflicts, duplicate records and incomplete supported rows in the record-status column.

Before/after reproductions and exact review scope are documented in [REVIEW-0.7.0.md](REVIEW-0.7.0.md). [REA-IOS-XR.md](REA-IOS-XR.md) separates recovered observations, primary-format references and independent policies.

## Limits

These checks do not establish Cisco hardware/model/release qualification, a live production collection, a complete appliance audit, full vendor parser equivalence, a signed evidence chain, GUI visual/accessibility certification or a packaged Windows executable. The SSH emulator validates actual protocol/terminal behavior against authored responses. The static inspector has automated display/injection checks; no new full browser visual audit is claimed.
