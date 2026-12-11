# Qualification roadmap

The next goal is to turn the tested collection slice into a qualified device collector, then extend its platform and operational coverage. A broader command list alone does not establish compatibility. Each addition needs a grounded command contract, captured output, clear failure behavior and reproducible tests.

Version 0.12.0 provides original executable code, synthetic replay, an optional SSH transport, durable collection state, bounded LLDP/CDP expansion, interface/hardware-inventory/switchport/VLAN/default-IPv4-route/VRF-inventory/opt-in-named-IPv4-route subsets, a separate bounded IOS XR 7.x LLDP/CDP/interface/inventory profile, explicit session preparation, package-file resume guards, evidence artifacts and an offline inspector. It includes attributed interface derivation, conservative XR model refinement, a bounded relationship projection with reciprocal/one-sided evidence, a verified read-only saved-execution explanation and immutable seal-intent recovery. Full proprietary-engine parity and a packaged Windows executable remain open. The current boundary is defined by the [README](../README.md), [architecture](ARCHITECTURE.md), and [capability registry](../atlas_collector/profiles.py).

The deeper [v0.10 reconstruction](REA-DEEP-RECONSTRUCTION-0.10.0.md) adds historical artifact-application excerpts and indexed peer-resolution/link/graph queries. The historical aliases, accessor, registration and exact build binding remain open, as do the indexed relationship callers, broker acknowledgement policy, expected-topic calculation and final model fold. [Local finalization recovery](finalization-recovery-v0.9.0.md) remains implemented at the five durable publication boundaries. Distributed downstream ingestion remains outside the application. The original Atlas relationship policy uses collection addresses and exact observed ports; v0.11 adds attributed local IPv4 observations with explicit unknown context and borrowed-reference separation. Cross-device address ownership and chassis identity remain separate next steps.

The [v0.11 source reconstruction](REA-DEEP-RECONSTRUCTION-0.11.0.md) closes the dedicated L3 command/parser/enrichment/loader path and post-discovery job planning. It distinguishes priority assignment from runtime serialization, topology-job creation from success, and presentation state from the missing final coordinator. The new [local IPv4 feature](local-ipv4-observations-v0.11.0.md) is limited to the declared IOS XE output subset; IPv6, broader output grammar and device-lab qualification remain open.

The [v0.12 study](REA-DEEP-RECONSTRUCTION-0.12.0.md) adds an explicit corpus/function inventory, bounded route-mapping and replay/staging reviews, and a tested repair for route contradiction groups and their display. A source inventory is not a semantic audit. The exact meaning of a claimed package total must be established before using it as a coverage denominator. [Coverage limits](REA-COVERAGE-v0.12.0.md) and [current qualification](VALIDATION-0.12.0.md) keep those claims separate.

## Priority 1 — Qualify the existing IOS XE path on hardware

Start with an explicitly authorized lab and a small model/release matrix. The present 16.x/17.x filter is an implementation restriction, not a vendor-wide support claim.

| Work | Evidence required before qualification |
|---|---|
| Device identity | Record model, software release, SSH behavior, privilege level and exact `show version` output. Confirm the expected family and preserve ambiguity when markers conflict. |
| Host trust and authentication | Exercise verified host keys, changed/unknown keys, the supported password/key methods, authorization denial and disconnects. Confirm that failures do not trigger credential guessing. |
| Shell framing | Capture prompt changes, echoed and non-echoed commands, delayed output, paging, ANSI/control sequences, and unsolicited messages. Verify byte preservation and command boundaries. |
| Existing commands | Run session paging setup, ARP, both MAC alternatives where applicable, LLDP, interfaces, CDP, inventory, switchport both VLAN alternatives, both VRF inventory alternatives where applicable, the default IPv4 route command, and explicitly enabled named-VRF commands. Compare parsed rows with independently reviewed device output, including empty, malformed, partial and large results. |
| Limits and failure | Exercise idle, command and device deadlines; output/page limits; loss of connectivity; cancellation; restart; and stale-attempt publication. |
| Discovery | Confirm LLDP management and CDP entry/management address interpretation, scope rejection, duplicate paths, loop handling, depth relaxation and device budgets. Record devices that do not advertise useful management addresses. |

Keep lab evidence outside source control unless it is reviewed and sanitized for distribution. Turn retained captures into replay fixtures with documented provenance. Add a model/release/output-form qualification record. A failure must narrow the support declaration or be repaired before the affected case is marked qualified.

The exit gate is a reproducible run for every listed qualified case, with matching raw evidence, reviewed parsed results and passing negative tests. This establishes the listed cases only. Existing regression and local SSH tests remain required; see [VALIDATION-0.12.0.md](VALIDATION-0.12.0.md).

## Priority 2 — Extend IOS XE observations and context safely

Extend the existing observations only with grounded output forms. Configured switchport mode, VLAN port membership, additional named-VRF output forms and IPv6 routing, route resolution and transceiver health remain candidates for the next useful workflows. Before implementing any one feature:

1. Obtain the exact command selection and relevant platform/release conditions from permitted project evidence or an approved authoritative source.
2. Capture both successful and unsuccessful output forms in the lab.
3. Define fields, namespaces, unknown values, row provenance and completeness rules.
4. Define prerequisite observations and validate the dependency graph.
5. Add fixtures and failure tests before expanding the declared support matrix.

`show inventory`, `show interfaces`, switchport observations and VLAN ID/name/status now have explicit, limited collection contracts. Their presence does not establish every output variant, a complete relationship model or a hardware qualification matrix. Follow [REA-SWITCHPORT-VLANS.md](REA-SWITCHPORT-VLANS.md), [REA-SESSION-INVENTORY.md](REA-SESSION-INVENTORY.md) and [REA-INTERFACES-CDP.md](REA-INTERFACES-CDP.md).

The 0.6.0 named-VRF contract now bounds command generation and preserves context and inventory provenance. Its replay-tested output subset still needs hardware qualification and representative release coverage. See [REA-NAMED-VRF-ROUTES.md](REA-NAMED-VRF-ROUTES.md). An address in one VRF must not silently join a fact from another. The implemented package-file identity already prevents a changed parser, profile, or package asset from resuming an old snapshot. It also stops active collection after a change is detected at defined boundaries. Future dependency/runtime qualification is separate from this file-compatibility guard.

## Priority 3 — Qualify and expand IOS XR, then add NX-OS

Version 0.7.0 adds a source-grounded XR 7.x profile for identity, LLDP, CDP, interfaces and non-admin inventory. It is replay/emulator-tested; hardware qualification remains open. NX-OS remains recognition-only. Keep separate plans and parsers when behavior differs.

| Platform | Prerequisites | Exit gate |
|---|---|---|
| IOS XR | Authorized hardware captures for the implemented four-observation subset; additional model/release/output variants; separate source and context contracts before ARP or routing work. | A hardware-backed XR qualification matrix. Existing synthetic/emulator journeys remain regression gates, not hardware evidence. |
| NX-OS | Exact command/profile evidence; model/release coverage; documented VRF/VDC or other context boundaries that are actually supported; lab output variants. | An NX-OS-specific qualification matrix, namespace isolation tests and verified fallback behavior. |

Do not reuse IOS XE grammars merely because command names look similar. Preserve a recognized-but-unqualified outcome while each new platform is incomplete. Expand by explicit supported cases rather than by a universal vendor claim.

## Priority 4 — Add credential and device-context orchestration

The present application uses one configured credential set and one address-based task identity. A broader engine needs additional contracts before adding automatic attempts:

- Separate credential references from secrets. Define which authentication failures permit another credential and which failures stop.
- Bound attempts and add per-target cooldown and audit history. Do not rotate credentials after a successful login followed by a command failure.
- Qualify privilege elevation as an explicit platform operation, including refusal and cleanup behavior.
- Add device-context identity for supported virtual systems, partitions or VDCs. Keep context scope separate from the IP address and physical chassis.
- Correlate multiple management addresses to a chassis only when supported identity evidence is sufficient. Preserve conflicting identity claims.

Use adversarial tests for lockout-prone retry sequences, secret leakage, cross-context cache reuse and stale context completion. These capabilities are not implemented in 0.10.0.

## Priority 5 — Introduce one controller/API adapter

There is no vendor API collector in this release. Select one concrete controller and version for the first adapter. Establish its real authentication flow, certificate trust, read-only endpoints, pagination, rate behavior and response schemas before writing requests.

The adapter should return evidence through the same durable result boundary as SSH, with protocol-specific metadata. HTTP success must remain separate from complete pagination and valid parsing. Test token expiry, rate limiting, retries, partial pages, schema drift, duplicate records and cancellation. Retain permitted response evidence without embedding tokens in artifacts.

Add further controller families only after the first adapter has a verified contract and independent fixtures. ACI, FMC/FTD and other controller workflows are not implied by basic Cisco CLI recognition.

## Priority 6 — Qualify scale, backpressure and distributed operation

The current queue runs locally on SQLite. Multiple-connection claim tests do not establish distributed orchestration. Before increasing deployment scope:

| Boundary | Required work |
|---|---|
| Work admission | Add measured queue and session budgets for large inventories; document per-target and per-subnet policies. |
| Output capacity | Add disk quotas, low-space handling, artifact retention, bounded report construction and explicit backpressure. Per-command byte limits do not bound total run storage. |
| Durable events | Define transactional result/event publication, idempotent consumers and retryable finalization. Do not equate send settlement with successful downstream application. |
| Distributed claims | Choose an authority and lease model for several hosts; prove ownership fencing, clock assumptions, failover and stale-result handling under fault injection. |
| Operational recovery | Qualify restart, storage failure, backup/restore, schema migration, partial manifests and version-aware resume. |
| Performance | Measure device and collector load using an approved scale lab. State the observed workload and limits; do not extrapolate an untested capacity claim. |

Raw data integrity is currently hash-based, not signed authenticity. If deployment requirements need stronger integrity or confidentiality, add explicit key management, signing/encryption and access controls, with recovery tests. These are separate features from collecting a command successfully.

## Parallel delivery track — Windows application packaging

The repository can run as a Python application. `Start-Demo.cmd` is a launcher; it does not include Python. No standalone Windows executable or installer is delivered by this release.

A portable or installable Windows build requires:

1. Choose a packaging method and include the intended Python runtime and optional SSH dependencies.
2. Build on supported Windows environments and record dependency/license versions.
3. Test the full collector, known-host storage, configuration paths, cancellation, artifact writes and offline inspector on Windows.
4. Test installation and portable operation without Internet access or a preinstalled Python environment.
5. Define update, rollback and data-preservation behavior. Validate signing and distribution according to the selected release process.

Windows Python 3.11–3.13 is part of the release test matrix; see [current executed validation](VALIDATION-0.12.0.md). These tests do not qualify a packaged application. Promote a packaged artifact only after its actual installation and offline tests pass. Keep device qualification separate: a working executable does not prove a platform command profile.

## Evidence and release gates

Use [REA-DEEP-RECONSTRUCTION-0.10.0.md](REA-DEEP-RECONSTRUCTION-0.10.0.md) for historical application, indexed relationship predicates and the original Atlas projection. Use [the v0.9 study](REA-DEEP-RECONSTRUCTION-0.9.0.md) for storage, ingestion and validation. The preceding [v0.8 study](REA-DEEP-RECONSTRUCTION-0.8.0.md) covers identity, dependency/cache and publication. Use [REA-IOS-XR.md](REA-IOS-XR.md) and its three metadata-only receipts for the 0.7.0 XR extension. Use [REA-NAMED-VRF-ROUTES.md](REA-NAMED-VRF-ROUTES.md) for the 0.6.0 named-route extension. Use [REA-ROUTES-VRFS.md](REA-ROUTES-VRFS.md) and its metadata-only receipts for the 0.5.0 extension. [REA-SWITCHPORT-VLANS.md](REA-SWITCHPORT-VLANS.md) preserves the 0.4.0 extension. [REA-SESSION-INVENTORY.md](REA-SESSION-INVENTORY.md) preserves 0.3.0; [REA-INTERFACES-CDP.md](REA-INTERFACES-CDP.md) covers 0.2.0. [REA-BEHAVIOR-CONTRACT.md](REA-BEHAVIOR-CONTRACT.md), [rea-run-receipts.json](rea-run-receipts.json), and [source-id-map.json](source-id-map.json) preserve the initial reconstruction. These records document selected source observations and REA runs; they do not establish live device behavior or complete product parity.

For each release, publish the implemented boundary, executed validation, repaired findings and unresolved gaps. Keep recovered vendor source, appliance packages, full private REA records and customer captures outside the repository. Keep the code and fixtures independently written. Add a capability only when its evidence and tests justify the exact claim being made.
