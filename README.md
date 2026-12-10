# Atlas Collection Engine

An independent implementation of an evidence-led network collection engine, built for the **IP-FABRIC-DECONSTRUCT** project. It discovers permitted devices, identifies a supported platform, resolves a command plan, collects over a trusted SSH session, preserves raw channel bytes, parses a small feature set, and publishes a durable snapshot with an offline browser inspector.

**Current release: 0.5.0, engineering preview.** The core pipeline runs. Initial collection support is Cisco IOS XE 16.x/17.x within the explicit version syntax and output subset described below. Tests use authored synthetic inputs and local SSH emulators. Hardware qualification and full proprietary-engine parity are not established.

## Start with the offline demo

Requires **Python 3.11 or newer**. The demo and inspector need no third-party Python package, Internet connection, device credentials, PuTTY, or SecureCRT.

```bash
python -m atlas_collector demo --output runs/demo-v050
```

The demo intentionally exits **2**: two devices complete, and one deliberately unknown device remains unsupported. The snapshot is correctly `partial`. This is the expected result.

Open `runs/demo-v050/index.html` directly in your browser, or run:

```bash
python -m atlas_collector inspect --output runs/demo-v050 --port 8765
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
8. Default IPv4 routes include connected, local, static, OSPF and multipath examples. VRF inventory preserves names, IDs, route distinguishers, interfaces, and separate IPv4/IPv6 route-target observations. Missing target directions remain unobserved. VRF names and route next hops never create commands or discovery targets.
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

Only an **unsupported-syntax** result permits the next command alternative. Authorization denial, timeout, disconnection, cancellation, or truncation does not. A failed or desynchronized shell stops further commands on that session.

Session preparation has its own exact allowlist and evidence record. A framed, empty response accepts paging setup. Unsupported syntax, authorization denial, or an unexpected response body makes the device partial while allowing collection through the bounded pager handler. A timeout, disconnect, output/page limit, cancellation, or desynchronized shell stops later commands. The pager and byte limits remain active even after successful setup. Terminal-width changes, automatic enable-mode entry, context switching, and persistent configuration changes are outside this release.

IOS, IOS XR, and NX-OS have basic identity recognition only. **They do not have collection profiles.** ACI, FTD, controller APIs, Telnet, credential rotation, full VRF collection, complete topology/graph analysis, and broad vendor support are future work. `python -m atlas_collector capabilities` prints the exact boundary.

## Run a permitted live lab

Install the optional SSH dependency on the intended collector computer:

```bash
python -m pip install -e '.[ssh]'
```

The tested optional dependency set is recorded in [requirements-ssh-tested.txt](requirements-ssh-tested.txt). The engine has no cloud dependency. An offline target needs the appropriate Python and SSH wheels transferred beforehand; this repository does not bundle a Python runtime or Windows wheels.

Copy [examples/lab.json](examples/lab.json). Replace the documentation addresses with your authorized lab addresses and explicit CIDRs. Set a read-only username. Prepare a `known_hosts` file using fingerprints checked through a trusted process; the collector never accepts an unknown or changed key automatically. Paths in the JSON are relative to the configuration file.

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

On a restart, invoke the same command and output directory with the identical configuration and package files. A changed parser, profile, code file or package asset requires a new output directory. Existing snapshots remain readable with `verify` and `inspect`. A new 0.5.0 collection needs a new output directory because earlier releases have different package hashes or lack the required identity. Expired attempts are eligible for bounded retry. A cancelled snapshot is terminal; use a new output directory for a new run. Run one collector process per output directory. The queue's claim transactions are independently tested across multiple database connections, but the entire application is not a distributed service.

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

Without AsyncSSH, the SSH-dependent tests are explicitly skipped. Install `.[ssh]` to run them. **All six Windows/Ubuntu Python 3.11–3.13 jobs passed for 0.5.0.** Each Ubuntu job passed 425 tests; each Windows job passed 424 and skipped one POSIX-only filesystem test. All SSH tests ran. The local SSH-enabled run passed all 425 with no skips. Independent review passed 47 parser adversaries and eight replay invariants. Every hosted release guard checked 79 intended Git files with zero findings. See the [verified CI run](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48635049670) and [docs/VALIDATION-0.5.0.md](docs/VALIDATION-0.5.0.md) for the exact tested commit, durations and limits. The previous release remains in [docs/VALIDATION-0.4.0.md](docs/VALIDATION-0.4.0.md).

REA was used again to trace default-route and per-VRF command construction, IOS parsing, prefix/mask handling, multipath continuations, VRF inventory, address-family boundaries, helper dependencies and loader prerequisites. Selected recovered source bytes were matched to the archived source index before static analysis. See [docs/REA-ROUTES-VRFS.md](docs/REA-ROUTES-VRFS.md) and its companion receipts for exact source hashes, analysis coverage, uncertainty and deliberate design differences. The earlier switchport/VLAN pass remains in [docs/REA-SWITCHPORT-VLANS.md](docs/REA-SWITCHPORT-VLANS.md). Full analysis outputs remain outside this repository because they can embed recovered source.

The recovered archive and index establish the selected source bytes. Original carrier and source-map bytes were absent from this archive, so their index-declared provenance was not independently rederived. These analyses do not establish a complete 8.2.6 appliance audit or proprietary-engine equivalence. Prior passes remain in [docs/REA-INTERFACES-CDP.md](docs/REA-INTERFACES-CDP.md) and [docs/REA-BEHAVIOR-CONTRACT.md](docs/REA-BEHAVIOR-CONTRACT.md).

### Route and VRF interpretation

Route observations belong to the literal `show ip route` command, `address_family: "ipv4"`, `routing_table: "default"`, and `vrf: null`. Each row retains its prefix, original prefix token, prefix length, mask source, protocol/code/detail, candidate-default marker, source span and observed next hops. Each hop keeps its own address, interface, distance, metric, age text, optional next-hop VRF, raw lines and source span. Values never carry from one hop to another. A supported local `/32` remains an observation. A gateway summary stays separate metadata and does not create a route.

Any routing-table, VRF or address-family heading fences the remaining output of this fixed default-table command, including a heading named `default`. Unreadable control or overlong lines also make scope uncertain. Later routes cannot silently inherit default context. Valid earlier rows remain available with a partial result. A slashless prefix requires a supported, non-variable subnet heading with a usable mask; a dotted mask must be contiguous. Unsupported protocols, bad paths, broken continuations and exceeded budgets remain diagnostics. Blank text, headings and gateway text alone never prove an empty RIB. These observations do not establish FIB state, next-hop resolution or packet reachability.

VRF inventory preserves case-sensitive names, optional numeric IDs and route distinguishers, interface observations, and address-family-scoped import/export route targets. Names are opaque values. They never become commands, SSH targets or global identity keys. A route distinguisher is not treated as a unique VRF identifier. Unscoped target sections remain `unspecified`; unsupported families fence attribution. Each collection records `state`, `values`, bounded `raw`, `observed_count`, and `complete`. A fully consumed nonempty collection is `observed`. An absent section is `unobserved`; malformed, conflicting or over-budget sections are `unknown`, with `values: null`. `explicit_none` is reserved and is not emitted because the selected evidence did not establish an exact absence grammar.

This release collects VRF inventory and the default IPv4 RIB separately. It does not collect named-VRF routes, switch context, generate `show ip route vrf <name>`, use an all-VRF wildcard, or implement the reference loader's summary/serial/protocol/BGP dependency behavior. Read [docs/REA-ROUTES-VRFS.md](docs/REA-ROUTES-VRFS.md) before extending these boundaries.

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
- [Current validation and repaired findings](docs/VALIDATION-0.5.0.md)
- [Default-route and VRF evidence contracts](docs/REA-ROUTES-VRFS.md)
- [Switchport and VLAN evidence contracts](docs/REA-SWITCHPORT-VLANS.md)
- [Session preparation and inventory evidence](docs/REA-SESSION-INVENTORY.md)
- [Interface and CDP evidence contracts](docs/REA-INTERFACES-CDP.md)
- [Qualification roadmap](docs/ROADMAP.md)
