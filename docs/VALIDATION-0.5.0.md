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

The six Ubuntu/Windows Python 3.11–3.13 jobs are **pending publication** at this local validation checkpoint. Results will be recorded here after the exact published code commit completes. The previous release's completed matrix remains in [VALIDATION-0.4.0.md](VALIDATION-0.4.0.md); it is not evidence for this changed build.

## Qualification limits

Passing these checks establishes the exercised synthetic and loopback cases. It does not qualify Cisco hardware, every IOS XE model/release/output form, full browser behavior, original product parity, or a standalone Windows installer. Browser display checks consist of HTML/JSON safety tests, Node-executed display helpers, static review and complete JavaScript syntax validation; no successful full browser interaction test is claimed for this pass.

Named-VRF routes, IPv6 routes, FIB/packet paths, complete topology, credential rotation, controller APIs, production scale, signed manifests and runtime/dependency attestation remain outside this release. The exact limits and next qualification gates are in the [README](../README.md) and [roadmap](ROADMAP.md).
