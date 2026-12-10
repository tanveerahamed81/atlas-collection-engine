# Independent review — Atlas Collection Engine 0.5.0

This review covers the bounded IOS XE default IPv4 routing-table and VRF-inventory extension. It examines source identity, command dispatch, parser boundaries, evidence attribution and inspector presentation. No recovered vendor module was executed; no production device was contacted.

## Outcome

Two false-attribution defects were found and corrected before the validation freeze:

1. A malformed or overlong named-routing-table header could pass through a generic line guard and let later rows inherit the default context. Context fencing now precedes the generic guard, and uninspectable context remains fenced.
2. Unknown child text in a pending VRF collection could let deeper supported-looking AFI or table-ID fields escape the unknown scope. Invalid collection text now preserves the scope fence; nested headers cannot introduce accepted facts.

The independent parser review passes **47 authored adversarial cases**: 29 route cases and 18 VRF cases. The tests cover both findings, namespace isolation, mask ambiguity, ECMP ownership, local and case-sensitive route codes, per-path distance/metric values, duplicate/conflicting identities, unknown/empty output, malformed RD values, mixed-token collections, integer bounds and diagnostic limits. These checks supplement the implementation owners' public tests.

The initial integration test expectation for route-target token spelling was also aligned with the parser's literal `RT:` representation. Inspector rendering and tests preserve that representation.

## Source and REA evidence

The reviewer independently matched **22 extracted copies / 20 distinct source path-and-digest identities** across recovered archive bytes, archived source-index entries, extracted local files and three exhausted retained REA asset-reference views. Archive identity is SHA256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`; archived source-index identity is `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`.

| Fresh retained REA run | Inventoried source files | Syntax-selected files | Qualification |
|---|---:|---:|---|
| Routing command/parser and direct support | 12 | 12 | Selected syntax complete; application partial, semantics unknown; 6,986 semantic unknowns |
| VRF command/parser/schema and validation | 9 | 5 | Four inventoried helpers not newly syntax-selected here; application/semantic coverage partial; 953 semantic unknowns |
| Native-VRF constants supplement | 1 | 1 | Syntax complete; one examination limited by alias-selection bound; 510 semantic unknowns |

The table describes runs and selections, not 22 unique files. There are 20 distinct source identities and 18 distinct files selected for fresh syntax analysis. Earlier retained helper analysis is separate evidence. A complete asset-identity view is not a complete application analysis. Unknown counts are per retained run and are not runtime defect counts.

Original executable carrier and source-map bytes are absent from the recovery archive. Their index declarations cannot be independently authenticated from these recovered members. Static source identity does not establish live behavior, device qualification, or full product parity.

## Contract findings

| Area | Reviewed behavior |
|---|---|
| Commands | Fixed `show ip route` only; VRF detail attempts `show vrf detail` then `show ip vrf detail` after unsupported syntax only. Both are identity-qualified. |
| Routing namespace | Every accepted route identifies default IPv4 context. A named table, AFI switch or uninspectable context cannot relabel later rows. Next-hop VRF annotations remain path observations. |
| Mask and path ownership | No classful mask guessing. Explicit masks or proven non-variable subnet-group child masks are required. Unknown/malformed barriers stop mask and ECMP continuation ownership. |
| VRF identity | Names remain opaque and case-sensitive. RD is an observation, not a unique key. Duplicate names and conflicting IDs/collections remain visible. |
| Partial data | Unknown, blank, omitted-only and header-only output cannot prove a successful empty inventory. Invalid mixed collections remain incomplete rather than selecting their valid tokens. |
| Source divergence | Local interface routes are retained; gateway summaries do not synthesize routes. Original summary/serial/protocol/BGP scheduling and named-VRF command generation are outside this bounded implementation. |
| Discovery | Only existing qualified LLDP/CDP paths admit neighbor candidates. Route next hops and VRF names do not generate commands or SSH candidates. |
| Evidence | Captured command bytes precede parsing; parse diagnostics identify the successful attempt. Source/implementation continuity remains enforced by the existing engine. |
| Inspector | Default IPv4 context requires explicit matching fields. Each path keeps its own AD/metric/interface; RTs are AF-scoped. Display omissions and filter scope are stated. Read-only source-command navigation preserves attempt attribution. |
| Bounds | Explicit parser input, line, row, path, collection and diagnostic limits; unsupported and oversized data stay visible through bounded diagnostics. |

## Validation status

The root full suite passed **425 tests in 15.513 seconds, with zero skips**, with the optional SSH transport dependency installed. Those tests include isolated loopback SSH journeys; they do not qualify production equipment.

After the package freeze, the independent reviewer repeated all **47 parser adversaries** and ran a separate authored end-to-end replay. All passed. The combined replay verified eight invariants: unsupported-only ordered fallback, per-attempt diagnostic attribution, raw capture and matching hashes, nested VRF-scope fencing, named-route-context fencing, survival of valid earlier partial observations, no connection/command generation from allowed-range next hops or VRF names, and manifest verification with a partial aggregate outcome. Package hashes were unchanged before and after the replay.

Static inspector review confirms that report data remains text, default IPv4 labels require explicit matching context, each hop retains its own values, AF-scoped RT spelling is preserved, and preview/filter limits are visible. The root Node-backed inspector contract test also passed in the full suite. No unresolved correctness blocker remains within this reviewed scope. No package files were changed by the independent reviewer.

Final parser SHA256 values are `fb789fd059c695c9484a69f82bc5ad0c993ad88a7fa298336d03e79bfeca249b` (routes) and `5fd3c2f35f435f26a4a62ed48b7693fa345193999786b14d753f106bf2fe7bcf` (VRFs). Live IOS XE qualification, per-VRF RIB collection, FIB/path computation and original scheduler parity remain outside this release's demonstrated behavior.
