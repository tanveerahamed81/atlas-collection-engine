# Executed validation — 0.5.0

Date: **2026-12-10**. Scope: the original Atlas collection engine, including default IPv4 routing observations, VRF inventory, evidence attribution and offline inspection. No production device was contacted and no recovered vendor module was executed.

Machine-readable results: [validation-0.5.0-results.json](validation-0.5.0-results.json). Independent findings and closure: [REVIEW-0.5.0.md](REVIEW-0.5.0.md). Source contracts and REA limits: [REA-ROUTES-VRFS.md](REA-ROUTES-VRFS.md).

## Local executed checks

| Check | Observed result |
|---|---|
| Full regression suite, with optional SSH dependency installed | **425 passed, zero skipped**, 15.513 seconds |
| Local runtime | Python 3.12.16, Linux x86-64 |
| New route unit cases | 42 passed, included in the full suite |
| New VRF unit cases | 39 passed, included in the full suite |
| New integration and inspector cases | Seven end-to-end regressions and one Node-backed display/filter regression, included in the full suite |
| Independent parser review | **47 passed**: 29 route and 18 VRF adversaries; repeated after freeze |
| Independent end-to-end replay | **Eight invariants passed** in a separately authored combined scenario |
| Generated inspector JavaScript | `node --check` passed |
| Demo manifest | **59 files verified**, zero mismatches |
| Public repository release guard | **79 intended Git files checked, zero findings** |
| Whitespace/diff validation | `git diff --check` passed |

The full suite uses authored inputs and an isolated loopback SSH server. It checks the public SSH/CLI path, known-host handling, terminal framing, failure handling, state/lease fencing, resume identity, raw evidence and parser outcomes. The engine's package files were frozen before the full run. The log SHA-256 is recorded in the machine-readable results.

The independent replay exercised unsupported-only VRF fallback, correct attempt attribution, retained bytes and hashes, nested VRF fencing, named-route-context fencing, partial earlier rows, no discovery or generated commands from next hops/VRF names, and manifest verification. Package hashes were stable before and after it.

## Demonstration result

The demo completed with two supported devices and one deliberately unsupported device. Its aggregate outcome was `partial`, with CLI exit code **2**; this is the expected result. Verification returned exit code **0**.

The generated snapshot contains **25 command records and 27 command attempts**. Each supported device has five default IPv4 route rows and two VRF inventory rows, alongside the existing interface, inventory, ARP, MAC, LLDP, CDP, switchport and VLAN observations. The first MAC command's unsupported result remains separate from its successful alternative. The unsupported device receives only identification.

The saved [demo inspector](../examples/demo-inspector.html) is **123,413 bytes**, SHA-256 `77bc99a86b1fc82df482446d6ba3ef948b2c5d70f11df963c319b637cf9c2850`. It is produced by the actual replay pipeline. Its route and VRF tables preserve context, per-hop values, AF-scoped targets, missing values, line provenance, and displayed-preview limits.

## Repaired findings

| Finding | Repair and verification |
|---|---|
| Tabbed, control-bearing or oversized table headings could bypass a route scope fence | Check context before generic line guards; retain LF boundaries; unreadable scope stays fenced. Public regressions and independent reproductions pass. |
| Unknown nested VRF text could lend scope to deeper AFI/table-ID text | End/fence invalid contexts, retain the ancestor indentation boundary, and require the supported outer header position. Public regressions and independent reproductions pass. |
| Initial integration assertion removed the observed `RT:` prefix | Align tests and display checks with literal token preservation; the parser keeps the evidence spelling. |

## Hosted release matrix

**All six jobs passed** for code commit `4d1e851c52438b0ad7b8eb31cb0be84dc3f9b170`. [Verified CI run #11](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670) completed successfully on 2026-12-10. All job head SHAs match that exact published code commit.

| Platform | Python | Passed | Skipped | Test duration | Job result |
|---|---|---:|---:|---:|---|
| Ubuntu | 3.11 | 425 | 0 | 24.381 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469014063) |
| Ubuntu | 3.12 | 425 | 0 | 19.255 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469014050) |
| Ubuntu | 3.13 | 425 | 0 | 38.327 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469013947) |
| Windows | 3.11 | 424 | 1 | 81.146 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469014086) |
| Windows | 3.12 | 424 | 1 | 72.052 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469014077) |
| Windows | 3.13 | 424 | 1 | 62.256 s | [Success](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670/job/149469013341) |

Each job ran 425 tests. All SSH tests ran. The sole Windows skip is `test_core_adversarial.EvidenceTests.test_no_overwrite_race_in_non_link_atomic_fallback`, with reason `models POSIX rename replacement semantics`. No other skips or test failures occurred. Every hosted release guard checked **79 intended Git files with zero findings**. The machine-readable record retains each job ID, duration, conclusion, exact skip detail and log hash.

After publication, all 79 remote Git paths and their bytes were compared with the reviewed local files and matched. The post-CI update changes only this validation record, its JSON companion and the README. The package, tests, dependencies, workflow and demo remain identical to the tested code commit. Previous-release evidence remains in [VALIDATION-0.4.0.md](VALIDATION-0.4.0.md).


## Qualification limits

Passing these checks establishes the exercised synthetic and loopback cases. It does not qualify Cisco hardware, every IOS XE model/release/output form, full browser behavior, original product parity, or a standalone Windows installer. Browser display checks consist of HTML/JSON safety tests, Node-executed display helpers, static review and complete JavaScript syntax validation; no successful full browser interaction test is claimed for this pass.

Named-VRF routes, IPv6 routes, FIB/packet paths, complete topology, credential rotation, controller APIs, production scale, signed manifests and runtime/dependency attestation remain outside this release. The exact limits and next qualification gates are in the [README](../README.md) and [roadmap](ROADMAP.md).
