# L3 interface addresses, ownership and identity — v0.11.0

## What this reconstruction establishes

The recovered Cisco L3 pipeline obtains IPv4 interface addresses from a **separate `show ip interface` command**. It then enriches those observations with other evidence. The enriched L3 list prepared for persistence can contain parser-observed primary and secondary addresses, borrowed unnumbered references, ARP-derived additions and virtual addresses. Membership in that constructed list therefore has a broader meaning than exclusive ownership by one physical device. [L3ID110-C01, C02, C12, C13, C23](evidence/rea-l3-identity-v0.11.0.json)

This closes an important gap left by [v0.10 relationship reconstruction](reconstruction-relationships-v0.10.0.md). The relationship SQL consults interface-address data, whereas Atlas v0.10 resolves neighbors only against collection addresses. The missing piece was not another equality comparison: it was the provenance and meaning of the address data being compared. The selected source now explains where those addresses originate, how their roles change, how interface records are identified, and how normalized address rows are produced. It does not establish appliance runtime execution, deployed database state or complete device identity. [L3ID110-C16–C23](evidence/rea-l3-identity-v0.11.0.json)

Atlas v0.11 adds a bounded, separately attributed IOS XE IPv4 interface observation and a pure local-address projection. It preserves the distinction between primary/secondary observations and borrowed references, keeps ordinary routing context separate from tunnel context, and leaves absent ordinary context unknown. Neighbor topology continues to use the existing collection-address policy. These are original Atlas decisions, described separately from the recovered behavior below. [L3ID110-C25](evidence/rea-l3-identity-v0.11.0.json)

## Evidence and review scope

The fresh REA analysis selected **18 indexed source files, totaling 202,806 bytes**. Every selected body was rehashed against the restored source index. All 18 parsed without a syntax failure. REA reports complete syntax for all 18, complete examination for 17 and limited examination for one; two sources have unknown semantic coverage. Application coverage remains partial, semantic coverage remains unknown, and 9,103 semantic unknowns remain in the complete parent Evidence. These are coverage limits, not claims that the selected source text could not be read. [Analysis receipt](evidence/rea-l3-identity-v0.11.0.json)

Four further source memberships, totaling 42,843 bytes, reuse existing v0.8, v0.9 and v0.10 parent Evidence. They supply the loader registry and dispatch, the L3 provider lookup, and the already studied relationship SQL. Matching parents were reused; the unchanged producers were not rerun. Canonical module identities were paged before exact module detail was selected. The complete fresh parent is `ev_07215da662508e063056b7a6bcf313ec1a97f631a2a50ecf750a742e608fa981`. The public receipt retains source IDs, source-index ordinals, body hashes, canonical module IDs, line ranges, byte ranges and slice hashes. [Source and view records](evidence/rea-l3-identity-v0.11.0.json)

The recovered bodies came from the restored archive with SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`, matched against the 16,913-entry source index with SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. Source-map and carrier hashes in that index remain inherited metadata: their original bytes are not available for a fresh carrier-to-source verification. No recovered JavaScript or SQL was executed, and no network device was contacted for this source study. [L3ID110-C26](evidence/rea-l3-identity-v0.11.0.json)

## 1. Command and task binding

The wrapper in `commands/cisco/showIpInterface/index.js` selects the IPv4 interface command base for IOS and IOS XE and sends its text to the shared IOS parser. Its optional pipe handling is a separate helper dependency. The wrapper also declares other family branches, but their parser internals are outside this selection. The source has no numeric IOS XE release gate. Atlas's existing IOS XE 16/17 admission policy and plain-command choice are therefore independent scope decisions; this reconstruction does not qualify IOS or every family mentioned in the wrapper. [L3ID110-C01](evidence/rea-l3-identity-v0.11.0.json)

The L3 task declares that IPv4 command as a fatal dependency for IOS/IOS XE, alongside IPv6 interfaces, ARP, ARP in VRFs, FHRP and the general interface command. The enclosing task definition is separately nonfatal and has an empty default result. Its task function loads dependencies before mapping them. The distinction between a fatal dependency and a nonfatal task is visible in the declarations; an end-to-end failure policy still depends on the surrounding runtime. [L3ID110-C02](evidence/rea-l3-identity-v0.11.0.json)

This is why the new observation belongs to a distinct command result. Atlas's existing `show interfaces` parser counts Internet-address text as unmodeled; that does not turn the text into accepted local-address evidence. The recovered L3 task makes the command distinction explicit, and the earlier [interface contract](REA-INTERFACES-CDP.md) remains the contract for general interface state and counters. [L3ID110-C01, C02](evidence/rea-l3-identity-v0.11.0.json)

## 2. The IPv4 parser's actual observations

The selected IOS parser splits on LF. An interface-name/line-protocol recognizer starts a record, flushes the preceding named record and resets its address list. The final named record is flushed after the loop. Those are source record boundaries; they do not establish all valid Cisco header forms or complete output coverage. [L3ID110-C03](evidence/rea-l3-identity-v0.11.0.json)

| Observed family | Recovered behavior | Consequence for an independent parser |
|---|---|---|
| Primary IPv4 address with prefix | Records the host, primary role and mask; computes network and numeric range fields | Preserve the host separately from its network and prefix |
| Primary IPv4 address with dotted mask | Derives the mask length and range through the selected IP helpers | Validate dotted masks explicitly; do not treat a malformed mask as a host address |
| Secondary IPv4 address | Uses distinct label recognizers and secondary role, with prefix or dotted-mask forms | Keep the role; multiple observations must not overwrite one another |
| Unnumbered IPv4 reference | Stores the parenthesized IPv4 value in separate unnumbered fields | Preserve a borrowed reference rather than inventing a primary address or lender identity |
| Ordinary routing context | Updates interface VRF fields | Bind this context to the current record |
| Tunnel routing context | Updates a separate tunnel object | Do not substitute it for the interface's ordinary context |
| Explicit disabled processing | Sets a flag consumed by the record-discard helper | Explicit disabled evidence differs from an unrecognized or missing record |

These mappings are anchored separately, rather than inferred from command names. [L3ID110-C04–C09](evidence/rea-l3-identity-v0.11.0.json)

The original recognizers for address labels are not uniformly full-line or case-insensitive. The unnumbered pattern keeps an address but does not retain the lending interface's name. Atlas's bounded full-line admission, strict IPv4 validation, conflict handling, resource limits and record fencing are original parsing policy. They are not presented as recovered vendor behavior. [L3ID110-C04–C07, C25](evidence/rea-l3-identity-v0.11.0.json)

The source command validator allows an optional address list. Its shared schema distinguishes first-position-only primary/unnumbered entries from the remaining allowed types, constrains the numeric mask range and requires the related network fields together. The top-level array has no minimum length. The source parser can return an empty list for blank input. Consequently, an empty source result is not by itself evidence of a complete, empty interface inventory. [L3ID110-C10](evidence/rea-l3-identity-v0.11.0.json)

The record-discard helper adds another qualification: it removes explicitly disabled records and records containing only a small set of uninteresting fields without an address list. Absence from the final list can therefore arise through filtering, not solely through absence on the device. Atlas retains its own explicit recognition and uncertainty contract. [L3ID110-C09, C25](evidence/rea-l3-identity-v0.11.0.json)

## 3. Routing context: source defaults are not output observations

New IOS records start with an empty ordinary VRF and a null standardized VRF. The native-VRF helper selects a vendor/family constant; the selected IOS/IOS XE constant is the empty string. A recognized ordinary VPN Routing/Forwarding label replaces the ordinary fields. A Tunnel-prefixed label replaces only tunnel context. The parser also initializes a native tunnel context when its interface-name condition matches. These are distinct assignments. [L3ID110-C07, C08](evidence/rea-l3-identity-v0.11.0.json)

This review answers what an empty stored field means **in that parser**: it can be an initialization value. It does not supply a separately observed no-VRF marker. Atlas therefore uses unknown ordinary context when no supported ordinary context label was observed. A tunnel label cannot fill that gap. An explicitly observed context name is retained as such; the word `default` is not silently treated as the native context merely because it appears as a name. [L3ID110-C08, C25](evidence/rea-l3-identity-v0.11.0.json)

A second source-review loop checked whether validation might establish stronger context guarantees. The selected command asks `getZodVrfProps` for property schemas. That helper returns the property-schema object, not the configuration's cross-field refinement callback. The existence of a refinement declaration elsewhere therefore does not prove that this command applies it. This is a concrete limit on the validation claim, not a claim that all VRF validation is absent. [L3ID110-C11](evidence/rea-l3-identity-v0.11.0.json)

## 4. Enrichment changes the meaning of an address list

The selected mapping path combines more than the IPv4 parser output:

```mermaid
flowchart TD
    A["IPv4 command records"] --> D["Cisco L3 mapper"]
    B["ARP interface candidates"] --> D
    C["FHRP virtual candidates"] --> D
    V["IPv6 and tunnel records"] --> D
    D --> E["Enriched interface lists"]
    E --> F["Writer and L3 loader"]
    F --> G["Interface and address rows"]
    G --> H["Relationship address predicates"]
```

This is a static data-dependency reconstruction. It is not a captured execution trace or proof that every branch ran in one appliance build. [L3ID110-C02, C12–C23](evidence/rea-l3-identity-v0.11.0.json)

The Cisco mapper converts a valid unnumbered reference into an address-list entry with type `unnumbered` and an internal mask sentinel of `-1`. For IOS/IOS XE, it also considers ARP entries whose age equals the source's local-entry sentinel and whose interface matches. Where a status field exists, that field must indicate an interface entry. The mapper deduplicates these candidates, copies a matching range when one is available, otherwise retains the unknown-mask sentinel, and labels the additions secondary. These are source-derived candidates, not equivalent to an explicit secondary-address line in command output. [L3ID110-C12](evidence/rea-l3-identity-v0.11.0.json)

The FHRP helper adds another role. For the selected HSRP/VRRP branches, matching interface, address and active/master predicates can relabel an existing entry as virtual or add a virtual entry when its range conditions hold. This review does not claim to close every FHRP input parser, protocol branch or runtime state transition. It does establish that primary-looking membership in an eventual L3 list can be reclassified by later evidence. [L3ID110-C13](evidence/rea-l3-identity-v0.11.0.json)

The mapper then joins IPv4, IPv6 and tunnel records by interface name. Its spread order favors ordinary IPv4 fields, while an available L2 tunnel object takes final precedence for tunnel fields. Its address sorter compares role classes, not numerical address order. These precedence rules explain output construction; they do not prove that the joined observations have interchangeable routing contexts. [L3ID110-C14, C15](evidence/rea-l3-identity-v0.11.0.json)

## 5. Interface identity and persistence

The writer consumes message-level L3 interfaces, obtains the device ID and stamps the snapshot. It supplies interface name plus device ID as the loader UID. It can also add a name-only record with an empty IP list for an OSPFv3 interface name absent from the L3 message. A stored interface row is therefore not necessarily backed by a primary-address observation. [L3ID110-C16](evidence/rea-l3-identity-v0.11.0.json)

The reused loader registry explicitly binds the `vIntL3` collection to its loader module. Generic dispatch selects its get and update methods. The provider lookup uses **device ID, interface name and snapshot**, with a two-row limit used by the loader to detect ambiguity. It has no VRF predicate. This establishes the selected lookup's identity scope; it does not prove how every platform chooses interface names or that names from different routing contexts can always be merged. [L3ID110-C17](evidence/rea-l3-identity-v0.11.0.json)

On the no-existing-row branch, the loader opens a model transaction, creates the interface with empty IPv4/IPv6 defaults overridden by supplied record fields, creates a device-to-L3 edge and normalizes address rows. It returns one existing row. Multiple rows throw an `ABFatalError` into the surrounding catch, which delegates to `handleDataLoaderError`; this selected body does not establish how that handler propagates the result. The transaction calls are visible; deployed isolation, all model behavior and higher-level recovery remain outside this closure. [L3ID110-C18](evidence/rea-l3-identity-v0.11.0.json)

Address normalization concatenates both address lists and retains every supplied role. It supplies host address, host/prefix network text, role, snapshot, device ID and L3 interface ID to the normalized address model. That generated model declares INET address and network columns; it does not declare an independent VRF column. Context is therefore not a standalone field of those normalized row declarations. Generated declarations do not establish deployed constraints or migration state. [L3ID110-C19, C21](evidence/rea-l3-identity-v0.11.0.json)

On update, changes to either address list cause the normalized rows for that snapshot/device/interface to be deleted and recreated inside the selected transaction. The source writes host/prefix text from each list entry's mask without a role filter. Runtime treatment of an internal `-1` mask at the generic model/INET boundary remains unverified; the reconstruction does not claim that such a value successfully reaches a deployed database. [L3ID110-C19, C20](evidence/rea-l3-identity-v0.11.0.json)

Two exact imported path prefixes remain absent from the restored index and archive: the writer's `mapVlanId` helper path and its on-prem construct type path. The visible writer call and the loader implementation can be described, but an unqualified claim that every record field passes unchanged through the missing helper would exceed the evidence. An equivalent export under another name is not excluded by the path search. [L3ID110-C24](evidence/rea-l3-identity-v0.11.0.json)

## 6. Implication for neighbor correlation

The previously studied SQL uses normalized L3 address rows in its destination-port-address branch and the L3 IPv4 list in its neighbor-address branch. The selected joins include snapshot, device and interface constraints, but neither branch adds an address-role or VRF predicate. Its chassis and serial rules remain those documented in v0.10. The fresh source study now explains why the underlying address collection may include more than direct primary/secondary observations. [L3ID110-C22, C23](evidence/rea-l3-identity-v0.11.0.json)

The resulting inference is bounded: **address membership can provide a candidate without proving exclusive device ownership**. This does not demonstrate that any particular historical relationship used a borrowed or virtual address, nor does it prove a defect in a running appliance. It identifies evidence that a new correlation policy must distinguish before turning an address match into an endpoint. [L3ID110-C23](evidence/rea-l3-identity-v0.11.0.json)

Atlas v0.11 stops at attributable local-address observations. It does not copy the source's ARP/FHRP enrichment, unnumbered promotion, implicit native-VRF default or endpoint tie selection. The topology policy remains unchanged while the new projection makes the missing evidence available for later, separately justified correlation work. [L3ID110-C25](evidence/rea-l3-identity-v0.11.0.json)

## What remains open

| Question | Current status |
|---|---|
| Selected IOS/IOS XE IPv4 command, parser forms and task binding | Established in the selected static source |
| Primary, secondary, borrowed and virtual roles | Source distinctions and selected enrichment paths established; all upstream FHRP/ARP parsers are not closed here |
| Ordinary versus tunnel routing context | Assignments and source defaults established; absent output context remains uncertain |
| L3 loader key and normalized address materialization | Selected paths established, with missing writer helper and generic model/database boundaries preserved |
| IPv6 interface grammar and scope | Outside this source selection |
| Chassis/XDP identity producer and complete device ownership | Unresolved; this pass does not claim to complete it |
| Physical topology, complete inventory and hardware qualification | Not established by static source analysis or authored fixtures |

The next ownership step requires a reviewed policy for duplicates across devices and routing contexts, virtual/shared addresses and unknown context. It also needs the unresolved identity producers and hardware evidence appropriate to the claimed platform scope. The new observation supplies evidence for that work without treating an address as a device identifier by itself. [Question status and limitations](evidence/rea-l3-identity-v0.11.0.json)
