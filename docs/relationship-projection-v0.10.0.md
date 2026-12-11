# Original Atlas relationship projection — v0.10.0

The collector now records a bounded relationship model in `report.json` and presents it in the offline **Relationships** view. It uses the command evidence already collected for IOS XE and IOS XR. It opens no new session and sends no new command. [Implementation](../atlas_collector/topology.py) · [Publication path](../atlas_collector/evidence.py)

## Start and inspect

```bash
python -m atlas_collector demo --output runs/demo-v0100
python -m atlas_collector verify --output runs/demo-v0100
python -m atlas_collector explain --output runs/demo-v0100
```

The demo intentionally returns exit code **2** because one synthetic device is unsupported. Verification and explanation return **0** when the saved evidence verifies. Open `runs/demo-v0100/index.html`, select **Relationships**, and use a **Neighbor**, **Local interface**, or **Remote interface** button to inspect the exact capture that supports a row. The inspector works directly from a file. The saved [XE example](../examples/demo-inspector.html) and [XR example](../examples/demo-xr-inspector.html) provide the same flow without a collector installation.

For XR, use a separate directory:

```bash
python -m atlas_collector demo --platform iosxr --output runs/demo-xr-v0100
```

Both authored demos contain opposing LLDP and CDP observations between two devices. The expected model has **four resolved observation rows, one endpoint pair, and two distinct directions**. The unsupported third device remains visible in input coverage. Collection and projection status remain separate; the presence of one reciprocal pair does not make the whole snapshot complete. [Public integration tests](../tests/test_topology_delivery.py)

## What one relationship means

A neighbor advertisement supplies a local port, a remote port identifier and one or more protocol-defined addresses. Atlas first asks whether an advertised address identifies exactly one recorded collection-address entry. It then asks whether the local and remote port names each identify exactly one accepted interface observation. A successful match is an **observational endpoint candidate**.

| Result | Meaning |
|---|---|
| Resolved observation | The exact address-and-interface policy selected both endpoints |
| One-sided pair | All supporting resolved observations originate from one endpoint |
| Reciprocal pair | Resolved observations originate from both endpoints of the same pair |
| Unresolved observation | An address, interface, dependency or attribution condition was not established |
| Conflicting observation | One endpoint has more than one distinct proposed counterpart; all incident pairs are withheld |

LLDP and CDP from A toward B are two source observations but one direction. B toward A supplies the second direction only if both observations resolve to the same exact endpoint pair. Repeated protocol records do not manufacture reciprocity. Incoming conflicts matter as well: A:a toward B:b and C:c toward B:b are withheld even if B has no outgoing observation. This conservative rule can withhold legitimate shared-medium observations. It does not assert that such a network is invalid. [Projection tests](../tests/test_topology.py)

No pair certifies a physical cable, current link state, simultaneous sampling, a forwarding path or full network visibility. The model does not use interface operational state as a substitute for observed endpoint identity. A `complete` projection means the selected inputs met this policy, not that every network device or relationship was collected.

## Exact admission contract

The snapshot ID must be valid. Every collection-address record that parses as an IP literal enters the ambiguity index before eligibility filtering. A duplicate address remains ambiguous when one of its records is failed or unsupported. Canonicalizable noncanonical spellings participate in ambiguity checks but cannot themselves authorize endpoints. Invalid or whitespace-tainted addresses have no index key and cannot authorize an endpoint.

An eligible device must have matching `state` and `outcome` values of `complete` or `partial`, the correct snapshot ID, canonical address, an accepted attempt number, and a qualified IOS XE or IOS XR signature. `ObservationIndex` checks its identity capture, command alternatives, parser name, attempt namespace, capture hash/path metadata and source-span bounds. It reads already recorded facts; it does not run a parser. [Attribution implementation](../atlas_collector/provenance.py)

The interface and neighbor observations used for a match must be successful and fully consumed. A partial parser result remains visible but cannot supply a resolved endpoint. Missing commands, failed commands, duplicate command records, foreign attempts, invalid capture paths and inline-omitted body placeholders do not become valid evidence merely because a facts object exists.

Each interface name must select exactly one attributed row. Equal duplicate rows are still ambiguous. Recorded field conflicts, incomplete rows and duplicate-interface markers withhold that endpoint. Names are matched exactly as already recorded by the relevant parser; this layer applies no second normalization or cross-platform alias substitution.

LLDP uses management-address observations. CDP uses its recorded entry and management-address observations. Lists are bounded and typed; an invalid suffix withholds the row instead of leaving a successful prefix. Canonical IP literals are deduplicated within a row. No DNS lookup occurs. More than one collected match is ambiguous, and a self-neighbor is explicit. Uncollected addresses remain unmatched observations rather than invented devices.

The current collection address is the only device-address identity available to this projection. If a device advertises a different interface address, Atlas can leave that neighbor unresolved even when a human knows both addresses belong to the same chassis. Hostnames, chassis IDs, MAC addresses and serials do not fill that gap.

## Why this differs from the recovered SQL

The [source reconstruction](reconstruction-relationships-v0.10.0.md) contains policies that match interface IPs, chassis identity and several port-name representations. Some policies establish one distinct serial and then select a first matching interface. Atlas does not claim equivalence with those queries. Its current input model is narrower, and its policy requires one exact endpoint observation on each side. The distinction is explicit in `policy = atlas_exact_collection_address_and_port_v1`.

The source review supplies design questions and failure cases. It does not make the independent Python implementation vendor code, prove the missing orchestration, or qualify a device lab. The original implementation and authored fixtures are public; recovered source bodies remain outside the repository.

## Evidence and saved output

Each retained row has a stable observation ID, protocol, local and remote endpoint fields, advertised and unmatched addresses, decision, reason and separate source references. The neighbor capture, local interface capture and remote interface capture are not collapsed into one provenance record. References retain snapshot ID, collection address, device attempt, exact command, command attempt ordinal, raw path, SHA-256 and byte length.

Where the parser recorded a row span, the reference includes its decoded-body line rule and inclusive line span. The existing IOS XE LLDP parser does not record row spans. Such rows use an explicitly labelled command reference and row index with `line_basis = not_recorded`; no line number is invented. A browser source button still opens the exact accepted capture.

Links contain sorted endpoint identities, a stable content-derived ID, direction count and supporting observation IDs. Device coverage contains admission state and dependency outcomes. Counts and reason totals describe the complete retained result; diagnostics retain a bounded sample.

```mermaid
flowchart TD
    A["Accepted collection evidence"] --> B{"Unique collected peer?"}
    B -->|No| U["Unresolved decision and source"]
    B -->|Yes| C{"Unique attributed ports?"}
    C -->|No| U
    C -->|Yes| D{"One counterpart per endpoint?"}
    D -->|No| F["Conflict; withhold incident pairs"]
    D -->|Yes| G["Group pair and count directions"]
```

This diagram describes Atlas's original policy, not the unrecovered vendor orchestration.

## Publication and recovery

`EvidenceStore.build_report` derives the projection after it has assembled the queue's accepted device records. Normal publication and read-only finalization preflight call that same builder. The derivation is deterministic: it uses no random value or clock, does not mutate input, and adds no external side effect. The finalization protocol still requires the exact staged report bytes to match the reconstruction before original database writer access. [Report builder](../atlas_collector/evidence.py) · [Finalization verifier](../atlas_collector/finalization.py)

The initial integration placed the projection only in the collector's publication path. The independent resume test correctly refused it because the read-only state reconstruction omitted the new key. Moving the derivation to the shared builder repaired the mismatch. No comparison was removed or relaxed. This observed defect and repair are retained in the review record.

`explain` verifies saved evidence and copies the stored projection. It does not apply today's model to old captures. An older report without this field is `not_recorded`. The inspector likewise renders stored data. New code changes package identity, so a new 0.10.0 collection uses a new output directory; old snapshots remain readable.

## Bounds and practical limits

| Input or output | Bound / behavior |
|---|---|
| Device records | 512; a larger input blocks the whole projection |
| Rows in one observed input | 4,096 |
| Neighbor rows across inputs | 8,192 |
| Interface rows across inputs | 32,768 |
| Addresses in one neighbor row | 32, counted before deduplication |
| Selected text values | 512 characters |
| Diagnostic sample | 100 entries; full reason/count totals retained |
| HTML/explanation previews | 100 entries per displayed projection list, with omissions declared |

A global budget breach returns no accepted prefix. Per-row malformed values remain explicit unresolved decisions when an attributable row is available. Input omission caused by the existing report's inline payload budget can withhold a dependency; the original captured file remains available separately. The model does not silently treat the placeholder as command output.

Cross-snapshot device identity, multiple addresses for one chassis, chassis/stack deduplication, LLDP opaque port-ID resolution, MAC/hostname fallback, logical/physical link equivalence and shared-medium analysis remain outside this policy. There is no hardware or production-scale performance qualification in this release. [Validation scope](VALIDATION-0.10.0.md)
