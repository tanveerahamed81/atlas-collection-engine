# Atlas Collection Engine

An independent implementation of an evidence-led network collection engine, built for the **IP-FABRIC-DECONSTRUCT** project. It discovers permitted devices, identifies a supported platform, resolves a command plan, collects over a trusted SSH session, preserves raw channel bytes, parses a small feature set, and publishes a durable snapshot with an offline browser inspector.

**Current release: 0.6.0, engineering preview.** The core pipeline runs. Initial collection support is Cisco IOS XE 16.x/17.x within the explicit version syntax and output subset described below. Tests use authored synthetic inputs and local SSH emulators. Hardware qualification and full proprietary-engine parity are not established.

## Start with the offline demo

Requires **Python 3.11 or newer**. The demo and inspector need no third-party Python package, Internet connection, device credentials, PuTTY, or SecureCRT.

```bash
python -m atlas_collector demo --output runs/demo-v060
```

The demo intentionally exits **2**: two devices complete, and one deliberately unknown device remains unsupported. The snapshot is correctly `partial`. This is the expected result.

Open `runs/demo-v060/index.html` directly in your browser, or run:

```bash
python -m atlas_collector inspect --output runs/demo-v060 --port 8765
```

Then open **http://127.0.0.1:8765** on the same computer. The listener serves only the saved inspector. It has no network-action endpoint. On Windows, double-click **Start-Demo.cmd** after installing Python 3.11 or newer. This is a Python application, not yet a packaged Windows executable.

A saved synthetic example is included at [examples/demo-inspector.html](examples/demo-inspector.html). It opens directly without a server. It is a result from this engine, not a mock dashboard.

### What the demo demonstrates

1. Seeds `192.0.2.1` and `192.0.2.3` enter an explicit documentation-address scope.
2. The first device returns a positive IOS XE identity.
3. Paging setup sends `terminal length 0` and accepts a framed empty response. Its ARP command succeeds. The first MAC command reports unsupported syntax, so the engine tries the second defined alternative.
4. LLDP and CDP both report `192.0.2.2`. The engine retains both origins and opens one session for the address. Interface records expose states, explicit counters and output drops with an unknown unit. Hardware inventory keeps chassis, power-supply and transceiver observations; a missing serial stays unknown.
5. The second device reports the first device as a neighbor. The queue suppresses that loop.
6. The unknown device stops after identification and remains unsupported.
7. Switchport observations preserve operational mode, encapsulation, separate VLAN fields, and the allowed-list state. VLAN records preserve ID, name, and status. The inspector presents both as tables with a link to the source command.
8. Default IPv4 routes include connected, local, static, OSPF and multipath examples. VRF inventory preserves names, IDs, route distinguishers, interfaces, and separate IPv4/IPv6 route-target observations. Missing target directions remain unobserved. The demo explicitly enables named-VRF IPv4 collection. BLUE and GREEN keep separate command contexts, even for prefixes also present in the default RIB. Inventory names and route next hops never create discovery connections.
9. Every accepted command capture is written with a byte length and SHA-256. The inspector exposes decoded text, raw stream, hex, fallback attempts, parsed facts, and queue events. Observation tables filter only their displayed values and state preview limits.

## What is implemented

| Boundary | Behavior |
|---|---|
| Scope | Explicit include networks; exclusions win; IPv4/IPv6 canonicalization; no implicit DNS resolution or subnet sweep |
| Work queue | Snapshot-scoped SQLite records, bounded device/depth budgets, concurrent workers, atomic claims, leases and attempt fencing |
| Restart | Durable task state; expired work can be reclaimed; identical completed runs open no new session; changed configuration or package-file identity cannot silently resume |
| Discovery | LLDP management and CDP entry/management addresses with provenance; duplicate/cycle handling; shortest-known-depth relaxation and accepted-observation re-expansion |
| Identification | Positive family signatures; unknown/conflicting identity remains explicit; recognition is separate from collection qualification |
| Session preparation | Separate exact command allowlist after qualified identity; empty-body acceptance; visible partial fallback to bounded paging; invalid sessions stop |
| Hardware inventory | Complete NAME/DESCR and PID/VID/SN records; unknown values retained; malformed and conflicting observations diagnosed |
| Switchports | Observed operational mode and encapsulation; separate access/native/voice VLAN values; complete, unknown, all and none allowed-list states |
| VLANs | IDs 1..4094, observed names and status; wrapped records and unsupported status diagnostics; no port-membership inference |
| Default IPv4 routes | Explicit default-table context, canonical prefixes, connected/local and supported protocol observations, separate next-hop distances/metrics/interfaces, wrapped/multipath records and line provenance |
| VRF inventory | Case-sensitive names, optional IDs/RDs, interface lists and address-family-scoped import/export target lists; unknown or unobserved collections remain explicit |
| Named IPv4 routes | Explicit opt-in; successful inventory prerequisite; safe case-preserved names; per-attempt command budget; separate command/route namespaces and exact inventory provenance |
| Command plan | Dependency validation, stable ordering, shared prerequisite identity, one active command per shell, ordered syntax fallback |
| SSH | Optional AsyncSSH; mandatory known-host verification; ambient SSH configuration, agent, and key discovery disabled |
| Terminal | Incremental UTF-8, common ANSI/backspace/carriage-return handling, exact learned prompt plus quiet period, split pager handling |
| Limits | Connect, idle, command and device deadlines; output and pager limits; bounded retries |
| Evidence | Byte-first capture; per-command durable writes, immutable attempt paths, content-derived device identity, frozen manifest and verification |
| Outcomes | `complete`, `partial`, `unsupported`, `failed`, and `cancelled` remain distinct; failure is not an empty table |
| Inspector | Fully offline HTML; search, status filters, switchport/VLAN/route/VRF tables with displayed-value filters, raw/decoded/hex views, hashes, facts, neighbors and event history |

## Actual command scope

The initial unknown-address bootstrap sends `show version`. The engine does **not** claim this one command can identify every vendor. An unsupported or ambiguous result terminates collection explicitly.

After a positive Cisco IOS XE identity with a qualified 16.x/17.x version string:

| Feature | Ordered command alternatives |
|---|---|
| Identity | `show version` |
| Session preparation | `terminal length 0` |
| ARP | `show ip arp` |
| MAC | `show mac-address` → `show mac address-table` |
| LLDP | `show lldp neighbors detail` |
| Interfaces | `show interfaces` |
| CDP | `show cdp neighbors detail` |
| Hardware inventory | `show inventory` |
| Switchports | `show interface switchport` |
| VLANs | `show vlan brief` → `show vlan-switch brief` |
| VRF inventory | `show vrf detail` → `show ip vrf detail` |
| Default IPv4 RIB | `show ip route` |
| Named IPv4 RIB (opt-in) | One exact `show ip route vrf <validated observed name>` per admitted VRF; no syntax fallback |

Only an **unsupported-syntax** result permits the next command alternative. Authorization denial, timeout, disconnection, cancellation, or truncation does not. A failed or desynchronized shell stops further commands on that session.

Session preparation has its own exact allowlist and evidence record. A framed, empty response accepts paging setup. Unsupported syntax, authorization denial, or an unexpected response body makes the device partial while allowing collection through the bounded pager handler. A timeout, disconnect, output/page limit, cancellation, or desynchronized shell stops later commands. The pager and byte limits remain active even after successful setup. Terminal-width changes, automatic enable-mode entry, context switching, and persistent configuration changes are outside this release.

IOS, IOS XR, and NX-OS have basic identity recognition only. **They do not have collection profiles.** ACI, FTD, controller APIs, Telnet, credential rotation, IPv6 routing and a complete VRF model, complete topology/graph analysis, and broad vendor support are future work. `python -m atlas_collector capabilities` prints the exact boundary.

## Run a permitted live lab

Install the optional SSH dependency on the intended collector computer:

```bash
python -m pip install -e '.[ssh]'
```

The tested optional dependency set is recorded in [requirements-ssh-tested.txt](requirements-ssh-tested.txt). The engine has no cloud dependency. An offline target needs the appropriate Python and SSH wheels transferred beforehand; this repository does not bundle a Python runtime or Windows wheels.

Copy [examples/lab.json](examples/lab.json). Replace the documentation addresses with your authorized lab addresses and explicit CIDRs. Set a read-only username. Prepare a `known_hosts` file using fingerprints checked through a trusted process; the collector never accepts an unknown or changed key automatically. Paths in the JSON are relative to the configuration file.

### Enable named-VRF routes deliberately

Live configuration defaults to `"collect_vrf_routes": false`. Set it to `true` to enable the new planner. `"max_vrf_routes": 16` limits the selected names in **each device attempt**; the allowed range is 1..64. A retried device can repeat its commands under a new attempt identity. The total named-command bound across attempts is `max_attempts × max_vrf_routes` per device. Existing device, command, byte and session limits still apply.

Only a successful, recognized, fully consumed inventory response may authorize names. The planner preserves name case and admits the narrow ASCII policy `[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}`. It withholds `all` in every case, wildcard syntax, unsafe names, duplicate names, casefold collisions, conflicting observations, invalid provenance and names beyond the budget. These are conservative Atlas rules, not a claim about all legal Cisco VRF names.

The `vrf_route_plan` stage records policy, inventory outcome, candidate decisions, selected/omitted counts, limits and the exact inventory capture. A planned command is not proof that it executed successfully. Each named result uses an opaque key such as `routes_vrf_0001`, an immutable context, and its inventory command/attempt/hash/row/line provenance. The inspector links back to that exact attempt, including a successful fallback. Disabled and blocked planning remain visible. The plan covers the returned inventory observations, not every VRF on a device.

Validate without opening a connection:

```bash
python -m atlas_collector plan --config examples/lab.json
```

Provide a password through the environment variable named by `password_env`, or use explicit `client_keys` paths. Do not place the password in the JSON. Then run:

```bash
python -m atlas_collector collect --config examples/lab.json --output runs/lab-001 --live
python -m atlas_collector verify --output runs/lab-001
python -m atlas_collector inspect --output runs/lab-001
```

On a restart, invoke the same command and output directory with the identical configuration and package files. A changed parser, profile, code file or package asset requires a new output directory. Existing snapshots remain readable with `verify` and `inspect`. A new 0.6.0 collection needs a new output directory because earlier releases have different package hashes or lack the required identity. Expired attempts are eligible for bounded retry. A cancelled snapshot is terminal; use a new output directory for a new run. Run one collector process per output directory. The queue's claim transactions are independently tested across multiple database connections, but the entire application is not a distributed service.

**Exit codes:** `0` = complete/valid; `2` = completed with partial/unsupported/failed device coverage or cancellation; `1` = input/operational error or integrity failure; `130` = terminal interrupt outside managed collection handling.

## Evidence output

Each run writes:

- `run.json`: snapshot identity, configuration digest, package-file hashes and their combined resume binding.
- `state.sqlite3`: queue, attempts, origins, retained neighbor observations, and event history.
- `artifacts/<snapshot>/<address-hash>/<attempt-token>/`: per-command raw `.bin` files, command metadata, and the accepted device document.
- `manifest.json`: file hashes, byte counts, snapshot outcome, and evidence mode.
- `report.json`: accepted device results and run history; hashed by the manifest.
- `index.html`: bounded offline inspection view of the report.

Raw data means **SSH application channel bytes after decryption**, including echo, pager, and prompt bytes. It is not a packet capture. The decoded view is a separate interpretation. Command errors and partial captures are retained. Interrupted/stale attempts can remain in the artifact store for inspection but do not become accepted device results.

The manifest detects changes relative to its recorded hashes. It is **not digitally signed** and cannot prove authenticity if an attacker can replace both evidence and manifest. The SQLite database and generated HTML are not themselves covered as immutable source evidence. The implementation fingerprint is a compatibility guard; it does not attest Python, third-party dependencies, loaded code objects or the device. Live captures may contain operational network data and stay under the selected output directory; they are ignored by Git.

## Validation and evidence

```bash
python -m unittest discover -s tests -v
python tools/check_repository.py
```

Without AsyncSSH, the SSH-dependent tests are explicitly skipped. Install `.[ssh]` to run them. The final local SSH-enabled suite passes **503 tests with zero skips**. Independent review passes **191 distinct checks** across parser, planner, collection/evidence and inspector boundaries. The actual CLI demo verifies 67 manifest files and keeps default, BLUE and GREEN routes separate. The corrected [hosted matrix](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48679824999) passed all six Ubuntu/Windows Python 3.11–3.13 jobs at commit `1dd2bdca558fb255eb8ff861eb8153d9a2a3a687`: Ubuntu passes all 503 tests; Windows passes 502 and skips one POSIX-specific test. All SSH tests execute. Exact results and the retained initial Windows failure are in [docs/VALIDATION-0.6.0.md](docs/VALIDATION-0.6.0.md). The previous verified matrix remains in [docs/VALIDATION-0.5.0.md](docs/VALIDATION-0.5.0.md).

REA was used extensively through retained caller/parser/helper views, a fresh selected dependency-loader analysis, and a separate bounded heading-grammar investigation. An independent reviewer reconciled 29 extracted copies representing 23 distinct source identities against archive/index/local/retained-asset evidence. New source producers selected three files in total; reused views are reported separately. See [docs/REA-NAMED-VRF-ROUTES.md](docs/REA-NAMED-VRF-ROUTES.md), its two metadata-only receipts, and [docs/REVIEW-0.6.0.md](docs/REVIEW-0.6.0.md) for observations, policy differences, repaired findings and unknowns. Earlier analyses remain in [docs/REA-ROUTES-VRFS.md](docs/REA-ROUTES-VRFS.md) and [docs/REA-SWITCHPORT-VLANS.md](docs/REA-SWITCHPORT-VLANS.md). Full analysis outputs remain outside this repository because they can embed recovered source.

The recovered archive and index establish the selected source bytes. Original carrier and source-map bytes were absent from this archive, so their index-declared provenance was not independently rederived. These analyses do not establish a complete 8.2.6 appliance audit or proprietary-engine equivalence. Prior passes remain in [docs/REA-INTERFACES-CDP.md](docs/REA-INTERFACES-CDP.md) and [docs/REA-BEHAVIOR-CONTRACT.md](docs/REA-BEHAVIOR-CONTRACT.md).

### Route and VRF interpretation

Default route observations belong to the literal `show ip route` command, `address_family: "ipv4"`, `routing_table: "default"`, and `vrf: null`. Each row retains its prefix, original prefix token, prefix length, mask source, protocol/code/detail, candidate-default marker, source span and observed next hops. Each hop keeps its own address, interface, distance, metric, age text, optional next-hop VRF, raw lines and source span. Values never carry from one hop to another. A supported local `/32` remains an observation. A gateway summary stays separate metadata and does not create a route.

Any routing-table, VRF or address-family heading fences the remaining output of this fixed default-table command, including a heading named `default`. Unreadable control or overlong lines also make scope uncertain. Later routes cannot silently inherit default context. Valid earlier rows remain available with a partial result. A slashless prefix requires a supported, non-variable subnet heading with a usable mask; a dotted mask must be contiguous. Unsupported protocols, bad paths, broken continuations and exceeded budgets remain diagnostics. Blank text, headings and gateway text alone never prove an empty RIB. These observations do not establish FIB state, next-hop resolution or packet reachability.

VRF inventory preserves case-sensitive names, optional numeric IDs and route distinguishers, interface observations, and address-family-scoped import/export route targets. Names are opaque inventory values. Only the explicitly enabled planner may admit a name under its separate command-argument policy. Names never become SSH targets or global identity keys. A route distinguisher is not treated as a unique VRF identifier. Unscoped target sections remain `unspecified`; unsupported families fence attribution. Each collection records `state`, `values`, bounded `raw`, `observed_count`, and `complete`. A fully consumed nonempty collection is `observed`. An absent section is `unobserved`; malformed, conflicting or over-budget sections are `unknown`, with `values: null`. `explicit_none` is reserved and is not emitted because the selected evidence did not establish an exact absence grammar.

Named route rows use `routing_table: "vrf"`, the exact case-preserved `vrf`, and the exact issued command. A VRF literally named `default` stays distinct from the default table. `context_provenance.basis` is `planned_command`. Headerless output can carry that trusted command context. One exact `Routing Table: <name>` heading before any route, prefix, path or gateway data may agree with it; the heading is recorded separately and never selects a namespace. Mismatched, duplicate, late, malformed, unreadable or overlong headings fence later rows. Otherwise unclassified text fences named output. Recognized legend, gateway, subnet, route and path forms retain their bounded diagnostic behavior. Existing default-row schemas remain unchanged.

The engine checks the returned command identity at every execution stage. A mismatch preserves bytes and requested/returned metadata, withholds facts, and stops further commands on that session. Blank control-bearing or overlong route lines now reach the context guard before whitespace handling.

This release keeps default and named RIB observations separate. It does not switch shell context, use an all-VRF wildcard, collect IPv6 routes, resolve forwarding paths, or reproduce the reference loader's summary/serial/protocol/BGP dependency behavior. Read [docs/REA-NAMED-VRF-ROUTES.md](docs/REA-NAMED-VRF-ROUTES.md) for the new command-binding contract, evidence and deliberate differences. The prior default-route/inventory analysis remains in [docs/REA-ROUTES-VRFS.md](docs/REA-ROUTES-VRFS.md).

### Switchport and VLAN interpretation

Switchport rows report operational mode separately from the raw operational and administrative encapsulation fields. Operational encapsulation takes precedence when it is present; an explicit unknown operational value cannot silently become an administrative value. Configured administrative mode and enabled/routed state are not reconstructed in this release. Access, native, and numeric voice VLANs remain distinct observations.

The trunk allowed-list object has `state`, `ids`, `raw`, and `complete`. Explicit numeric lists materialize sorted IDs. `none` has an empty list. `all` is symbolic (`ids: null`, `complete: true`) for the domain 1..4094, avoiding thousands of duplicated integers per interface. Unobserved or malformed lists remain incomplete; a trailing comma, invalid range, unsupported token or conflict cannot become a complete subset. Read `state` and `complete` together; a null `ids` field alone does not mean failure.

VLAN rows retain ID, name, original status and normalized status. The parser deliberately accepts 1..4094; the recovered source schema's upper bound of 4095 is documented as a difference. Unknown statuses and malformed sibling records produce diagnostics. Blank or header-only output does not prove an empty VLAN database. Port text in `show vlan brief` is outside this output contract, so this table does not establish VLAN-to-port membership.

### Inventory interpretation

Each accepted inventory row has a nonblank name and an observed NAME/DESCR plus PID/VID/SN record frame. SN can be on the same line or a separate following line. Explicit blank description, product, version, or serial values become JSON `null`; they do not erase a complete named component. Source spans identify the original lines. A missing field label, malformed record, conflicting known product/version for the same name and serial, or unsupported text produces diagnostics. Valid sibling observations remain available.

Blank or arbitrary inventory output is `parse_unknown`, never a verified empty inventory. There is no established empty-success grammar for this command. Component names remain as observed; interface subnames are not collapsed. An inventory record does not replace the device fingerprint, merge devices by serial, establish module health, or prove redundancy.

### Interface and neighbor interpretation

Interface state, description, MAC, MTU, bandwidth, speed and selected counters are normalized only when observed. Integer fields are bounded to unsigned 64-bit values; invalid or unsupported numeric forms make the parse partial. A missing counter stays absent. Ordinary operational up/down does not establish configured administrative-up. Output drops retain `unit: "unknown"` because the platform-specific conversion dependency is not implemented. The browser preserves values above JavaScript's exact integer range as decimal strings; `report.json` retains integer types.

CDP requires a Device ID, local interface and outgoing port. Entry and management address sections remain separate in each row; software-description addresses cannot become discovery candidates. A neighbor without an IP remains a useful observation, but creates no connection. Unknown lines, incomplete records, conflicting fields and count mismatches remain visible. These parsers cover declared subsets, not every CLI form.

All implementation and fixtures in this repository are independently written. Recovered vendor source, appliance packages, full private REA records, client data, and credentials are excluded. The behavioral evidence supports the reconstruction; passing these tests does not establish proprietary-engine equivalence.

## Read next

- [Architecture and lifecycle](docs/ARCHITECTURE.md)
- [Behavior contracts and REA limitations](docs/REA-BEHAVIOR-CONTRACT.md)
- [Current validation and repaired findings](docs/VALIDATION-0.6.0.md)
- [Named-VRF command binding and REA evidence](docs/REA-NAMED-VRF-ROUTES.md)
- [Default-route and VRF evidence contracts](docs/REA-ROUTES-VRFS.md)
- [Switchport and VLAN evidence contracts](docs/REA-SWITCHPORT-VLANS.md)
- [Session preparation and inventory evidence](docs/REA-SESSION-INVENTORY.md)
- [Interface and CDP evidence contracts](docs/REA-INTERFACES-CDP.md)
- [Qualification roadmap](docs/ROADMAP.md)
