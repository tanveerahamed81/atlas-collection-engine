# IOS XE interface and CDP behavior contract

## Scope and evidence quality

The next Atlas extension can collect `show interfaces` and `show cdp neighbors detail` on the already qualified IOS XE profile. These command choices and family dispatches are observed in retained original source bytes. The Python implementations, stricter recognition rules, synthetic fixtures, discovery policy and the existing IOS XE version qualification remain Atlas design decisions.

Fresh REA analysis examined six interface-related source files and four CDP files as inert JavaScript. All selected files parsed, but application and semantic graph coverage remain partial. Static analysis does not establish live device behavior, original runtime reachability, complete upstream dependencies or hardware qualification. The authoritative file identities and exact ranges are in `source-ledger-0.2.0.json`; fresh analysis identity and coverage are in `rea-0.2.0-receipts.json`.

The profile cites canonical ledger records `SRC-IF01`, `SRC-IF03`, `SRC-IF04`, `SRC-CDP01`, `SRC-CDP02` and `SRC-CDP03`. Supporting boundary and helper records appear alongside them in this contract. These are source-ledger IDs; the fresh REA-generated `ev_*` identities are recorded separately in the analysis receipts.

Original source bodies, retained customer/lab outputs and complete REA graphs stay outside the public repository. Only this paraphrased contract, hashes and sanitized receipts are intended for publication.

## Provenance boundary

The interface originals match the supplied identity/interfaces source manifest, whose origin is described as recovered baseline_v9 originals. That manifest does not supply carrier or source-map identities for the interface files; those facts remain unknown. The shared Cisco helper has a matching copy in the richer CDP manifest.

The CDP manifest records source-map indices, source hashes, an `ipf-discovery` carrier path and carrier/map SHA-256 identities. Its embedded schema provenance names a historical `ipf-discovery_8.2.0+329_amd64` package. This continuation rehashed retained source files and manifests, not the original carrier or map. These are retained provenance assertions, not a fresh complete package audit or a newly established release identity.

## Interface command and record boundaries

`SRC-IF01` lines 20–55, 57–96 dispatch Cisco IOS and IOS XE to `show interfaces` and the shared IOS parser. There is no numeric version gate in that command. `SRC-IF05` lines 12–24 optionally appends a pipe; using the plain command is an observed branch.

`SRC-IF02` lines 13–47 and 75–95 opens records from interface headers containing interface name, link state and line-protocol state. Names may contain slashes, dots, hyphens and colons. Indented lines belong to the current record. It separately recognizes pseudowires. Lines 96–119 report malformed records, skip deleted interfaces and reject a result with no parsed interfaces. Therefore blank or wholly unrecognized output must not become a successful empty interface table.

A narrow independent parser should require the complete standard header before accepting a record. It may support physical interfaces, VLAN interfaces, loopbacks and subinterfaces through that same explicit grammar. Unsupported pseudowire or other header shapes should remain visible as partial/unknown until implemented. Start fresh state at every record boundary. An incomplete or conflicting sibling must not inherit identity, state, address or counters from the preceding record.

### Observed interface facts

| Fact | Source anchor | Suggested Atlas representation |
|---|---|---|
| Original interface name and link/protocol state | `SRC-IF02` 13–47; `SRC-IF04` 64–71 | Preserve name and the explicit state texts; separately expose normalized operational and protocol states. |
| Administrative-down, bare link-down, standby and spoofing reasons | `SRC-IF05` 205–237 | Normalize only known explicit forms; do not infer configured administrative-up from ordinary operational up/down. |
| MAC address | `SRC-IF03` 22–24, 146–149 | Validate and normalize an explicitly observed address; no fabricated value when absent. |
| Description | `SRC-IF03` 29, 155–158 | Preserve description as record text. |
| MTU and bandwidth | `SRC-IF03` 89–91, 160–165 | Nonnegative numeric MTU and explicit bandwidth with units; the current Atlas field is `bandwidth_kbps`. Preserve units or reject malformed units. |
| Duplex and speed | `SRC-IF03` 51–82, 181–305 | Implement only recognized literal/numeric forms; retain unknown/auto as such. |
| Packet, byte and error totals | `SRC-IF03` 307–327 | Nonnegative integer counters only when observed; missing is not zero. |
| Additional counters, rates, tunnels and elapsed times | `SRC-IF03` 108–126, 329–441 | Wider upstream behavior; defer unimplemented facts without claiming full field parity. |

### Output-drop unit dependency

`SRC-IF01` lines 99–120 determines whether selected Catalyst IOS XE platforms report output drops in bytes by consulting a separate command dependency. `SRC-IF03` lines 452–467 then estimates packet drops using total output bytes/packets, or removes the value if conversion is not possible. Atlas has not reconstructed that complete dependency. It must either retain a clearly labeled raw drop value with unknown unit or omit a normalized packet-drop value. It must not label the raw count as packets for every IOS XE platform.

### Independent recognition policy

Recognized headers and their valid facts can survive beside malformed siblings, but the parser must report partial parsing with diagnostics. The current Atlas numeric policy accepts unsigned 64-bit values with bounded decimal tokens. Oversized or malformed normalized fields remain unknown with diagnostics; they must not cause an unhandled conversion failure. This bound is an independent implementation policy, not an upstream schema claim. Invalid core numeric fields and conflicting duplicate fields/names must not silently overwrite earlier observations or produce complete success. The exact diagnostics and returned schema are original Atlas policy. Raw command evidence remains the source of omitted detail.

## CDP command and record boundaries

`SRC-CDP01` lines 13–47 selects `show cdp neighbors detail` and the shared IOS parser for IOS/IOS XE; there is no alternate command or numeric release gate. Lines 81–98 consume the optional pipe flag and version-derived command properties. Use the plain observed command branch with the existing device scope, timeout, command budget and release qualification controls.

`SRC-CDP02` lines 37–54, 67–109, 140–153 and 166–191 establishes a new record at Device ID and keeps records with identity, local Interface and outgoing Port ID. The source contains a Slot/Port remote variant. Device ID or an address alone is insufficient for a trustworthy complete neighbor record.

Retain original `device_id` and `remote_port_raw`; expose standardized `local_port` and `remote_port`, optional platform/capabilities and separate `entry_addresses`/`management_addresses` observations. The complete raw command preserves original field text. Multiple IPv4/IPv6 observations may occur; normalize and deduplicate addresses without assuming the final IPv4 is the preferred management address. The retained parser selects the most recent IPv4 into a singular field, but that is not proof of management priority.

### Independent CDP safety and completeness rules

- Address candidates must come from explicitly recognized entry/management address sections of the current record. Software/version text, platform descriptions, hostnames and port labels cannot supply discovery addresses.
- Keep address observation roles where available. A complete neighbor may have no IP address and still be useful topology evidence.
- Reset every record field at the next Device ID and on malformed boundaries. Repeated/conflicting identity or port labels remain diagnostics, never cross-record merging.
- A started but incomplete record, malformed IP address, inconsistent declared count or unexpected output must be partial/unknown, not a complete table.
- Blank output is unknown. Any supported explicit zero/disabled grammar is an Atlas recognition rule unless separate evidence verifies that device grammar.
- Preserve complete records next to invalid siblings with an explicit partial result. Candidate admission still passes the engine's existing address validation, allowlist, exclusions, depth and device limits.
- CDP and LLDP contribute observations independently. Do not overwrite one protocol's candidates with the other. Canonical queue identity prevents duplicate connections while protocol origins remain visible.

These deliberately differ from upstream's silent-empty behavior: `SRC-CDP02` can omit incomplete blocks, and `SRC-CDP03` permits an empty outer array. The reconstruction should expose that uncertainty instead of copying it.

## Test boundary for this extension

Use original synthetic data for standard and administrative-down interface records; VLAN/loopback/subinterface names; missing versus zero counters; malformed numeric fields; duplicate/conflicting records; unknown bodies; and mixed valid/invalid siblings. For CDP cover IPv4/IPv6, multiple address sections, no-address neighbors, version-body address decoys, incomplete final records, count contradictions and cross-record leakage. Engine integration should show both protocol origins retained, one connection per canonical target, and unchanged scope/lease/budget enforcement.

Synthetic success proves these authored cases and the implemented contracts. It does not qualify a physical device family, complete command feature set or timing behavior.

## Deferred inventory and remaining unknowns

No original `show inventory` command/parser was located in the bounded retained nonarchive source search. A prior narrative reference is insufficient to claim reconstructed inventory behavior. Archive/HTML/PDF interiors were outside that negative search. Inventory support remains deferred; this does not imply upstream lacks it.

Original carrier/map revalidation, real IOS XE hardware qualification, exact dependency scheduling, every vendor parser variant and XR/NXOS full collection support remain outside this extension.
