# Architecture and lifecycle

Atlas Collection Engine 0.11.0 implements a working collection path: permitted address → trusted session → device identification → session preparation → command plan → captured evidence → parsed observations → attributed derived models → neighbor candidates → saved snapshot. The offline demo uses this path with synthetic device responses. Live mode substitutes an SSH transport. A read-only explanation projects the saved execution after manifest/report/capture verification.

The implemented collection profiles cover a small Cisco IOS XE subset and a separate IOS XR 7.x subset. This is an engineering preview. IOS and NX-OS recognition does not enable collection for those families. The exact operator commands and installation requirements are in the [README](../README.md).

## 1. Understand the main objects

| Object | Meaning in this application |
|---|---|
| Snapshot | One collection run with an identity, configuration digest, package-file identity, mode and outcome. One output directory belongs to one snapshot. |
| Task | Work for one canonical IP address in that snapshot. It records discovery depth, attempts and state. |
| Lease | Temporary permission for a worker to process a task. A random token identifies the current owner. |
| Command attempt | One issued command and its result, raw channel bytes, decoded text, byte count and hash. A fallback creates another command attempt. |
| Device artifact | An immutable document describing one collection attempt. The queue accepts it only while its lease is valid. |
| Attributed observation | A parsed input bound to its accepted command alternative, snapshot, address, device attempt and lease namespace. It carries its evidence state and bounded row-source references. |
| Derived model | An independent post-collection result with explicit required/optional dependencies, selected fields, diagnostics and source references. Applicable partial or blocked results make device coverage partial. |
| Neighbor candidate | An explicit LLDP management or CDP entry/management address, with the source address, protocol and command recorded. It must pass scope and work limits. |
| Manifest | An inventory of saved artifact files and the report, with hashes and sizes. It detects changes relative to those recorded values. |

Task identity currently uses the IP address. It is not a physical chassis identity. Two management addresses can therefore refer to the same physical device and still produce two tasks. Virtual contexts and serial-number correlation are not implemented. See [state.py](../atlas_collector/state.py) and [contracts.py](../atlas_collector/contracts.py).

## 2. Follow the collection flow

```mermaid
flowchart TD
    A["Configuration and seeds"] --> B["Scope and durable queue"]
    B --> C["Claim task and open session"]
    C --> D{"Qualified identity?"}
    D -->|Yes| P["Prepare qualified terminal session"]
    P --> E["Run ordered command plan"]
    D -->|No| F["Record unsupported outcome"]
    E --> M["Close session and derive attributed models"]
    M --> G["Save command and device evidence"]
    F --> G
    G --> H{"Current lease still owns task?"}
    H -->|Yes| I["Commit result and neighbor candidates"]
    H -->|No| J["Keep unaccepted attempt evidence"]
    I --> B
    B -->|"No queued or leased work"| K["Build report and seal manifest"]
    K --> L["Write offline inspector"]
```

### Step 1 — Validate the requested work

The configuration supplies seed IP addresses, allowed networks, exclusions and limits. Exclusions take precedence. Addresses are canonicalized, including IPv4-mapped IPv6 forms, so alternate spellings do not bypass deduplication or exclusions. There is no implicit DNS lookup or subnet sweep.

`plan` validates these settings without opening a connection. `collect` additionally requires `--live`, a username, an existing known-hosts file, and a password environment variable or explicit key files. File paths in the JSON are resolved relative to the configuration file. See [config.py](../atlas_collector/config.py), [scope.py](../atlas_collector/scope.py), and [cli.py](../atlas_collector/cli.py).

### Step 2 — Claim one durable task

SQLite stores the queue, events and neighbor origins. A `BEGIN IMMEDIATE` transaction selects a ready task, increments its attempt number, and assigns a lease token and expiry. The transaction ends before network work starts. Several workers can run, but each interactive shell executes one command at a time.

The current process renews each active lease at one third of its configured duration. Expired work can be reclaimed until the attempt limit is reached. A previous worker cannot publish with its old token. This is retryable execution with fenced acceptance; it does not guarantee that a device command runs exactly once. See [state.py](../atlas_collector/state.py) and [engine.py](../atlas_collector/engine.py).

### Step 3 — Open the session and identify the device

The scope check runs again immediately before opening the session. Live SSH uses AsyncSSH with mandatory known-host verification. Ambient SSH configuration, agent use and automatic key discovery are disabled. Unknown or changed host keys are not accepted automatically. One configured credential set is used; credential rotation and automatic enable-mode entry are absent.

The terminal reader learns a prompt, then the engine sends `show version`. A positive family signature supplies a candidate identity. Conflicting family signatures produce an ambiguous result. An unrecognized or unqualified result stops feature collection.

Only IOS XE with the accepted 16.x/17.x syntax or IOS XR with the accepted 7.x syntax proceeds. Conflicting banners from the same family also stop identification. These restrictions are conservative implementation policies, not proof that every model or release is compatible. See [transport.py](../atlas_collector/transport.py), [terminal.py](../atlas_collector/terminal.py), and [profiles.py](../atlas_collector/profiles.py).

### Step 4 — Execute the supported plan

Both the observation plan and the session-preparation allowlist are validated before session settings are sent. IOS XE preparation consists of the exact `terminal length 0` command. It has a distinct `phase: "session_preparation"` record, raw evidence, an `applied` flag, and a continuation decision. It creates no parsed device facts.

A framed empty response accepts IOS XE setup. IOS XR uses the same exact command with a separate single-timestamp acknowledgement rule. The timestamp is retained as an unverified device label; empty, repeated or mixed-message XR responses remain unconfirmed. Unsupported, denied, or otherwise unconfirmed responses keep the bounded pager path and make the outcome partial. An unsafe terminal outcome invalidates the session and skips subsequent observations. Success does not disable pager, byte, or time limits. Source dispatch, optional task metadata, and timeout propagation are documented in [REA-SESSION-INVENTORY.md](REA-SESSION-INVENTORY.md).

The observation plan contains ten feature collectors after identification and preparation:

| Feature | Commands in order | Result treatment |
|---|---|---|
| ARP | `show ip arp` | Parse recognized address/MAC/interface rows; preserve incomplete and unparsed observations. |
| MAC | `show mac-address`, then `show mac address-table` | Try the second command only when the first reports unsupported syntax. |
| LLDP | `show lldp neighbors detail` | Parse the supported neighbor record form and management address fields. |
| Interfaces | `show interfaces` | Preserve explicit state and selected observed facts; no admin-up or output-drop-unit inference. |
| CDP | `show cdp neighbors detail` | Require a complete neighbor record and preserve address roles; share the address queue with LLDP. |
| Inventory | `show inventory` | Preserve complete component observations, unknown values and source spans; diagnose incomplete or conflicting records. |
| Switchports | `show interface switchport` | Keep operational mode, encapsulation provenance and separate VLAN fields; reject incomplete allowed lists. |
| VLANs | `show vlan brief`, then `show vlan-switch brief` | Unsupported syntax alone permits fallback; normalize ID/name/status without claiming port membership. |
| VRF inventory | `show vrf detail`, then `show ip vrf detail` | Unsupported syntax alone permits fallback; preserve VRF/AF boundaries and missing versus unknown collections. |
| Default IPv4 routes | `show ip route` | Preserve prefix/protocol/path observations in explicit default context; unexpected context headers fence later rows. |

The planner checks duplicate keys, missing dependencies, cycles and unsafe command text. Its current common prerequisite is the identity result. The fixed base plan is extended only by the explicitly enabled named-VRF planner, after an accepted inventory observation. It does not implement the reference engine's full dependency catalog or shared distributed cache.

A timeout, lost connection, output limit, cancellation or desynchronized shell prevents further commands on that session. An authorization denial does not trigger syntax fallback. Unknown parser output remains `parse_unknown`; partial parsing retains rows and marks the device partial. A recognized empty table remains distinct from collection failure. See [profiles.py](../atlas_collector/profiles.py), [parsers.py](../atlas_collector/parsers.py), and [engine.py](../atlas_collector/engine.py).

### Step 5 — Preserve the received evidence

The terminal reader retains application channel bytes separately from rendered text. It decodes UTF-8 incrementally and handles the qualified control characters and pager patterns. Completion requires the learned prompt and a quiet interval. A prompt is still a heuristic boundary: output that convincingly impersonates the prompt can remain ambiguous.

The captured bytes include command echo, pager and prompt data where received. They are bytes after SSH decryption, not encrypted packets. Output limits bound retained bytes; a limited capture is explicitly incomplete. Connect, idle, command and device deadlines bound execution. See [terminal.py](../atlas_collector/terminal.py) and [config.py](../atlas_collector/config.py).

## 3. Why write order matters

A completed command is persisted before its parser result can contribute to an accepted device artifact. The order in [evidence.py](../atlas_collector/evidence.py), [engine.py](../atlas_collector/engine.py), and [state.py](../atlas_collector/state.py) is:

1. Write the command's raw `.bin` file and flush it.
2. Write its metadata, including SHA-256, length, outcome and attempt identity.
3. After collection and transport cleanup, derive the bounded interface/identity models, then write the immutable device document. Its filename includes the document hash. Model failure states remain explicit; no extra commands are sent.
4. Begin a SQLite transaction. Check that the snapshot is still running, the task is leased, the token matches, and the lease has not expired.
5. In that same transaction, accept the device artifact, retain its neighbor observations, and enqueue permitted new candidates. A failure rolls back these database changes together.
6. Continue collection until no queued or leased work remains. Compute the snapshot outcome.
7. Read accepted artifacts and verify their document identities and raw hashes. Build the exact report and intended manifest. Write an immutable content-addressed staged report, then `seal-intent.json`.
8. Publish `report.json`, then `manifest.json`, then `seal-complete.json`, accepting only identical incumbent bytes. Generate `index.html` from the report afterward.

The filesystem and SQLite are separate durability boundaries. There is no distributed transaction between them. Writing the artifact first means a crash can leave an unaccepted artifact, but a successful queue commit does not intentionally point to an artifact that has not yet been written.

| Interruption point | Expected recovery behavior |
|---|---|
| Before a device document is accepted | Existing command files can remain. The lease expires and a bounded new attempt may run. |
| After the device document is written, before queue acceptance | The document remains unaccepted. A stale attempt cannot replace the current result. |
| After queue acceptance, before report/manifest creation | The accepted result and neighbor insertions remain in SQLite. A restart resumes pending work or rebuilds the final presentation. |
| After staged report, before intent | The stage alone grants no recovery authority. Ordinary terminal finalization may proceed only if it produces matching staged bytes. |
| After intent, before report/manifest/completion | Read-only preflight verifies the full intent and exact terminal accepted-state projection. Missing publication steps complete without another device command. |
| Legacy orphan report without intent, or completed seal with deleted manifest | Resume refuses. It does not invent recovery authority or silently recreate a deleted completed manifest. |
| During cancellation | The snapshot becomes cancelled and active ownership is cleared. Captured evidence may remain; late results cannot become accepted success. |

Writes flush file contents. On POSIX, the implementation also flushes the containing directory. The non-replacement path refuses an unsafe fallback when a POSIX filesystem cannot provide exclusive hard-link publication. Windows behavior still requires its own qualification; this is not a claim of crash durability on every filesystem.

The manifest covers artifact files, `report.json`, and the schema-2 `run.json` identity record. It does not cover the database or generated HTML as immutable source evidence. It is not signed. An attacker who can replace both evidence and manifest can replace the recorded hashes too.

## 4. How recursive discovery terminates

Parsed LLDP management fields and explicit CDP entry/management sections feed the expansion path. Each protocol retains its own origin; they share the canonical address queue identity. ARP observations, route next hops and VRF names do not start connections. A candidate retains its source address, protocol and command key. Scope, maximum device count and maximum depth apply before admission.

An existing address is not collected again merely because another neighbor reports it. If a shorter path is discovered, its stored depth is reduced. An in-flight completion uses that current depth. For a completed device, retained accepted neighbor observations are re-expanded at the better depth without opening another session. Depth only improves, so cycles do not continually increase work. The device budget still applies; this is bounded exploration, not a claim that every reachable device is discovered. See [state.py](../atlas_collector/state.py) and the depth regressions in [test_core_adversarial.py](../tests/test_core_adversarial.py).

## 5. Trace one offline demo

Run:

```bash
python -m atlas_collector demo --output runs/demo-v0100
```

The fixtures are authored examples in [demo.py](../atlas_collector/demo.py). Replay uses the same terminal reader as live SSH, including echo and prompt handling. No device socket opens. The following is the logical journey; concurrent events can interleave.

| Stage | What happens | What to inspect |
|---|---|---|
| Seed admission | `192.0.2.1` and `192.0.2.3` enter the allowed scope at depth 0. | Queue events and origins. |
| Identification | `.1` supplies a synthetic IOS XE 17.09.04a banner. | Identity command, decoded text, raw bytes and fingerprint. |
| Session preparation | `.1` receives `terminal length 0`; the framed empty reply accepts setup. | Separate preparation phase, raw bytes, `applied` and continuation. |
| Feature collection | `.1` returns two ARP rows. Its first MAC command reports unsupported syntax; the alternative returns two rows. | Both MAC attempts, their separate hashes and final parsed rows. |
| Expansion | `.1` reports `.2` through both LLDP and CDP. `.2` enters at depth 1 and receives one session. | Both origins from source `.1`: protocols `lldp` and `cdp`, with their command keys. |
| Cycle handling | `.2` reports `.1`. The queue records the repeated observation and keeps the existing seed task. | `candidate_duplicate` event; one collection attempt per successful demo device. |
| Unknown device | `.3` supplies a deliberately unsupported banner. It receives no feature commands. | `unsupported` outcome and identification evidence. |
| Publication | Two devices complete and one is unsupported. The snapshot is `partial`; CLI exit code is 2. | Snapshot counters, manifest and offline inspector. |

A partial demo result is intentional. It shows that the application does not claim complete coverage when an address cannot be identified.

## 6. How the reconstruction uses REA

The initial reconstruction is recorded in [REA-BEHAVIOR-CONTRACT.md](REA-BEHAVIOR-CONTRACT.md), [rea-run-receipts.json](rea-run-receipts.json), and [source-id-map.json](source-id-map.json). The 0.2.0 interface/CDP extension is recorded in [REA-INTERFACES-CDP.md](REA-INTERFACES-CDP.md); 0.3.0 preparation/inventory is in [REA-SESSION-INVENTORY.md](REA-SESSION-INVENTORY.md). The 0.4.0 switchport/VLAN evidence is in [REA-SWITCHPORT-VLANS.md](REA-SWITCHPORT-VLANS.md) and its linked receipts. These records link implementation labels to source anchors, paths, hashes, coverage limits and deliberate design choices.

| Retained source observation | Choice in this independent engine |
|---|---|
| A larger ordered identification probe catalog exists. | One evidence-backed bootstrap probe; unsupported devices stop explicitly. |
| CLI work and dependencies are sequential. | Sequential shell commands and a small validated dependency plan. |
| Ordered command alternatives exist. | Fallback is restricted to explicit unsupported syntax. |
| The inspected collector accumulates decoded buffers. | Preserve bounded raw channel bytes separately from decoded text. |
| Scope filtering, recursive candidates and attempt-aware redelivery exist. | Explicit scope plus atomic SQLite claims, lease tokens and minimum-depth relaxation. |
| Nonfatal defaults and completion barriers can obscure failure distinctions. | Preserve partial/unknown results and distinguish accepted artifacts from final presentation. |

The original 0.1.0 report names an `ipf-discovery_8.2.0+329_amd64` carrier; its three analyses examined 15 selected recovered files. The 0.3.0 extension ran three fresh analyses over 13 distinct selected source files, including an expanded inventory dependency pass. The 0.4.0 and 0.5.0 receipts separately identify their selected source scope. Semantic status remains unknown, and original carrier/map bytes were absent from the recovery archive. None of these counts establishes a full 8.2.6 appliance audit. Recovered proprietary source and full private REA records are not part of this repository.

## 7. Operational boundary

Use one collector process per output directory. Atomic claims were tested across independent database connections, but the whole application is not a distributed service. Resume binds configuration, mode and the SHA-256 identity of package files. A new parser, changed profile, code change or package asset invalidates resume before collection. Active-run continuity is rechecked at connection, parsing, result acceptance and publication boundaries. A detected source or metadata change cancels the active snapshot and prevents a new report/manifest; captured bytes and any unaccepted attempt artifact remain on disk. These checks do not attest in-memory code modifications or transient disk changes reverted between checks. This guard is intentionally conservative; it identifies package bytes, not the Python runtime, installed dependencies or executing code objects. A legacy snapshot without this identity remains readable, but collection requires a new output directory.

Only the implemented output forms are parsed. There is no complete VRF model, controller API client, credential rotation, virtual-context scheduler, chassis deduplication, complete topology graph, packet-path engine, or Windows executable bundle. There is no global disk quota, encrypted evidence store, or production-scale performance qualification. The inspector limits inline raw/text content; retained original files remain available when that display budget is exceeded.

Read [VALIDATION-0.7.0.md](VALIDATION-0.7.0.md) for the current executed checks and [ROADMAP.md](ROADMAP.md) for qualification gates.

## 0.2.0 interface and CDP extension

See [REA-INTERFACES-CDP.md](REA-INTERFACES-CDP.md) for the two additional static REA passes, exact source anchors and unknowns. Interface records preserve explicit states and observed fields. Missing counters stay absent; drop units stay unknown. CDP accepts complete neighbor records and keeps management and entry address roles separate. Incomplete siblings create partial parsing diagnostics. The offline inspector encodes integers beyond JavaScript's safe range as decimal strings without changing the complete JSON report.

## 0.3.0 session preparation and inventory extension

[REA-SESSION-INVENTORY.md](REA-SESSION-INVENTORY.md) records fresh selected-source analyses and the directly checked initialization/command/parser contracts. The exact session command stays separate from the show-command DAG. Framing success and preparation acceptance are separate states. Hardware inventory uses an independently written record parser with explicit unknown values and bounded diagnostics. The source parser's false-empty guard and subinterface-based deduplication are deliberately not reproduced. No inventory-derived chassis merging or health/availability inference is added.

## 0.4.0 switchport and VLAN extension

[REA-SWITCHPORT-VLANS.md](REA-SWITCHPORT-VLANS.md) defines two more independent observations. The original Layer 2 task requires interface data and treats switchport data as optional before joining them; Atlas retains the command outputs separately and does not claim to implement that complete join. Both new observation commands therefore require qualified identity, and neither creates a discovery candidate.

The switchport parser records encapsulation provenance, unknown values, source spans and conflicts. It retains `all` symbolically and materializes only bounded explicit VLAN lists. Truncation, malformed ranges and contradictory observations remain visible. The VLAN parser uses observed column positions, adjacent continuation rules and explicit table barriers. It exposes names and status, not port membership. Both return the common parsed envelope, so the existing engine handles successful, partial and unknown parses through the same raw-evidence and fenced-acceptance boundaries.

The offline inspector renders these observations as tables. Each table links to its source command, and each row carries decoded-body line references. Incomplete lists and unknown fields remain visible. The original parsed JSON, diagnostics, command bytes and hashes are available in the same view.

## 0.5.0 default-route and VRF inventory extension

[REA-ROUTES-VRFS.md](REA-ROUTES-VRFS.md) records the exact default and named-VRF command construction, loader dependencies, IOS route parsing, VRF parsing, helper scope and deliberate reconstruction choices. In 0.5.0, Atlas collected VRF inventory and the literal default IPv4 route command as independent observations after identity. Inventory names did not generate commands in that release. Next hops never become discovery candidates.

The route parser makes its default/IPv4 context explicit. It preserves one-to-many next hops with separate distance, metric, interface, optional next-hop VRF, age and line evidence. Prefixes require an explicit or supported inherited mask; a variable-mask heading cannot silently provide a mask. Unexpected context headings and unreadable lines fence later records. Gateway summaries are metadata, and valid local routes remain observations. No packet-path, FIB, all-VRF or next-hop-resolution claim follows.

The VRF parser retains opaque names and optional ID/RD fields. Interface and route-target collections distinguish observed nonempty lists, absent sections and unknown/incomplete sections. Import/export targets stay under their observed IPv4, IPv6 or explicitly unspecified family. Unknown or malformed hierarchy boundaries prevent later nested text from inheriting a valid context. Duplicate names and conflicting fields remain visible; RD equality does not merge rows.

The inspector has source-linked route and VRF tables. Per-hop values stay together. It displays at most eight paths per route and labels omitted paths; the full report retains parser output. Each observation table filters its displayed values and labels any row-preview truncation. It never presents the filtered preview as an exhaustive routing or VRF database.

## 0.6.0 named-VRF command binding

The live default remains disabled. When `collect_vrf_routes` is true, the completed VRF inventory stage calls a bounded planner. Only successful, recognized, nonempty, fully consumed inventory with valid attempt provenance permits command selection. Partial/unknown inventory, omitted internal records, duplicate or casefold-colliding names, unsafe arguments, conflicts and exceeded budgets remain explicit decisions. A successful default RIB is not a prerequisite for named routes; identity and successful inventory are prerequisites.

Each generated `CommandSpec` contains one exact named command, a frozen `RouteContext`, a frozen `InventorySource`, and an opaque ordinal key. The same existing execution loop handles its deadline, cancellation, session validity and evidence. The default route command remains in the fixed base plan; generated named commands run afterward. The planner is a separate non-executing stage record. No name-derived paths or wildcard commands are emitted. The maximum selected count applies per device attempt; retries retain distinct lease and attempt evidence.

The parser receives context as a typed argument. It can accept one matching pre-data heading, or headerless named output bound to the exact issued command. Output never chooses the VRF. Mismatched or ambiguous context causes a sticky fence. A next-hop VRF remains a path attribute, not the route namespace. Returned command mismatches at identity, preparation or collection preserve bytes before refusing facts and invalidating the session.

Named capture metadata is assembled once in the existing byte-first immutable write path. It includes both command context and inventory capture/row provenance. Accepted rows retain the same binding. Interrupted or unaccepted captures remain available without becoming accepted facts. Resume identity covers the new configuration and package bytes.

The inspector separates each named RIB from the default table, verifies displayed context against its command, shows planning decisions, and resolves inventory navigation by command, ordinal, path, hash, snapshot, address and device attempt. It limits every planning-list copy to 100 visible decisions, with counts and a full-report notice. Existing 100-row table and 32 MiB total preview bounds remain active. These are inspection limits; source evidence is retained separately.

See [REA-NAMED-VRF-ROUTES.md](REA-NAMED-VRF-ROUTES.md) for selected source identities, official CLI-format corroboration and semantic limits.


## 0.7.0 IOS XR profile and observation display

The XR plan has four observations: `show lldp neighbors detail`, `show cdp neighbors detail`, `show interface`, and `show inventory all`. Identity uses `show version`. Each XR parser identifier is bound to its exact command alternative tuple. This prevents a profile edit from silently applying an XR parser to another command. The observation DAG still admits only `show` commands; `terminal length 0` stays in the separate session-preparation allowlist.

The two XR neighbor parsers use independent record state, explicit field/address provenance and strict description boundaries. LLDP discovery uses only its supported management-address section; CDP uses only its supported entry-address section. Advertisements remain candidates subject to the existing scope, depth, device and deduplication gates. A description is never an address authority. The interface parser preserves names and selected explicit state/counters. Unknown boundaries fence ownership until a new valid header; conflicts remove a value and lock it against later replacement. Missing fields do not become zeros or administrative-up assertions.

The inventory adapter accepts at most one leading timestamp and leaves its line blank in the shared parser view, preserving original source-line positions. Raw bytes remain independently retained. Repeated, late, control-bearing and oversized lines do not vanish through whitespace stripping. The non-admin inventory literal is a deliberate narrower choice than the reference alternatives.

XR route/VRF support is outside this profile. The planner records platform support separately, requires identity only, and emits no generated commands on XR. Enabling named routes globally produces a visible partial XR result while independent supported observations can proceed. Changing the CLI demo platform changes resume mode even if a configuration could otherwise match.

The inspector now presents interface and hardware observations as tables. Counter conflicts, duplicate interfaces and incomplete supported rows are explicit. Missing administrative state, serials and counters remain unobserved. Counter values are cumulative observations with exact decimal display; no rate, health or redundancy conclusion follows. [REA-IOS-XR.md](REA-IOS-XR.md) records source identities, REA coverage and deliberate policy differences.

## 0.8.0 attributed derivation and saved explanation

After transport cleanup, `models.py` creates an attempt-scoped `ObservationIndex`. It validates the identity capture, command key uniqueness, final alternative and parser binding, snapshot/address/attempt metadata, lease namespace, row counts and decoded source spans. A failed command cannot authorize stale facts. This metadata check is separate from the manifest's raw-byte verification.

The IOS XE interface model has a required base input and an optional switchport input. It joins exact already-normalized names, preserves ambiguous base rows and withholds ambiguous optional enrichment. Every retained row carries separate source references. No input dictionaries are modified. The model records observed, partial, unavailable and invalid dependencies; a recognized empty input is explicitly distinguished from failure.

XR model refinement is a separate post-collection result. It requires qualified XR identity and fully consumed attributed inventory, one supported chassis record and a valid PID. Component names/descriptions, duplicates, malformed provenance, partial output or disagreement with the banner withhold an effective model. The base fingerprint and command plan remain unchanged. Both models issue zero additional commands. Applicable partial/blocked results make the device partial before its immutable artifact is accepted.

`explain` verifies the manifest and report, validates all reported capture references and refuses primary-input changes during verification. It then projects saved command stages and bounded model previews without a device connection or parser rerun. Legacy snapshots retain `not_recorded` for absent models. The explanation's success means verified projection, even when the recorded snapshot status is partial. It does not attest source authenticity, database state or downstream model application.

The offline inspector displays model dependencies, joined rows and XR candidates. Source navigation resolves exact capture metadata; row excerpts follow the declared LF or Python-splitlines convention and identify decoded-body lines rather than byte offsets. It limits copied model lists to 100 entries, source excerpts to 20 lines/20,000 characters and states omissions. The complete saved report retains the model.

The source reasoning and distinct recovered-versus-Atlas policies are in [REA-DEEP-RECONSTRUCTION-0.8.0.md](REA-DEEP-RECONSTRUCTION-0.8.0.md). The report-before-first-manifest refusal described by that release is superseded for valid v0.9 seal intents as described below. Legacy orphan reports without intent remain refused.

## 0.9.0 finalization recovery and deeper source closure

[Finalization recovery](finalization-recovery-v0.9.0.md) adds an immutable staged report, write-ahead intent and completion receipt around report/manifest publication. Resume validates regular bounded files, exact artifact membership and hashes, run/package/configuration identity, and the existing terminal `StateStore` projection before opening the original SQLite writer. Pending WAL contents are inspected through the established isolated-copy validation path. There must be no queued or leased tasks. Unchanged accepted state yields the exact staged bytes; conflicting state or publication is refused.

The intent is recorded before either public report or manifest. Each durable step can be repeated only with identical bytes. Completion does not change command plans, device collection, task acceptance or queue ownership. The receipt and hashes remain unsigned local records. There is no cross-process finalization lock, filesystem/SQLite distributed transaction, or power-loss certification for an arbitrary filesystem.

The [new reconstruction](REA-DEEP-RECONSTRUCTION-0.9.0.md) separately closes selected reference-provider, applied-artifact and validation paths. Reference direct-to-final-path writes and log-and-continue validation are source observations. Atlas's immutable recovery protocol is an independently designed policy, not a recovered proprietary implementation. The real Platform artifact consumer, expected-topic calculation and final model fold remain open source gaps. [Executed validation](VALIDATION-0.9.0.md) and [review repairs](REVIEW-0.9.0.md) define the tested boundary.

## 0.10.0 relationship projection and additional source closure

The [new source reconstruction](REA-DEEP-RECONSTRUCTION-0.10.0.md) adds two distinct evidence classes: retained historical emitted artifact-application excerpts, and newly selected indexed SQL for neighbor assignment and graph projection. The historical scenario's registration, aliases, accessor and broker acknowledgement owner remain unclosed. The indexed queries have no recovered named callers in the searched corpus. These boundaries are not joined into an established deployed pipeline.

Atlas's [original relationship projection](relationship-projection-v0.10.0.md) runs in the shared `EvidenceStore.build_report` path. Both publication and read-only finalization preflight derive the same deterministic result from accepted device records. The projection uses exact unique collection addresses and attributed interface names; it withholds ambiguous inputs, partial parses and endpoints with multiple counterparts. It keeps protocol observations separate and counts distinct endpoint directions. Collection outcomes are unchanged, and no new command, connection or parser invocation occurs.

The report contains complete model decisions and separate neighbor/local-interface/remote-interface references. The inspector's Relationships view renders bounded lists, explicit reasons and cross-device capture buttons. The saved explanation verifies evidence and copies the recorded result. It reports `not_recorded` for older snapshots rather than applying a current model to them. An endpoint pair is observational evidence, not physical-link or forwarding certification. Exact bounds, policy differences, review repairs and validation are recorded in the linked release documents.

## 0.11.0 local IPv4 observations and completion scheduling

The [new source study](REA-DEEP-RECONSTRUCTION-0.11.0.md) traces a distinct IOS/XE IPv4-interface command through parser roles, borrowed/ARP/FHRP enrichment, device/interface/snapshot lookup and normalized address rows. It separately reconstructs post-discovery priorities and settings, creation-time topology history, queue selectors and client-facing snapshot state. The final barrier fold and concrete topology executor remain unresolved.

Atlas adds one reviewed IOS XE command, `show ip interface`. The [original parser/model](local-ipv4-observations-v0.11.0.md) retains explicit numbered-address fields and exact field sources. Missing context remains unknown; tunnel context is separate; unnumbered references are not numbered ownership. All model addresses remain candidates and are excluded from discovery and topology identity. The model is persisted in the accepted device artifact, so explanation and recovery use recorded results. A legacy snapshot is never reparsed to manufacture the new feature.
