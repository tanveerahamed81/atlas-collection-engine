# REA contract: default IPv4 routes and VRF inventory

Release: **0.5.0**. Evidence reviewed: **2026-12-10**.

This extension implements independently written collection and parsing for the default IPv4 RIB and a bounded IOS XE VRF inventory. The source evidence establishes specific commands, dispatch branches and parsing behavior. Atlas makes its narrower execution policy and deliberate differences explicit. Passing a static analysis or a synthetic test does not establish full product equivalence or live hardware qualification.

The machine-readable receipts are [routes](rea-0.5.0-routes-receipt.json) and [VRFs](rea-0.5.0-vrfs-receipt.json). They contain source paths, SHA-256 identities, byte sizes, source line anchors, REA evidence IDs, view coverage, field contracts, budgets and implementation hashes. The [independent review](REVIEW-0.5.0.md) and [executed validation](VALIDATION-0.5.0.md) record the checks and repaired findings. Recovered source bodies and full analysis graphs remain outside the public repository.

## 1. Evidence boundary and actual REA work

The recovery archive is `IP_Fabric_Appliance_Recovery_v20.zip`, SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Its archived source index has 16,913 records and SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`.

Each selected original was extracted as inert text. Builders verified bytes against the index. An independent reviewer compared archive bytes, index declarations, extracted files and the retained REA asset identities. The result was **22 extracted copies representing 20 distinct source identities**, with all four representations agreeing. Original executable carrier and source-map bytes are absent, so their index-declared hashes were not independently rederived. This is not a complete 8.2.6 appliance audit.

The installed `rea-agents` version was **6.10.1**. Its entry SHA-256 was `029dbe9918c9af46f724915f255c94712b53afb8707a829fea35527a4d6a5576`. Three fresh `analyze_javascript_application` runs were followed by retained analysis views. Vendor JavaScript was never loaded or executed.

| Fresh REA pass | Inventoried files | Fresh syntax-selected files | Result and limit |
|---|---:|---:|---|
| Routing command, IOS parser and direct support | 12 | 12 | Syntax complete; zero parse failures; application partial; semantics unknown with 6,986 unknowns |
| VRF command, IOS parser, schema and validation | 9 | 5 | Selected syntax complete; four helpers inventoried but not newly selected; application and semantics partial with 953 semantic unknowns |
| Native-VRF constants | 1 | 1 | Syntax complete; examination limited by the 512 alias-selection bound; application partial; semantics unknown with 510 unknowns |

There are **18 distinct files selected for fresh syntax analysis**, not 22. The two builders retained **31 successful follow-up views**, including explicitly identified helper reuse. The independent reviewer retained three additional exhausted asset-identity views. Earlier helper analysis is reused from the 0.4.0 VLAN evidence bundle, identified in the VRF receipt. Per-run unknown counts are not unique defect counts. Exhausting a view means that view's records were retrieved; it does not make the application graph complete.

## 2. Exact command contracts

| Observation | Source-backed command | Atlas execution policy |
|---|---|---|
| Default IPv4 routes | `show ip route` when protocol/destination arguments are absent and pipe is disabled | Fixed literal command after qualified identity; no generated suffix or context switch |
| VRF inventory | `show vrf detail`, then `show ip vrf detail` | Preserve order; try the second only after explicit unsupported syntax |
| Named-VRF route command | Individual `show ip route vrf <name>` construction is observed in the selected original | Deferred; no name interpolation or named-VRF execution in this release |

Authorization denial, timeout, disconnect, cancellation, truncation and unknown parser output never permit a syntax fallback. The command records preserve each actual attempt and its own bytes/hash. Parse diagnostics identify the attempt that produced them. The profile's IOS XE 16.x/17.x restriction is Atlas policy; neither selected original command branch establishes that numeric gate.

The original default-route loader declares fatal `ipRouteSummary` and `sn` prerequisites and can select destination, protocol and BGP-related branches. Atlas does not reproduce that scheduler. Its default RIB and VRF inventory are independent observations requiring identity. A wildcard that collects all VRFs is not established by the selected source. The original native IOS/IOS XE VRF value is an empty string; Atlas deliberately uses `routing_table: "default"` with `vrf: null`.

## 3. Source-to-implementation map

Paths below are relative to `packages/discovery-shared/src/`. Full hashes and line ranges are in the receipts.

| Evidence ID | Recovered source path | What it establishes |
|---|---|---|
| SRC-RTE01 | `worker/configuration/commands/cisco/routingTable/index.js` | Command construction, dispatch, dependencies and protocol/destination branches |
| SRC-RTE02 | `worker/configuration/commands/cisco/routingTable/parse/ios.js` | IOS prefix, route-code, next-hop, continuation and gateway parsing |
| SRC-RTE03 | `worker/configuration/commands/cisco/routingTable/validate.ts` | Original route and next-hop schema |
| SRC-RTE04 | `worker/configuration/commands/cisco/routingTable/parse/joinLines.js` | A recovered line-joining helper; its call site is not proved by the selected imports |
| SRC-RTE05 | `worker/configuration/commands/cisco/routingTableInVrf/index.js` | Individual named-VRF command substitution; execution remains deferred in Atlas |
| SRC-RTE06 / SRC-VRF04 | `worker/configuration/commands/cisco/helpers.js` | Pipe-disabled command suffix behavior |
| SRC-RTE13 | `lib/helpers/consts.ts` | Native IOS/IOS XE VRF literal |
| SRC-VRF01 | `worker/configuration/commands/cisco/vrfDetail/index.js` | Ordered commands and platform parser dispatch |
| SRC-VRF02 | `worker/configuration/commands/cisco/vrfDetail/ios/parse.js` | VRF headers, interface sections, AFI and route-target forms |
| SRC-VRF03 | `worker/configuration/commands/cisco/vrfDetail/validate.js` | Original VRF validation boundary |

Atlas code is in [routes.py](../atlas_collector/routes.py), [vrfs.py](../atlas_collector/vrfs.py), [profiles.py](../atlas_collector/profiles.py), [parsers.py](../atlas_collector/parsers.py), and [inspector.py](../atlas_collector/inspector.py). The recovered implementation was used as behavioral evidence; code and fixtures in this repository are independently written.

## 4. Default-route observation contract

Every accepted row declares `address_family: "ipv4"`, `routing_table: "default"`, and `vrf: null`. The enclosing result also records the exact command. A prefix is canonical CIDR with its original token, prefix length, explicit or subnet-heading mask source, protocol/code/detail, candidate-default marker and source span.

`next_hops` is an ordered list. Each hop independently keeps an address, normalized and raw interface, administrative distance, metric, raw age, optional next-hop VRF, path kind, raw lines and inclusive 1-based line span. Missing values remain null. No hop borrows another hop's address, distance, metric or interface. A next-hop VRF annotation does not change the route's table.

A wrapped route heading can own following supported paths. A blank, unknown or malformed barrier ends continuation and mask ownership. A slashless prefix requires an active, explicitly masked, non-variable subnet heading and a compatible aligned prefix. No classful mask is guessed. Explicit dotted masks must be contiguous. Distance is bounded to 0..255 and metric to 0..4,294,967,295 as Atlas policy.

Any table, VRF or address-family heading fences the remainder of this fixed default-table response. This includes a heading literally named `default`, because that token could also name a VRF. Control-bearing and overlong lines also make subsequent scope uncertain. A later heading never resets this fence. Earlier valid rows remain available with a partial result.

An explicit local `L /32` is retained. Gateway summaries are bounded metadata and never synthesize a `/0` route. Identical or conflicting route/path observations remain visible with diagnostics. A route without any valid path is omitted. A valid path before a malformed sibling remains with `complete: false`. That flag describes supported row parsing, not routing-table exhaustiveness or reachability.

Blank, legend-only and gateway-only output do not establish a successful empty table. No route next hop enters the discovery queue. FIB state, recursive next-hop resolution, installed forwarding, network topology and packet reachability are not established by these records.

## 5. VRF inventory contract

Each row preserves an opaque case-sensitive name, optional ID/RD, raw scalar spelling, interface observations, observed address-family sections, source span, duplicate-name indicator and conflicting fields. Names such as `default` and `Mgmt-vrf` receive no implicit special identity. Equal RDs do not merge rows or devices.

An exact supported name-only header can remain a partial observation. Generic headings and zero/none claims do not establish empty success. Internal `__Platform_*` records are omitted visibly; internal-only output does not become a recognized empty inventory.

Interfaces retain subinterfaces and the existing narrow Atlas canonicalization. Their presence does not prove interface existence, operational state, connectivity or traffic. IPv4, IPv6 and explicitly unscoped target sections remain separate. Unsupported AFI and unknown nested hierarchy boundaries cannot lend their context to later fields. Literal `RT:` prefixes stay in target values. An observed target does not prove effective route policy or installed routes.

| Collection state | `values` | `complete` | Meaning |
|---|---|---:|---|
| `unobserved` | null | false | No recognized section was observed |
| `observed` | Nonempty list | true | All tokens in the accepted bounded section were consumed |
| `unknown` | null | false | Malformed, conflicting, unfinished, unsupported or over-budget section; bounded raw tokens and count remain |
| `explicit_none` | Reserved | Not emitted | No exact absence grammar has been established |

`observed_count` counts encountered tokens, including rejected tokens; it is not the count of valid unique values. `address_families` lists observed sections and is not an exhaustive capability declaration. RD/RT text components use a bounded accepted-string grammar; it does not establish protocol wire-format validity. No VRF name becomes a command argument or connection target.

## 6. Resource and presentation limits

| Limit | Routes | VRFs |
|---|---:|---:|
| Input characters / line records | 2,000,000 / 50,000 | 2,000,000 / 50,000 |
| Characters per line | 4,096 | 4,096 |
| Route or VRF records | 4,096 | 4,096 |
| Paths per route | 64 | Not applicable |
| Gateway summaries | 16 | Not applicable |
| Tokens per collection / accepted values per command | Not applicable | 4,096 / 65,536 |
| Address families per record / per command | Not applicable | 64 / 4,096 |
| Retained diagnostics / characters per diagnostic | 100 / 512 | 100 / 512 |

The receipts specify additional scalar and raw-section budgets and exact overrun outcomes. Excess input is never silently treated as complete. Route line uncertainty fences subsequent rows; path omission marks its route incomplete. VRF collection overrun becomes unknown rather than a complete valid prefix. Record-budget excess cannot become complete success.

The offline inspector displays at most 100 rows from each fact table and eight paths from each route. Counts and omissions are explicit. Filters search displayed values only. Each path's distance, metric and interface stay together. VRF target values stay under their address family. Tables link to the corresponding command evidence. The complete report retains accepted parser results within the parser's own budgets; raw captures retain the command stream within the transport byte limit.

## 7. Review closure and remaining work

The independent reviewer tested command fidelity, namespaces, masks, route codes, multipath ownership, VRF identity, incomplete data, conflicts, provenance and bounds. Two actual defects were repaired: context headings bypassing a generic line guard, and unknown nested VRF text leaking scope into later fields. Independent reproductions passed after the fixes. An integration expectation was also corrected to preserve literal `RT:` token spelling.

The public regression suite and independent checks are recorded in [VALIDATION-0.5.0.md](VALIDATION-0.5.0.md). Hardware output captures, named-VRF/IPv6 routing, all model/release variants, the original scheduler, runtime dependency behavior, FIB/path computation and full proprietary-engine parity remain unqualified. Extend one explicitly documented behavior at a time with retained source evidence, authored tests and permitted lab validation.
