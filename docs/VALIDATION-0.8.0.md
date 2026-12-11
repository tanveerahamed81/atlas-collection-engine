# Validation — 0.8.0

Date: **2026-12-11**. This release adds attributed interface derivation, conservative XR model refinement, exact row-to-capture inspection and a verified read-only saved-execution explanation. The recovered-source investigation and tests of independently written Atlas code are distinct evidence sets.

## Local executed result

| Check | Executed result |
|---|---|
| Complete SSH-enabled Python suite | **730 tests passed, zero skips** |
| Runner | Python 3.12.16; AsyncSSH 2.24.2; cryptography 51.0.1 |
| Test duration | 29.052 seconds |
| Attribution suite | 29 tests |
| Interface model suite | 27 tests |
| XR refinement suite | 32 tests |
| Saved explanation suite | 18 tests |
| Derived inspector suite | 8 tests |
| New complete collector journeys | 8 tests |
| Independent review | 63 enumerated cases; reruns excluded |
| Source reconciliation | 75 referenced distinct path/hash identities; 146 line-anchor instances checked |

The six focused counts are included in the 730-method total. The independent cases are a separate bounded review and are not added to the unittest total. Complete local logs, initial failures, before/after reproductions and the reconciliation script remain in the private checkpoint. Exact log, package, source and demo hashes are in [validation-0.8.0-results.json](validation-0.8.0-results.json).

The first broad run used an environment without the optional SSH dependency and reported ten skips. The final run used the retained tested dependency set and executed all tests. Two older preparation-test methods use a deliberately restricted observation plan with no interface collection. Their expected device outcome now includes the explicitly blocked required model dependency, while the tests continue to require successful preparation and no repeated command on terminal resume. This fixture-contract update is separate from the three implementation defects found and repaired by independent review.

## Integrated behavior exercised

The new complete replay journeys exercise the session, terminal decoder, parsers, queue, device artifact, manifest, inspector and saved explanation together. They verify:

- Derivation occurs after session cleanup and adds no device command.
- The XE model joins the demo's normalized interface name to the correct switchport record and preserves both exact capture hashes and lengths.
- Failed optional input keeps valid base rows, an unavailable dependency and partial coverage.
- Required parse failure blocks the model while other collected evidence remains available.
- Duplicate optional rows withhold enrichment and expose distinct candidate source spans.
- XR inventory corroborates the banner model or supplies a separate derived observation when the banner model is absent.
- A chassis-word fan component cannot become an effective model even when its PID matches the banner.
- Unknown identity executes only the bootstrap command, records unsupported and does not invent models.

The existing suite also executes trusted loopback SSH, host-key refusal, cancellation, terminal fragmentation/paging, stale leases, package continuity, named-VRF context, raw-byte identity and the earlier parser boundaries. These are authored/emulated scenarios, with no production target or vendor runtime execution.

## Actual CLI demonstrations

Both current demos ran through `python -m atlas_collector demo`, then passed `verify` and `explain`. Each intentionally includes an unknown device, so its exit code is **2** and its snapshot is `partial`.

| Scenario | Device outcomes | Verified manifest files | Command attempts | Saved inspector |
|---|---|---:|---:|---|
| IOS XE | 2 complete, 1 unsupported | 67 | 31 | [demo-inspector.html](../examples/demo-inspector.html) |
| IOS XR | 2 complete, 1 unsupported | 31 | 13 | [demo-xr-inspector.html](../examples/demo-xr-inspector.html) |

Each supported XE demo device has three derived interface rows. Each supported XR demo device has a corroborated chassis observation with its source reference. The demos preserve their pre-existing command counts; derived models add zero commands. The retained v0.7 XE demonstration also passed the new explanation command and correctly reports `not_recorded` for historical derived models.

## Cross-platform CI

The corrected publication candidate passed **all six hosted jobs** in [GitHub Actions run 48697001404](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48697001404). Every job checked out the exact tested commit [`1755f9a8d05a1eb85c9ef8388ab0ab03a83e44f8`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/1755f9a8d05a1eb85c9ef8388ab0ab03a83e44f8).

| Runner | Python | Tests reported | Passed | Skipped | Test duration |
|---|---|---:|---:|---:|---:|
| ubuntu-latest | 3.11 | 730 | 730 | 0 | 30.424 s |
| ubuntu-latest | 3.12 | 730 | 730 | 0 | 40.164 s |
| ubuntu-latest | 3.13 | 730 | 730 | 0 | 31.153 s |
| windows-latest | 3.11 | 730 | 729 | 1 | 157.150 s |
| windows-latest | 3.12 | 730 | 729 | 1 | 94.990 s |
| windows-latest | 3.13 | 730 | 729 | 1 | 112.730 s |

All six jobs executed the SSH-enabled suite and passed the publication guard: **132 intended Git files, zero findings**. The only skip on each Windows job is `test_no_overwrite_race_in_non_link_atomic_fallback`, which models POSIX rename replacement semantics. No SSH test was skipped. Full saved logs were checked against the run, job, commit, matrix and test-summary metadata. Their byte counts and SHA-256 hashes are retained in [validation-0.8.0-results.json](validation-0.8.0-results.json).

The [initial hosted run](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48696182025) is preserved as a failed attempt. Its three Ubuntu jobs passed; each Windows job failed one JavaScript syntax-check test because Python tried to encode the generated inspector using the Windows cp1252 default. The correction adds explicit `encoding='utf-8'` to that existing subprocess call. It preserves the script, `node --check`, timeout and return-code assertion. Eight focused inspector tests passed locally, an independent reviewer checked the change, and the complete six-job matrix above then passed. No engine, fixture, generated example, test count or assertion changed for this correction.

The complete 730-test local run shown earlier preceded this harness-only correction. Final hosted results cover the corrected test file. Later commits change only this validation record, its JSON receipt and the README. Package, tests, fixtures, workflow, tools, launchers and examples remain identical to the tested commit; the final checkout is verified against that boundary before packaging. A documentation commit is not misrepresented as a separately tested execution tree.

## Independent review and source evidence

[REVIEW-0.8.0.md](REVIEW-0.8.0.md) records three repaired findings: XR decoded-line convention, chassis/component ambiguity and the public interface model's qualification gate. Independent cases also exercise actual parsers, stale/misattributed facts, field and row conflicts, immutability, budgets, tampered saved snapshots and full inspector event-handler wiring.

Four fresh REA producers analyzed 74 source visits, which reconcile to 70 distinct source identities. Five unchanged references reuse a prior complete parent. The source audit checks archive/index/local/REA identity and exact anchors. Its semantic coverage remains explicitly unknown/partial where the analyzer reports it. [Deep reconstruction](REA-DEEP-RECONSTRUCTION-0.8.0.md)

The inspector has automated helper, injection and full-script/minimal-DOM interaction checks. Browser policy refused the local-file preview, and no workaround was attempted. A new visual-layout, real-browser compatibility or accessibility certification is therefore not claimed.

## Material limits

These tests do not establish Cisco hardware/model/release qualification, appliance binary equivalence, full product parity, signed authenticity, distributed downstream ingestion or a packaged Windows executable. The hash manifest remains unsigned. The report-before-first-manifest recovery refusal is unchanged. Original vendor source and complete REA graphs remain outside the public repository.
