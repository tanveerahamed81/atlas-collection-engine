# Local IPv4 observations — v0.11.0

Atlas now collects the distinct IOS XE command `show ip interface` and preserves its supported local IPv4 observations. Each address retains its interface, prefix, primary or secondary role, routing-context observation, command capture and output line. This is an original, bounded implementation informed by the [L3 source reconstruction](reconstruction-l3-identity-v0.11.0.md).

The new feature does not supply identity to the relationship resolver. The existing relationship policy still matches a neighbor to an exact, unique collection address and an observed port. Local IP fields, route next hops, ARP entries and borrowed unnumbered references do not authorize a new connection. See [profiles.py](../atlas_collector/profiles.py), [local_addresses.py](../atlas_collector/local_addresses.py) and [topology.py](../atlas_collector/topology.py).

## 1. Why a separate observation is necessary

The recovered IOS L3 task depends on `show ip interface`. Its parser is separate from the physical-interface parser used for `show interfaces`. The source also enriches L3 address lists with unnumbered references, selected ARP entries and FHRP information before the database loader sees them. A row in that broader list is therefore not automatically a unique, configured address owned by one physical device. These distinctions are documented against exact source members in the L3 study, especially sources `L3ID110-S01` through `S10` and `S14` through `S18`.

Atlas's first implementation keeps only explicit primary and secondary numbered fields in the address list. It records the borrowed IP of an unnumbered interface separately. It preserves unknown routing context instead of supplying the recovered parser's empty/native default. Its same-address checks operate only inside one collected device result. They do not deduplicate chassis or establish network-wide ownership.

## 2. Follow one address from command to inspector

```mermaid
flowchart TD
    I["Admitted IOS XE identity"] --> C["Capture show ip interface"]
    C --> P{"Supported record and fields?"}
    P -->|Yes| F["Parse interface and address lines"]
    P -->|Partial| U["Keep diagnostics and fenced records"]
    F --> A["Check capture and attempt attribution"]
    U --> A
    A --> M["Derive scoped address observations"]
    M --> S["Save device result and snapshot"]
    S --> V["Inspect exact address line"]
```

1. The existing signature and version policy admits Cisco IOS XE 16.x or 17.x within its explicit syntax. IOS, NX-OS and other families do not gain this feature through a similar-looking output.
2. The reviewed plan issues the literal `show ip interface` after `show interfaces`. It has no interpolated interface or VRF argument. The plan validator refuses to bind this parser to another literal, including `show ip interface brief`.
3. The terminal and evidence layers retain the command attempt, decoded body, raw channel bytes, length, SHA-256, snapshot ID, collection address, device attempt and lease namespace. This is decrypted SSH-channel evidence, not a network packet capture.
4. The parser builds records from exact interface headers and supported indented fields. Its source lines use LF boundaries; CRLF is accepted. Line numbers refer to the decoded command body, not raw byte offsets.
5. After collection and session cleanup, `derive_models` invokes the pure address model. `ObservationIndex` checks that the input belongs to the accepted command and device attempt. No command, network call, file read or parser rerun occurs in the derivation.
6. The device artifact retains the result. Normal publication and recovery read that recorded device result. `explain` returns a bounded copy after verification; it does not derive a new address model for an older snapshot.
7. The offline inspector shows both numbered addresses and interface records. Each address has its own source button. The interface record button opens the containing record; the address button opens the exact address line.

The relevant implementation is [ip_interfaces.py](../atlas_collector/ip_interfaces.py), [provenance.py](../atlas_collector/provenance.py), [models.py](../atlas_collector/models.py), [explain.py](../atlas_collector/explain.py) and [inspector.py](../atlas_collector/inspector.py).

## 3. Supported fields and deliberate limits

| Observed form | Stored meaning | Boundary |
|---|---|---|
| Exact interface header with operational and protocol text | Record owner and retained state text | Interface names are preserved exactly in this parser; it adds no alias conversion. |
| `Internet address is` followed by IPv4/prefix | Primary numbered address | Full-line match, canonical IPv4 and prefix 0–32 required. |
| Primary IPv4 followed by a dotted mask | Primary address with derived prefix | Only contiguous netmasks are accepted. Host-mask interpretation is refused. |
| `Secondary address` with prefix or dotted mask | Secondary numbered address | Same address and mask checks; not inferred from ARP. |
| Ordinary VPN Routing/Forwarding marker | Observed interface VRF name | No marker means unknown; it does not mean default. |
| Tunnel VPN Routing/Forwarding marker | Separate tunnel VRF name | Never substitutes for the interface VRF. |
| Unnumbered marker with parenthesized IPv4 | Borrowed reference with `ownership: false` | Never inserted into the numbered-address list. |
| Internet protocol processing disabled | Explicit disabled observation | Retained as a record, even with no numbered addresses. |
| Selected MTU, ACL and helper-address lines | Counted, known but unmodeled lines | These fields do not supply local address ownership. |
| Other lines or unsupported controls | Visible partial parse and an ownership boundary | Later fields cannot attach to the preceding record. |

The parser deliberately supports a small output grammar. It does not claim complete real-device `show ip interface` coverage. An unfamiliar ancillary line can make a capture partial and end the current record's field ownership. Full command output remains available for diagnosis. IPv6, negotiated-address variants, additional command variants and hardware qualification are open work.

## 4. Do not collapse these states

Consider three authored examples:

| Observation | Correct interpretation |
|---|---|
| `Vlan100` has `198.51.100.1/24` and an ordinary VRF marker `BLUE` | An observed numbered address on that exact interface in the observed context. It remains a candidate, not a global identity. |
| `Loopback0` has `192.0.2.200/32` and no VRF marker | The address is observed. Its routing context is unknown in this subset. |
| `Tunnel0` says it is unnumbered and references `192.0.2.200` | The IP is a borrowed reference. It is not another numbered address owned by `Tunnel0`. |

A tunnel can have both an interface VRF and a tunnel VRF. The inspector gives them separate columns. A conflicting context is displayed as **Conflicting (withheld)**; it is not displayed as an ordinary missing value.

IP processing disabled and a numbered address in the same record are contradictory. The address list is withheld. Numbered and unnumbered forms in the same record also withhold the numbered list. Repeated or conflicting primary observations do not select a preferred winner. These are explicit Atlas policies, not claims of equivalence with the recovered implementation.

## 5. Duplicate addresses and partial evidence

The derivation validates the whole admitted input before publishing rows. A malformed container, invalid source attribution or global budget violation clears all rows. This prevents a valid prefix of a malformed input from being presented as the complete admitted result.

Within a well-formed input, the model retains attributable partial observations with visible row status and diagnostics. All address results carry `candidate_only: true` and `eligible_for_correlation: false`. A partial observation never upgrades a relationship or collection target.

| Case inside one device result | Model behavior |
|---|---|
| Duplicate exact interface records | Retain diagnostic records; withhold their numbered addresses. |
| Same IP on different interfaces in the same observed VRF | Retain ambiguous candidates and mark the records partial. |
| Same IP in distinct observed VRFs | Keep the contexts separate; no cross-VRF merge. |
| Same IP overlaps a record with unknown or conflicting context | Record unknown scope overlap; do not select a unique context. |
| Same IP appears once numbered and once as an unnumbered reference | Keep the numbered observation and the borrowed reference in separate fields. |
| Partial command with an attributable valid address line | Retain it as a partial candidate with its exact source reference. |
| Failed, unsupported or unattributed command | Block this derived feature; keep other collected features available. |

The parser and model do not infer that no retained address means the device has no address. The output is a declared subset, with explicit omissions and dependency outcomes.

## 6. Evidence contract

A model address contains `family`, `address`, `prefix_length`, `role`, `network`, `state`, `source`, `candidate_only` and `eligible_for_correlation`. An ambiguous address additionally records a reason. Its `source` binds the address to a command key, alternative, attempt index, raw path, hash, byte count, snapshot, collection address, device attempt and a one-line decoded-body span.

The containing interface row has a separate record source, ordinary routing context, tunnel context, unnumbered-reference state, IP-processing state, row status and diagnostics. A present context or borrowed reference also retains its own field source. The model copies values instead of mutating the parsed facts.

`ObservationIndex` validates recorded metadata relationships; it does not cryptographically attest that a parsed field is true. `EvidenceStore` verifies saved bytes against an unsigned manifest. Together they make the derivation reviewable, but neither establishes device authenticity, physical identity, simultaneous observation or forwarding correctness.

## 7. Resource bounds

| Boundary | Limit |
|---|---:|
| Parser text | 2,000,000 characters |
| Parser lines | 50,000 |
| One raw line | 4,096 characters |
| Interface records | 4,096 |
| Numbered-address lines / candidates per record | 128 |
| Numbered-address lines / candidates per command | 16,384 |
| Diagnostic samples | 100 |
| Diagnostic codes per row | 32 |
| Interface / context text | 128 characters |
| Saved-model rows in HTML / explanation preview | 100 per feature |
| Nested address candidates in a model preview | 100 across the feature, with total and omitted counts |
| Address rows rendered from the displayed records | 100, with an omission notice |

Full model rows remain in the saved device artifact and `report.json`. HTML/explanation copies retain total and omitted counts where they trim row lists. The address table separately declares its rendering limit. Budgets are admission rules, not claims that a real device can never exceed them.

## 8. Run and inspect

```bash
python -m atlas_collector demo --output runs/demo-v0110
python -m atlas_collector verify --output runs/demo-v0110
python -m atlas_collector explain --output runs/demo-v0110 --address 192.0.2.1
```

The demo uses authored documentation addresses and opens no network socket. Its deliberately unsupported third device makes the overall snapshot partial and returns exit code 2. Open `runs/demo-v0110/index.html`, select an admitted XE device, and find **Local IPv4 address observations**. Inspect the unknown-context uplink, the primary and secondary addresses in BLUE, and the tunnel's borrowed reference. The separate IOS XR demo retains its existing command subset; it does not run this command.

The tests cover field grammar, record fencing, masks, contradictions, duplicates, routing-context separation, malformed metadata, budgets, exact field attribution, read-only explanation, resumed snapshots and command binding. The [validation record](VALIDATION-0.11.0.md) gives the qualified tree and actual execution results. Hardware-device qualification remains pending.
