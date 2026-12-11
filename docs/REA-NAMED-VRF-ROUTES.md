# Named-VRF IPv4 collection — REA contract for 0.6.0

Atlas now implements a bounded, explicitly enabled path from accepted VRF inventory to separately attributed IPv4 route observations. This document separates recovered-source observations, independent implementation decisions, public CLI-format evidence, and remaining unknowns. It extends the [0.5.0 default-route and inventory contract](REA-ROUTES-VRFS.md).

The implementation is original Python. Recovered JavaScript was inspected as inert source. No vendor module was executed and no production device was contacted for this release. The supplied archive does not establish complete proprietary-engine parity or an exhaustive 8.2.6 appliance audit.

## 1. What the source establishes

| Evidence | Observed behavior | Limit of the claim |
|---|---|---|
| `SRC-RTE05`, named route builder, lines 57–96 | The selected IOS/IOS XE branch requires a nonempty `vrfName`. With destination/protocol absent and piping disabled, it builds an individual named route command. | This branch does not establish wildcard collection, a safe argument grammar, or device-wide support. |
| `SRC-RTE05`, dependency and scheduler branches, lines 29–43, 100–120, 208–292 | The original entry uses VRF inventory and declares per-VRF route-summary and serial prerequisites; destination and BGP-related choices can create other argument lists. | Atlas does not reproduce that full prerequisite or optimization system. |
| `SRC-RTE06`, lines 427–435 | A helper retains unique non-native names in encountered order with exact-value comparisons. | Exact comparisons in this helper do not prove Cisco CLI case sensitivity or that arbitrary names can be safely interpolated. |
| `SRC-RTE07`, lines 1797–1835; `SRC-RTE01`, lines 235–250 | The command-output helper keeps text with its argument object. Route parsing receives text, version and arguments. | These are static observations; actual runtime module resolution and cache behavior remain unproven. |
| `SRC-RTE02`, lines 126–176 | The original IOS route parser carries the supplied VRF argument into route records. Next-hop leak context is separate. | The body is not independently proving its own namespace. |
| `SRC-VRFSCHED01`, dependency loader, lines 34–118 | The selected loader validates definitions, conditionally selects serial or parallel mapping, invokes its supplied loader, and distinguishes fatal/time-out errors from default substitution. | This is one selected loader source, not complete runtime reachability or dependency behavior. |

The exact source identities, anchors, retained views and uncertainty ledger are in [the scheduler receipt](rea-0.6.0-scheduler-receipt.json). The [parser receipt](rea-0.6.0-route-context-receipt.json) records argument binding and the selected context-grammar investigation. The older IDs retain their meanings from 0.5.0.

### Additional investigation for output headings

The selected IOS route parser does not establish an explicit routing-table-name heading grammar. Two neighboring parsers were examined with a new, bounded REA analysis: the IOS route-summary parser and the specific-route parser. Neither selected source supplied that rule. This is a bounded negative finding about those sources, not an assertion that the entire appliance has no such rule.

Separate primary Cisco documentation supports the heading spelling. The [IOS XE VRF leak example](https://www.cisco.com/c/en/us/support/docs/ip/ip-routing/216541-vrf-configuration-examples-on-ios-xe.pdf) pairs a command for VRF A with its matching routing-table heading. The [IOS XE 16.11 EVN guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/evn/configuration/xe-16-11/evn-xe-16-11-book.pdf), page 64, supplies a corresponding RED example. These examples support CLI format; they do not demonstrate this Atlas implementation on hardware.

Atlas independently chooses a stricter admission rule: a single exact, case-sensitive matching heading may occur before any route, subnet-prefix, continuation or gateway data. Its line and span are retained as supporting output. The issued command remains the namespace authority.

## 2. Actual REA work and source identity

The analysis uses the retained installation of `rea-agents` **6.10.1**. Its CLI entry SHA-256 is `029dbe9918c9af46f724915f255c94712b53afb8707a829fea35527a4d6a5576`. Existing retained graphs were queried for already analyzed source; new producers answered specific remaining questions.

| Work | Actual selected scope | Retained result |
|---|---|---|
| Scheduler and caller tracing | Eight new views over the existing routing graph; a new dependency-loader producer selects 1 of 5 inventoried files, followed by 2 views | Selected syntax complete, no parse failure; application and semantics partial, with 4 application unknowns and 204 semantic unknowns. The other 4 files are deliberately unexamined in that producer. |
| Parser argument tracing | Three new views over the retained IOS route graph | Reused evidence, not a new source analysis. The reference pages cover all 19 matching records, followed by the selected source item. |
| Heading-grammar investigation | One new producer selects 2 neighboring parser files, followed by 4 views | Both parse successfully. The selected application graph is complete within that two-file tree; semantics remain unknown with 228 unknowns. |

An exhausted view means that its selected page/item has no further results. It does not make its parent analysis, runtime behavior or the whole appliance complete. Semantic unknown counts describe the tool's retained analysis, not a numerical confidence score.

The original recovery ZIP SHA-256 is `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. The archived source index SHA-256 is `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. Selected archive members, index declarations, extracted bytes and retained REA source assets were reconciled independently. Original carrier and source-map files are absent from the archive; their index-declared hashes are retained as declarations and were not independently rederived.

Only metadata receipts are public. Full graphs, selected recovered source bodies, failed-case reproductions and private review evidence remain outside this Git repository.

## 3. Admission and command generation

The two configuration fields are:

```json
{
  "collect_vrf_routes": false,
  "max_vrf_routes": 16
}
```

The first field requires an actual boolean. The second requires an actual integer from 1 through 64; booleans are not accepted as integers. The default is disabled. The offline CLI demo explicitly enables the feature using authored inputs.

The planner accepts only a `success` inventory outcome with recognized, nonempty rows, no unparsed content, no omitted internal records, and valid capture provenance. A partial inventory cannot authorize even its apparently usable names. This deliberately sacrifices some coverage to keep incomplete input from becoming an executable plan.

Each name must match the independent ASCII policy `[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}`. The planner preserves case. It withholds `all` in every case, wildcard characters, whitespace, controls, shell separators, Unicode and overlong names. Every member of a duplicate or casefold-colliding group is withheld. Conflicting records and invalid row spans are also omitted. These are Atlas restrictions; they do not claim to describe every valid Cisco VRF name.

Candidates remain in observed order. Valid candidates receive opaque keys such as `routes_vrf_0001`. The key is unrelated to the device-supplied name, so names do not become file paths or DOM identifiers. A candidate beyond the configured budget remains an explicit omission. The planner records at most 4,096 decisions and declares any excess separately.

The budget applies to each device attempt. Retries may collect the same name again with a new lease and evidence identity. With one exact command per selected name, the named-command ceiling across attempts is `max_attempts × max_vrf_routes` for a device; existing byte, command, device and session bounds remain in force.

The generated specs join the existing observation loop after inventory parsing. They run after the fixed default route observation. Identity and successful inventory are dependencies. A successful default RIB is not a dependency, but an invalid shell still blocks every later command.

## 4. Context is part of the contract

Each generated spec contains a frozen, revalidated `RouteContext`:

```json
{
  "address_family": "ipv4",
  "routing_table": "vrf",
  "vrf": "BLUE",
  "command": "show ip route vrf BLUE"
}
```

The exact command and name must agree. The plan validator rejects a named route command without its required typed context and inventory source. A context-free route parser is valid only for the literal default command.

These namespaces are distinct:

| Observation | Namespace |
|---|---|
| Default RIB | `routing_table: default`, `vrf: null` |
| VRF literally named `default` | `routing_table: vrf`, `vrf: default` |
| Named BLUE RIB | `routing_table: vrf`, `vrf: BLUE` |
| A BLUE route whose next hop is annotated GREEN | Route stays BLUE; GREEN is a separate next-hop field |

Identical prefixes in these contexts remain independent observations. No prefix join, RD-based merge or route-to-discovery expansion occurs.

### Command identity before parsing

At identity, session preparation and every collection command, the engine compares returned command metadata with the exact command it issued. It writes received bytes first. A mismatch records `command_context_mismatch`, keeps requested and returned metadata, withholds facts, invalidates the session and prevents further commands on that shell. This also closes the possibility of treating a named response as default output.

### Output interpretation

The parser API is `parse_routes(text, *, context=None)`. Named results carry `context_provenance.basis: planned_command`. Headerless output has `observed_context: null`. A matching accepted heading adds its name, exact raw line and inclusive line span; it never changes the requested context.

Duplicate, late, mismatched, case-mismatched, malformed, indented, extra-spaced, control-bearing, non-ASCII or overlong named headings create a sticky fence. A later matching heading cannot restore trust. Otherwise unclassified named text also fences the remaining output. Recognized legend, gateway, subnet, route and path forms retain their bounded diagnostic behavior: an invalid field in such a form does not automatically erase all subsequent supported observations.

Default parsing preserves its prior row and envelope schema. Any table/VRF/address-family heading still fences the remainder of default-command output, including a heading literally named `default`. Both default and named modes now validate line controls and length before blank-line handling. This closes the reproduced acceptance of routes after vertical-tab-only, form-feed-only and overlong all-space lines.

Existing limits remain: 2,000,000 input characters, 50,000 LF records, 4,096 characters per line, 4,096 route rows, 64 paths per route, 16 gateway observations and 100 retained diagnostics of at most 512 characters. A blank, heading-only, legend-only or gateway-only response does not prove an empty RIB.

## 5. Inventory provenance and durable evidence

A frozen `InventorySource` links each named command to its authorizing inventory observation:

| Field | Meaning |
|---|---|
| `command_key`, `command` | Inventory feature and actual successful command alternative |
| `attempt_index` | Zero-based alternative index; a fallback remains index 1 |
| `raw_path`, `sha256` | Exact retained channel-byte artifact and its digest |
| `snapshot_id`, `address`, `device_attempt` | Collection and device-attempt identity |
| `row_index` | Zero-based accepted inventory row index |
| `start_line`, `end_line` | Inclusive, one-based decoded inventory-body lines |

The source digest describes raw decrypted SSH application-channel bytes, not a packet capture or decoded-text digest. Line spans describe the decoded body, not offsets into encrypted packets.

Persisted artifact paths are POSIX-formatted on every host. Inventory-source validation interprets them with `PurePosixPath` and compares them with the attempt directory in the same representation. This avoids rejecting valid Windows captures while preserving cross-attempt rejection.

Named attempt metadata is assembled once in the existing byte-first immutable write path. It contains the command context and inventory source before parser admission. Each accepted named envelope and row retains the inventory binding. Optional fields are absent from ordinary default captures, preserving their existing shape. The new planning stage is an explicit addition to device command/fact collections.

Cancellation, whole-device deadlines and stale leases cannot publish an old attempt as accepted facts. Interrupted or rejected capture files remain inspectable. Configuration and implementation identity prevent changed settings or package bytes from silently resuming the same snapshot. This remains a local collection engine, not a distributed scheduler or an authenticity-attestation service.

## 6. Planning and execution outcomes

| Condition | Planning or execution behavior |
|---|---|
| Feature disabled | Visible `disabled` plan, zero generated commands; base collection can complete |
| Inventory denied, unknown, partial or invalid | Visible `blocked` plan; no named commands; enabled collection is partial |
| Some candidate names omitted | Visible `partial` plan with reasons and selected/omitted counts |
| Eligible candidates fit the budget | `planned` means commands were selected; inspect their individual execution outcomes |
| Named command unsupported or denied | Preserve its result; no syntax fallback; other named commands may proceed on the valid shell |
| Timeout, disconnect, limit or command mismatch | Preserve received evidence; stop using that shell; later commands remain unexecuted/skipped |
| Some route rows accepted with diagnostics | Partial observation; no claim of an exhaustive or empty routing table |

The plan's coverage value is `observed_inventory_only`. Neither a complete plan nor an accepted route response establishes all device VRFs, a complete RIB, installed FIB entries, resolved next hops or working packet forwarding.

## 7. Inspector and reproducible demo

The inspector shows the default RIB and each named RIB separately. Named table envelopes must match the recorded command context; a row with a different context is flagged. The command menu labels the requested VRF while retaining opaque internal keys. Planning decisions show policy, inventory outcome, budget, reasons and individual command outcomes.

Inventory-source navigation verifies command, ordinal, path, hash, snapshot, address and device attempt before selecting an inventory capture. It does not silently jump to the first fallback attempt. Named output headings and command-derived context are described separately.

Each fact table previews at most 100 rows. Each planning-list copy previews at most 100 decisions. The preview declares omitted counts and directs the reader to the complete report. The existing total 32 MiB HTML payload bound remains. Device values are inserted as text; the page makes no external network requests.

The authored demo gives BLUE and GREEN the same `198.51.100.0/24` prefix as the default table, with distinct path observations. It demonstrates actual parsing, binding, durable capture and display. The synthetic neighbor cycle is still bounded and the deliberately unknown third device remains unsupported.

## 8. Deliberate differences and next qualification gate

Atlas's opt-in policy, name restrictions, casefold collision rejection, command budget, explicit provenance, sticky heading fence and success-only inventory admission are independently chosen defenses. They are not asserted to be original IP Fabric behavior. The original summary/serial/protocol/BGP/destination dependency system is not implemented by this extension.

IPv6 routing, broad vendor profiles, full VRF/controller models, packet-path computation and packaged Windows distribution remain outside this release. Hardware validation is the next qualification gate: record the exact model/release, approved command set, successful and unsuccessful output forms, framing behavior, and independent route/context comparison. Current passing replay and local SSH tests establish only their declared cases.

Executed results and repaired findings are recorded in [VALIDATION-0.6.0.md](VALIDATION-0.6.0.md) and [REVIEW-0.6.0.md](REVIEW-0.6.0.md).
