# Atlas Collection Engine

An independent implementation of an evidence-led network collection engine, built for the **IP-FABRIC-DECONSTRUCT** project. It discovers permitted devices, identifies a supported platform, resolves a command plan, collects over a trusted SSH session, preserves raw channel bytes, parses a small feature set, and publishes a durable snapshot with an offline browser inspector.

**Current release: 0.12.0, engineering preview.** Collection profiles cover Cisco IOS XE 16.x/17.x and a separate, bounded Cisco IOS XR 7.x slice within the explicit version syntax and output subsets below. This release repairs order-dependent route contradiction flags and exposes recorded prefix/next-hop conflicts in the offline inspector. The source studies deepen route application, staging and replay boundaries, with an explicit source/function inventory and audit-coverage limits. Tests use authored synthetic inputs and local SSH emulators. Hardware qualification and full proprietary-engine parity are not established.

Start the deeper source reconstruction at **[REA: coverage, route application and replay boundaries](docs/REA-DEEP-RECONSTRUCTION-0.12.0.md)**. The [coverage ledger](docs/REA-COVERAGE-v0.12.0.md) distinguishes source availability, syntax inventory, reviewed behavioral claims and appliance runtime execution. It does not claim that every function in 757 packages was semantically audited or that every appliance path ran. The [route defect and repair](docs/route-conflicts-v0.12.0.md) preserves concrete before/after checks. Previous layers remain in [v0.11 L3/completion](docs/REA-DEEP-RECONSTRUCTION-0.11.0.md), [v0.10 artifact/relationships](docs/REA-DEEP-RECONSTRUCTION-0.10.0.md), [v0.9 storage/ingestion](docs/REA-DEEP-RECONSTRUCTION-0.9.0.md) and [v0.8 execution/publication](docs/REA-DEEP-RECONSTRUCTION-0.8.0.md).

## Start with the offline demo

Requires **Python 3.11 or newer**. The demo and inspector need no third-party Python package, Internet connection, device credentials, PuTTY, or SecureCRT.

```bash
python -m atlas_collector demo --output runs/demo-v0120
```

The demo intentionally exits **2**: two devices complete, and one deliberately unknown device remains unsupported. The snapshot is correctly `partial`. This is the expected result.

Open `runs/demo-v0120/index.html` directly in your browser, or run:

```bash
python -m atlas_collector inspect --output runs/demo-v0120 --port 8765
```

Then open **http://127.0.0.1:8765** on the same computer. The listener serves only the saved inspector. It has no network-action endpoint. On Windows, double-click **Start-Demo.cmd** after installing Python 3.11 or newer. This is a Python application, not yet a packaged Windows executable.

A saved synthetic example is included at [examples/demo-inspector.html](examples/demo-inspector.html). It opens directly without a server. It is a result from this engine, not a mock dashboard.

### Run the IOS XR scenario

```bash
python -m atlas_collector demo --platform iosxr --output runs/demo-xr-v0120
python -m atlas_collector verify --output runs/demo-xr-v0120
```

On Windows, double-click **Start-XR-Demo.cmd**. Open `runs/demo-xr-v0120/index.html`, or the saved [XR example](examples/demo-xr-inspector.html). Two synthetic XR devices complete; one deliberately unknown device is unsupported, so exit code **2** is expected. The scenario exercises an XR-shaped prompt, timestamp paging acknowledgement, LLDP/CDP discovery, exact XR interface/inventory commands, and a cycle back to the first device. The selected demo platform is bound to resume metadata. Use a separate output directory for each scenario.

### Explain a saved run

```bash
python -m atlas_collector explain --output runs/demo-v0120 --address 192.0.2.1
python -m atlas_collector explain --output runs/demo-xr-v0120
```

`explain` verifies the manifest, report identity and reported raw-capture references, then prints the recorded stages, dependencies and model decisions as JSON. It opens no device connection, changes no saved file and does not reparse historical output. A legacy snapshot without derived models reports `not_recorded`. Exit code `0` means the saved evidence verified and the explanation was produced; the snapshot can still be partial. Hash verification is relative to the saved **unsigned** manifest.

### Attributed derived models

The IOS XE **Local IPv4 address observations** panel reads the dedicated `show ip interface` capture. It preserves explicit primary/secondary addresses, prefixes, exact interface names and observed or unknown routing contexts. Interface VRF and tunnel VRF stay separate. Unnumbered borrowed references never enter the numbered-address list. Each address opens its exact output line. These observations do not alter discovery or topology matching. Read the [local IPv4 contract](docs/local-ipv4-observations-v0.11.0.md) for grammar, ambiguity rules and limits.

The **Relationships** view matches LLDP/CDP advertisements against unique collected addresses and exact observed interfaces. It distinguishes one-sided and reciprocal endpoint pairs, withholds ambiguous or conflicting counterparts, and keeps unresolved decisions visible. Each row links separately to its neighbor, local interface and remote interface captures. The XE and XR demos each produce four resolved observations and one reciprocal pair. This is an original Atlas policy; reciprocal evidence does not certify a physical cable, live state or forwarding path. Read the [relationship projection guide](docs/relationship-projection-v0.10.0.md) for the exact contract and bounds.

The IOS XE **Derived interface model** panel joins the required interface observation to optional switchport evidence by an exact, unique normalized interface name. A failed optional command leaves the base observations visible with an explicit unavailable dependency. Duplicate names withhold enrichment. Each retained row has separate source references for its interface and switchport capture.

The **XR identity refinement** panel keeps the banner model and inventory-based result separate. A fully consumed, attributed inventory with one supported chassis record can supply or corroborate the effective model. Ambiguous components, missing PID, partial parsing or disagreement with the banner withhold promotion. The original fingerprint, profile admission and command sequence remain unchanged. No new device command is added by either derived model.

Select an **Interfaces**, **Switchport**, or **Inventory** source button to open the exact capture and a numbered decoded-body excerpt. Row references preserve the parser's line rule. These line numbers are separate from raw byte offsets. Full model results remain in `report.json`; HTML limits derived lists to 100 entries and declares every preview omission.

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
| Session preparation | Separate exact command allowlist after accepted identity; IOS XE empty-body and IOS XR single-timestamp acknowledgement policies; visible partial fallback to bounded paging; invalid sessions stop |
| Hardware inventory | Complete NAME/DESCR and PID/VID/SN records; unknown values retained; malformed and conflicting observations diagnosed |
| Switchports | Observed operational mode and encapsulation; separate access/native/voice VLAN values; complete, unknown, all and none allowed-list states |
| VLANs | IDs 1..4094, observed names and status; wrapped records and unsupported status diagnostics; no port-membership inference |
| Default IPv4 routes | Explicit default-table context, canonical prefixes, connected/local and supported protocol observations, separate next-hop distances/metrics/interfaces, wrapped/multipath records and line provenance |
| VRF inventory | Case-sensitive names, optional IDs/RDs, interface lists and address-family-scoped import/export target lists; unknown or unobserved collections remain explicit |
| Named IPv4 routes | Explicit opt-in; successful inventory prerequisite; safe case-preserved names; per-attempt command budget; separate command/route namespaces and exact inventory provenance |
| Command plan | Dependency validation, stable ordering, shared prerequisite identity, one active command per shell, ordered syntax fallback |
| Local IPv4 observations | Exact interface, primary/secondary role, prefix, observed or unknown context; borrowed references separate; per-address source lines; no discovery/topology promotion |
| Derived interfaces | Attempt-scoped required/optional dependencies; exact unique normalized-name join; ambiguous enrichment withheld; separate row source references |
| XR model refinement | Qualified XR inventory observation; conservative chassis-record policy; banner identity preserved; conflicts remain partial |
| Relationship projection | Accepted snapshot evidence; unique collection-address and exact-port matching; incoming/outgoing endpoint conflicts withheld; one-sided/reciprocal evidence with separate capture attribution |
| SSH | Optional AsyncSSH; mandatory known-host verification; ambient SSH configuration, agent, and key discovery disabled |
| Terminal | Incremental UTF-8, common ANSI/backspace/carriage-return handling, exact learned prompt plus quiet period, split pager handling |
| Limits | Connect, idle, command and device deadlines; output and pager limits; bounded retries |
| Evidence | Byte-first capture; per-command durable writes, immutable attempt paths, content-derived device identity, frozen manifest and verification |
| Finalization recovery | Immutable staged report and seal intent; exact terminal SQLite projection checked before writer access; missing publication steps complete without recollection; conflicting bytes are refused |
| Outcomes | `complete`, `partial`, `unsupported`, `failed`, and `cancelled` remain distinct; failure is not an empty table |
| Inspector | Fully offline HTML; local IPv4 address/VRF/reference tables with exact source lines; relationships and decision details; cross-device source navigation; search, status filters, interface/hardware/switchport/VLAN/route/VRF tables, raw/decoded/hex views, hashes, facts, neighbors and event history |
| Saved explanation | Read-only manifest/report/capture verification and projection of recorded stages/derivations; no network or parser rerun |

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
| Local IPv4 interface observations | `show ip interface` |
| CDP | `show cdp neighbors detail` |
| Hardware inventory | `show inventory` |
| Switchports | `show interface switchport` |
| VLANs | `show vlan brief` → `show vlan-switch brief` |
| VRF inventory | `show vrf detail` → `show ip vrf detail` |
| Default IPv4 RIB | `show ip route` |
| Named IPv4 RIB (opt-in) | One exact `show ip route vrf <validated observed name>` per admitted VRF; no syntax fallback |

Only an **unsupported-syntax** result permits the next command alternative. Authorization denial, timeout, disconnection, cancellation, or truncation does not. A failed or desynchronized shell stops further commands on that session.

Session preparation has its own exact allowlist and evidence record. A framed, empty response accepts IOS XE paging setup. IOS XR requires one bounded timestamp line, with only blank lines around it; the timestamp is an observed device label, not a verified clock. Empty, repeated, malformed or timestamp-plus-message bodies do not establish XR setup success. Unsupported syntax, authorization denial, or an unexpected response body makes the device partial while allowing collection through the bounded pager handler. A timeout, disconnect, output/page limit, cancellation, or desynchronized shell stops later commands. The pager and byte limits remain active even after successful setup. Terminal-width changes, automatic enable-mode entry, context switching, and persistent configuration changes are outside this release.

### IOS XR 7.x collection scope

An accepted XR 7.x signature selects these exact commands. Conflicting same-family release banners remain ambiguous; identical repeated banners do not add another identity.

| Feature | Exact command | Interpretation |
|---|---|---|
| Identity | `show version` | Positive XR signature and explicit 7.x version policy |
| Session preparation | `terminal length 0` | One supported timestamp acknowledgement |
| LLDP | `show lldp neighbors detail` | XR record grammar; discovery only from the supported management-address section |
| CDP | `show cdp neighbors detail` | XR record grammar; discovery only from the supported entry-address section |
| Interfaces | `show interface` | Singular literal; XR parser; raw interface names and a declared state/counter subset |
| Hardware inventory | `show inventory all` | Non-admin literal; shared component parser after a leading timestamp adapter |

This profile contains **four observations plus identity**. It has no XR route, VRF, ARP, MAC, VLAN or switchport observation. If global `collect_vrf_routes` is enabled, an XR device records `platform_not_supported`, becomes partial, collects its supported observations, and generates **zero route commands**. The planner prerequisite is identity, not a nonexistent XR VRF inventory stage. No admin or enable command is sent.

An optional leading timestamp is retained separately with its original line position. A repeated or late timestamp remains visible as a parsing problem. Interface names are preserved; a CDP type/space/path spelling may be joined without applying an IOS XE type alias. Missing values stay unknown. Counter conflicts, incomplete rows and duplicate interfaces are visible in the inspector. The non-admin inventory choice does not claim Cisco Coverage Checker-compatible serial normalization. Read [REA-IOS-XR.md](docs/REA-IOS-XR.md) for source observations, original policies and exclusions.

IOS and NX-OS have basic identity recognition only. **They do not have collection profiles.** ACI, FTD, controller APIs, Telnet, credential rotation, IPv6 routing and a complete VRF model, complete topology/graph analysis, and broad vendor support are future work. `python -m atlas_collector capabilities` prints the exact boundary.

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

On a restart, invoke the same command and output directory with the identical configuration and package files. A changed parser, profile, code file or package asset requires a new output directory. Existing snapshots remain readable with `verify`, `inspect` and `explain`. A new 0.12.0 collection needs a new output directory because earlier releases have different package hashes or lack the required identity. Expired attempts are eligible for bounded retry. A cancelled snapshot is terminal; use a new output directory for a new run. Run one collector process per output directory. The queue's claim transactions are independently tested across multiple database connections, but the entire application is not a distributed service.

### Recover interrupted publication

Use the same collection command and output directory. If a valid `seal-intent.json` exists, the collector verifies the staged report, intended manifest, run identity, artifact bytes and the exact terminal SQLite projection before opening its writer. It then completes missing publication steps. Existing matching bytes remain unchanged; conflicting bytes cause refusal. This does not rerun device commands.

A completed seal with a subsequently missing manifest is refused. A legacy orphan `report.json` without a seal intent is also refused. A stage alone is not recovery authority. This is an unsigned local protocol for one collector process per output directory. Read the [finalization guide](docs/finalization-recovery-v0.9.0.md) for the five boundaries, bounded inputs and failure matrix.

**Exit codes:** `0` = complete/valid; `2` = completed with partial/unsupported/failed device coverage or cancellation; `1` = input/operational error or integrity failure; `130` = terminal interrupt outside managed collection handling.

## Evidence output

Each run writes:

- `run.json`: snapshot identity, configuration digest, package-file hashes and their combined resume binding.
- `state.sqlite3`: queue, attempts, origins, retained neighbor observations, and event history.
- `artifacts/<snapshot>/<address-hash>/<attempt-token>/`: per-command raw `.bin` files, command metadata, and the accepted device document.
- `manifest.json`: file hashes, byte counts, snapshot outcome, and evidence mode.
- `report.json`: accepted device results and run history; hashed by the manifest.
- `finalization/report-<sha256>.json`: immutable staged report used by the finalization protocol.
- `seal-intent.json`: exact staged-report identity and intended manifest, recorded before publication.
- `seal-complete.json`: completion receipt binding the intent, manifest and report identities.
- `index.html`: bounded offline inspection view of the report.

Raw data means **SSH application channel bytes after decryption**, including echo, pager, and prompt bytes. It is not a packet capture. The decoded view is a separate interpretation. Command errors and partial captures are retained. Interrupted/stale attempts can remain in the artifact store for inspection but do not become accepted device results.

The manifest detects changes relative to its recorded hashes. It is **not digitally signed** and cannot prove authenticity if an attacker can replace both evidence and manifest. The SQLite database and generated HTML are not themselves covered as immutable source evidence. The implementation fingerprint is a compatibility guard; it does not attest Python, third-party dependencies, loaded code objects or the device. Live captures may contain operational network data and stay under the selected output directory; they are ignored by Git.

## Validation and evidence

The current qualification and source-review records are [VALIDATION-0.12.0](docs/VALIDATION-0.12.0.md) and [REVIEW-0.12.0](docs/REVIEW-0.12.0.md). They distinguish original-engine tests from static reconstruction, preserve initial failures and repairs, and state the remaining evidence limits.

```bash
python -m unittest discover -s tests -v
python tools/check_repository.py
```

**Current v0.12 validation:** 874 methods passed locally with zero skips and all ten SSH methods enabled. [All six hosted Ubuntu/Windows jobs](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48818670726) passed at [`bd03c6eb36d6`](https://github.com/tanveerahamed81/atlas-collection-engine/commit/bd03c6eb36d69c58042d25a6f9ab73e3fbbec436) on Python 3.11, 3.12 and 3.13. Ubuntu passed all 874 methods; Windows passed 873 with the one documented POSIX rename-semantics skip. Each job passed all ten SSH methods and the clean 188-file publication guard. The inspected wheel retains all 38 frozen package files; its build-time README snapshot is separately identified. The two published examples preserve the generated bytes plus one explicitly recorded terminal LF. See [the exact validation, log identities and limits](docs/VALIDATION-0.12.0.md).

**Previous v0.11 validation:** 859 tests passed locally with zero skips and all ten SSH methods enabled. [All six hosted Ubuntu/Windows jobs](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48786664806) passed at `083286727b15` on Python 3.11, 3.12 and 3.13. Ubuntu passed all 859 methods; Windows passed 858 with one documented POSIX rename-semantics skip. Each job passed all ten SSH methods and the clean 174-file publication guard. The wheel contains all 38 frozen package files and its isolated installation passed the authored demo and verification. Independent reviews closed the source findings and the reproduced address-ambiguity defect. See [the exact validation and limits](docs/VALIDATION-0.11.0.md).

**Previous v0.10 validation:** 805 tests passed locally with zero skips and SSH dependencies enabled, including 42 new projection and delivery methods. [All six hosted Ubuntu/Windows jobs](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48710913036) passed at `dc6788494a5c` on Python 3.11, 3.12 and 3.13. Ubuntu passed all 805 methods; Windows passed 804 with one documented POSIX-only skip. Every job executed all ten SSH methods and the clean 159-file publication guard. A separate reviewer passed 24 model probes and a saved-snapshot legacy probe. Both generated scenarios verify successfully: the model adds no device commands and retains four protocol observations as one reciprocal endpoint pair. See [docs/VALIDATION-0.10.0.md](docs/VALIDATION-0.10.0.md) for exact identities, preserved failures and the narrow XR test-harness correction. Without AsyncSSH, SSH-dependent tests are explicitly skipped; install `.[ssh]` to run them. Historical hosted results remain in [docs/VALIDATION-0.9.0.md](docs/VALIDATION-0.9.0.md).

The XR validation includes a complete profile over a trusted loopback SSH emulator, a mixed XE/XR snapshot, scoped neighbor expansion, command-attribution failures, setup rejection, unsupported VRF planning, resume identity and the offline inspector. These are synthetic/emulator tests, not hardware qualification. Earlier hosted results remain in [docs/VALIDATION-0.6.0.md](docs/VALIDATION-0.6.0.md).

The v0.10 REA work adds a historical callable artifact-application boundary and concrete indexed neighbor-resolution SQL. It distinguishes handler resolution from durable application, device serial cardinality from endpoint uniqueness, and link derivation from graph-query output. The missing historical accessor/registration and indexed relationship callers remain explicit. Start at [docs/REA-DEEP-RECONSTRUCTION-0.10.0.md](docs/REA-DEEP-RECONSTRUCTION-0.10.0.md) and [docs/REVIEW-0.10.0.md](docs/REVIEW-0.10.0.md). Syntax coverage does not establish semantic certainty or device compatibility. Full analysis outputs stay outside this repository because they can embed recovered source. Earlier analyses remain linked in the roadmap.

The recovered archive and index establish the selected source bytes. Original carrier and source-map bytes were absent from this archive, so their index-declared provenance was not independently rederived. These analyses do not establish a complete 8.2.6 appliance audit or proprietary-engine equivalence. Prior passes remain in [docs/REA-INTERFACES-CDP.md](docs/REA-INTERFACES-CDP.md) and [docs/REA-BEHAVIOR-CONTRACT.md](docs/REA-BEHAVIOR-CONTRACT.md).

### Route and VRF interpretation

Default route observations belong to the literal `show ip route` command, `address_family: "ipv4"`, `routing_table: "default"`, and `vrf: null`. Each row retains its prefix, original prefix token, prefix length, mask source, protocol/code/detail, candidate-default marker, source span and observed next hops. Each hop keeps its own address, interface, distance, metric, age text, optional next-hop VRF, raw lines and source span. Values never carry from one hop to another. A supported local `/32` remains an observation. A gateway summary stays separate metadata and does not create a route.

Any routing-table, VRF or address-family heading fences the remaining output of this fixed default-table command, including a heading named `default`. Unreadable control or overlong lines also make scope uncertain. Later routes cannot silently inherit default context. Valid earlier rows remain available with a partial result. A slashless prefix requires a supported, non-variable subnet heading with a usable mask; a dotted mask must be contiguous. Unsupported protocols, bad paths, broken continuations and exceeded budgets remain diagnostics. Blank text, headings and gateway text alone never prove an empty RIB. These observations do not establish FIB state, next-hop resolution or packet reachability.

VRF inventory preserves case-sensitive names, optional numeric IDs and route distinguishers, interface observations, and address-family-scoped import/export route targets. Names are opaque inventory values. Only the explicitly enabled planner may admit a name under its separate command-argument policy. Names never become SSH targets or global identity keys. A route distinguisher is not treated as a unique VRF identifier. Unscoped target sections remain `unspecified`; unsupported families fence attribution. Each collection records `state`, `values`, bounded `raw`, `observed_count`, and `complete`. A fully consumed nonempty collection is `observed`. An absent section is `unobserved`; malformed, conflicting or over-budget sections are `unknown`, with `values: null`. `explicit_none` is reserved and is not emitted because the selected evidence did not establish an exact absence grammar.

Named route rows use `routing_table: "vrf"`, the exact case-preserved `vrf`, and the exact issued command. A VRF literally named `default` stays distinct from the default table. `context_provenance.basis` is `planned_command`. Headerless output can carry that trusted command context. One exact `Routing Table: <name>` heading before any route, prefix, path or gateway data may agree with it; the heading is recorded separately and never selects a namespace. Mismatched, duplicate, late, malformed, unreadable or overlong headings fence later rows. Otherwise unclassified text fences named output. Recognized legend, gateway, subnet, route and path forms retain their bounded diagnostic behavior. Existing default-row schemas remain unchanged.

Duplicate prefix and next-hop groups retain all observations. Once a retained identity group conflicts, every earlier and later member is flagged regardless of order. The inspector shows these flags independently of parsing completeness, including a row-level warning when a conflicting path is outside its eight-path preview. Equal repetitions remain duplicates without a contradiction. The [v0.12 conflict contract](docs/route-conflicts-v0.12.0.md) defines the exact grouping fields and finite checks.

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
- [Deeper identity, execution and publication reconstruction](docs/REA-DEEP-RECONSTRUCTION-0.8.0.md)
- [Source coverage, route application and replay boundaries](docs/REA-DEEP-RECONSTRUCTION-0.12.0.md)
- [L3 address meaning and completion scheduling](docs/REA-DEEP-RECONSTRUCTION-0.11.0.md)
- [Executable local IPv4 observation contract](docs/local-ipv4-observations-v0.11.0.md)
- [Artifact application and relationship reconstruction](docs/REA-DEEP-RECONSTRUCTION-0.10.0.md)
- [Executable relationship policy and walkthrough](docs/relationship-projection-v0.10.0.md)
- [Preceding storage, ingestion and validation reconstruction](docs/REA-DEEP-RECONSTRUCTION-0.9.0.md)
- [Finalization recovery and failure matrix](docs/finalization-recovery-v0.9.0.md)
- [Current validation](docs/VALIDATION-0.12.0.md) and [independent review](docs/REVIEW-0.12.0.md)
- [Named-VRF command binding and REA evidence](docs/REA-NAMED-VRF-ROUTES.md)
- [Default-route and VRF evidence contracts](docs/REA-ROUTES-VRFS.md)
- [Switchport and VLAN evidence contracts](docs/REA-SWITCHPORT-VLANS.md)
- [Session preparation and inventory evidence](docs/REA-SESSION-INVENTORY.md)
- [Interface and CDP evidence contracts](docs/REA-INTERFACES-CDP.md)
- [Qualification roadmap](docs/ROADMAP.md)
