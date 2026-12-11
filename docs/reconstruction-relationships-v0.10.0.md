# Relationship assignment and graph derivation — v0.10.0

The recovered indexed source contains seven SQL methods capable of assigning an unresolved neighbor to a remote interface. It also contains a device-link insert, an XDP graph-row projection, and a separate interface classification query. This closes substantial behavior after the neighbor writer described in [v0.9 ingestion](reconstruction-ingestion-v0.9.0.md): the matching predicates, ambiguity gates, selected target fields and several downstream derivations are now inspectable. The recovered corpus still does not identify the caller that orders those methods or establishes their completion. [REL100-C01–C24](evidence/rea-relationships-v0.10.0.json)

The most consequential distinction is between **one counted serial** and **one endpoint**. Several matching interfaces may survive for the same serial. The general L2 and stack queries explicitly choose an interface by name; address-based queries take the first aggregate element without an aggregate ordering clause. The resulting assignment is therefore a source-derived model decision. Direction counts, graph rows and the `l2edge` classification add further derived information; none of these operations establishes a directly observed physical cable. [REL100-C11–C13, C19, C21, C23](evidence/rea-relationships-v0.10.0.json)

## 1. Evidence scope and what REA establishes

This pass selected **15 fresh indexed files totaling 120,255 bytes**. Each source body was extracted from the supplied recovery archive, checked against the source index's SHA-256 and byte count, and compared with any selected archive aliases. Prior selection ledgers showed no overlap with these fresh files. The neighbor writer and updater provider reuse their exact v0.9 and v0.8 parent evidence. Historical emitted snippets are handled separately in the [consumer chapter](reconstruction-consumer-v0.10.0.md); they are not treated as new indexed sources here. [Source and analysis metadata](evidence/rea-relationships-v0.10.0.json)

One REA producer parsed all 15 selected files with no parse failure, skipped JavaScript file or invalid UTF-8 result. Its complete selected-directory application graph contains 99 nodes and 98 edges. Its semantic graph contains 1,474 nodes, 1,234 relations and **630 semantic unknown records**. The semantic coverage status is unknown. These counts describe analysis coverage, not vulnerabilities, and complete parsing of this selected directory does not mean complete coverage of the appliance. [Analysis metadata](evidence/rea-relationships-v0.10.0.json)

The retained module-reference page exhausts 67 graph-role rows. All 15 canonical `source-module` identities were selected and their hashes verified. Eight exact module views were read from the new parent, and two exact views were read from the unchanged old parents. The full evidence bundle, full graphs, requests, view results, source receipts and execution receipts are retained. The public receipt contains metadata and authored findings without recovered vendor source bodies. [Exact-view metadata](evidence/rea-relationships-v0.10.0.json)

REA analyzed JavaScript and TypeScript syntax and relationships. The embedded SQL remains inert string content. The predicate explanations below are direct source analysis, followed by an independent source review; they are **not SQL execution, query-plan validation or a proof of deployed schema behavior**. Database functions, composite types, collations and constraints remain separate dependencies. The indexed carrier and source-map hashes are recorded provenance, but their original bytes were not rederived in this pass. [Limitations and review metadata](evidence/rea-relationships-v0.10.0.json)

## 2. From the supplied placeholder to an assignable row

The reused neighbor writer looks up the local interface using its supplied name and device identity. It then copies that interface's ID to `_from`, copies the supplied `l2Void._id` to `_to`, adds the snapshot ID, and bulk inserts the neighbor rows. This is an input-preserving write for the remote target: the writer does not itself identify a remote device or interface. [REL100-C01](evidence/rea-relationships-v0.10.0.json)

The separately reused indexed updater provider's `getVoidVertex` returns null IDs and a true void marker. Its source comment describes nulls as the PostgreSQL representation of void interfaces. However, the current indexed corpus does not recover the caller that binds that returned object into the neighbor writer's parameters. The precise indexed-source conclusion is conditional: **when that returned object supplies `l2Void`, the written target is null**. The historical wiring in the consumer chapter has its own provenance and does not independently close the indexed-build integration. [REL100-C02](evidence/rea-relationships-v0.10.0.json)

The generated neighbor model allows a nullable `_to` and keeps separate fields for chassis identity, advertised hostname, destination port and subtype, destination interface name, IPv4 and IPv6 neighbor addresses, protocols and `netDev`. Those declarations help distinguish an advertisement from an assigned target. They do not establish the deployed table's defaults, foreign keys or uniqueness constraints. [REL100-C03](evidence/rea-relationships-v0.10.0.json)

The seven selected assignment methods all operate on unresolved rows for a supplied snapshot. When their candidate selection succeeds, they set the remote target, set `netDev` true, and replace the destination interface name with the chosen interface's name. They reject an interface state that is exactly `down`; a missing L1 state is eligible. The methods' awaited query calls establish their local completion shape, but invocation, affected-row counts, transaction scope and deployment outcomes are unobserved. [REL100-C04–C10](evidence/rea-relationships-v0.10.0.json)

## 3. The matching predicates

The table describes separately callable methods. Its row order does not imply a recovered fallback sequence. All branches additionally apply snapshot and unresolved-target restrictions and require one counted distinct serial after their matching predicates. [REL100-C04, C11, C14](evidence/rea-relationships-v0.10.0.json)

| Method family | Remote-device evidence | Remote-interface evidence | Material qualification |
|---|---|---|---|
| Destination-port IPv4 address | Chassis identity in the device's XDP list, plus an L3 address whose host address equals the reported destination port | L2 name equals either the reported destination interface name or the matching L3 interface name | Restricts port subtypes to network-address or locally-assigned and includes an IPv4-shaped pattern |
| Nonduplicate IPv4 | A neighbor IPv4 entry matches an L3 interface address through the device-to-L3 relationship; the device XDP list contains the neighbor chassis ID | Exact destination interface name on that candidate device | Chassis membership is an additional predicate in this branch |
| Nonduplicate IPv6 | A neighbor IPv6 JSON entry matches an L3 interface address through the device-to-L3 relationship | Exact destination interface name on that candidate device | This branch has no corresponding chassis-membership predicate |
| IPv4 or IPv6 with hostname filtering | Interface-address matching plus a nonnull advertised hostname matching a SQL `LIKE` pattern containing the candidate device hostname | Exact destination interface name on that candidate device | Uses pattern matching rather than hostname equality; does not itself prove a prior duplicate result |
| General L2 identity | The neighbor chassis ID matches the candidate device's XDP list | Reported port matches interface name, description, SNMP index, standardized name, or a database MAC-conversion result against the interface MAC | Accepts several port representations and can retain several interfaces on one serial |
| Stack-member L2 identity | Chassis match and a recorded stack with more than one member | Interface name equals a recorded member ID, slash, and the reported port | Uses the stored stack IDs; its accepted subtypes exclude the general L2 method's MAC subtype |

Sources: [REL100-C05–C10](evidence/rea-relationships-v0.10.0.json).

The address predicates consult **L3 interface-address records**. The device model also declares separate login-address fields, but these matching queries do not substitute those login fields for the L3 evidence. A neighbor address therefore cannot be assumed to be the address used to collect the device. That distinction matters for any independent Atlas implementation using saved collection targets as its identity index. [REL100-C06, C07, C26](evidence/rea-relationships-v0.10.0.json)

The hostname-filtered branches deserve a precise reading. Their names suggest duplicate handling, but their bodies perform address joins, apply a hostname pattern and then check serial cardinality. They do not prove another method ran first, compare an earlier ambiguity result, or require an exact hostname match. A wildcard-bearing device hostname participates in SQL pattern semantics; the selected code does not introduce a separately recovered escaping policy. The caller that would make these methods a deliberate fallback remains unknown. [REL100-C08, C14](evidence/rea-relationships-v0.10.0.json)

The general L2 branch's MAC comparison calls a database conversion helper. Its implementation is outside this closure. Similarly, the port-address branch's IPv4-shaped expression is a source predicate, not independent proof of all database validation. These dependencies limit claims about malformed values and failure behavior without obscuring the visible candidate rules. [REL100-C05, C09](evidence/rea-relationships-v0.10.0.json)

## 4. Ambiguity, selection and conflicting identities

`COUNT(DISTINCT serial)=1` counts distinct nonnull serial values. Under the declared nonnull string model, it normally means one candidate serial survives. It still does not prove one device row or one interface row. If the deployed data permits null serials, those nulls do not add to the count; this is a property of the SQL expression, not evidence that such rows were observed. The deployed constraints were not recovered here. [REL100-C11](evidence/rea-relationships-v0.10.0.json)

The subsequent selection rules make that difference concrete:

| Candidate situation after a branch's filters | What this source permits |
|---|---|
| No surviving candidate | That branch supplies no target update |
| More than one counted distinct serial | That branch's cardinality gate fails |
| One counted serial and several matching interfaces in an address branch | The query takes first aggregate elements without an aggregate ordering clause |
| One counted serial and several matching interfaces in the general L2 or stack branch | The query selects by interface name with a one-row limit |
| Several interfaces have the same selected name | No interface-ID tie-breaker is present in those L2 selections |
| A target is already assigned | The selected assignment methods exclude that neighbor through the null-target predicate |

Sources: [REL100-C11–C15](evidence/rea-relationships-v0.10.0.json).

The general L2 SQL contains an unused CTE named `distincts`. Its presence is not an additional uniqueness guarantee: the update path uses the other candidate CTE and then the name-based one-row selection. This detail was explicitly checked during independent review because a quick reading of the earlier CTE could otherwise suggest stronger endpoint uniqueness than the actual update enforces. [REL100-C13](evidence/rea-relationships-v0.10.0.json)

There is no recovered cross-strategy conflict decision in these bodies. If one query fills a target and a subsequent query sees it, the subsequent query excludes that row. This supports a conditional “already assigned is skipped” consequence. It does not establish which strategy wins in the appliance, whether an external process resets targets, or whether another component compares competing identities. Declaration order is insufficient to answer those questions. [REL100-C14, C15](evidence/rea-relationships-v0.10.0.json)

An exact case-sensitive search verified all **16,913 indexed source bodies totaling 35,456,999 bytes** before looking for the selected method names. The assignment names appear in their provider implementation and abstract contract. `getXdpEdges` and `createELinksFromECdp` likewise appear in their implementations and contracts, without a recovered indexed caller under those names. Aliases, generated dispatch, omitted sources and historical carrier content remain possible. The negative result is bounded to this indexed corpus and these exact names. [Search receipts; REL100-C14](evidence/rea-relationships-v0.10.0.json)

## 5. Hostname correction and unresolved-device labels

The routine named `setCdpMismatchHostname` performs an update, not a conflict annotation. It follows the assigned target interface to its device and replaces the neighbor hostname when the target and neighbor values differ after null-to-empty comparison. This method adds neither a mismatch flag nor a separate historical advertisement field. It can replace a nonempty value with a joined null target value if such deployed data exists; null and empty compare equal and do not trigger this predicate. [REL100-C16](evidence/rea-relationships-v0.10.0.json)

Consequently, a downstream consumer of that field cannot assume it still contains the originally advertised hostname solely from its name. A reconstruction that needs to retain advertisements and normalized identities separately should make that an explicit authored choice. The selected source demonstrates replacement behavior; it does not demonstrate a complete history-preservation policy elsewhere. [REL100-C16](evidence/rea-relationships-v0.10.0.json)

`setCdpVoidDevType` fills a missing device-type label only for unresolved neighbors. Its capability tests choose L3 switch, switch, router, or a host fallback. That label does not assign a remote interface. In particular, the host fallback is an inference from this branch's capability tests and should not be presented as direct proof that a physical host is attached. [REL100-C17](evidence/rea-relationships-v0.10.0.json)

## 6. Device links and graph rows are separate derivations

The recovered source exposes distinct representations with different inclusion rules:

| Representation | Visible operation | What the operation establishes |
|---|---|---|
| Neighbor row, `eCdp` | Save advertisement fields and later assign a remote target | A directed reported relationship, optionally assigned to an interface |
| Device-link row, `eLink` | Join resolved endpoints, group device/interface pairs and insert link data | A derived pair representation with directional fields |
| XDP graph projection | Join neighbor endpoints to graph nodes and return projected rows | Input rows for graph handling, with endpoint metadata and hash calls |
| Interface `l2edge` field | Apply negative relationship checks and mark surviving interfaces | A classification derived from the available model records |

Sources: [REL100-C01, C04, C18–C24](evidence/rea-relationships-v0.10.0.json).

### Link insertion

`createELinksFromECdp` inner-joins the source device and interface through the neighbor's assigned target to the destination interface and device, within the snapshot. The selected query requires those endpoint joins to succeed. It does **not** require a reciprocal advertisement and contains no `netDev` filter. A single directed observation can therefore contribute to this derivation when the required joins and database expressions succeed. [REL100-C18](evidence/rea-relationships-v0.10.0.json)

The query compares serials using the named `upperfirst` collation and selects orientation-dependent composite tuples containing complementary zero and one values. It then groups the device/interface pairs and sums the named source and destination arrow fields. These expressions support directional counts, rather than Boolean certification of a link. More precisely, they aggregate selected joined rows; duplicated joins or records need not represent independent advertisements. The composite type's deployed positional layout and the collation definition are not recovered, so the intended tuple-field correspondence remains conditional on those database definitions. [REL100-C19](evidence/rea-relationships-v0.10.0.json)

The insert uses a CDP type label and priority one. Its existence comparison includes endpoints, interface names, arrow values, snapshot, type and priority. It is not a recovered unique constraint or lock. A change in directional counts can make a candidate distinct from an existing row under that comparison; whether a caller first clears, rebuilds or reconciles the link table remains unclosed. This is a query-level consequence, not an observed duplication defect. [REL100-C20](evidence/rea-relationships-v0.10.0.json)

### XDP graph projection

`getXdpEdges` uses left joins from neighbor rows to source and destination interfaces, devices and graph nodes. It selects an XDP protocol label, interface names, media, descriptions and hash-function results. The final predicate checks the snapshot and `netDev=true`; it does not explicitly reject null target IDs or missing graph-node joins. [REL100-C21](evidence/rea-relationships-v0.10.0.json)

At the relational-join stage, an unmatched neighbor can therefore survive with null projected endpoint fields. Actual returned rows remain conditional on the custom hash function's behavior and successful query evaluation. The function returns the query's rows and contains no edge insertion. This is weaker than proving that an unresolved edge is stored or displayed, and it is also different from asserting that all unresolved neighbors are filtered out before graph handling. [REL100-C21, C22](evidence/rea-relationships-v0.10.0.json)

The source search finds uses of the graph hash function and the link composite type, without their definitions. The graph type import is likewise absent as a recovered source body. No archive member name contains those exact dependency names. This bounds the unresolved dependency search; it does not prove a deployed definition is missing. [REL100-C22](evidence/rea-relationships-v0.10.0.json)

## 7. The interface edge classification

`setL2Edge` begins with interfaces whose L2 state is up, whose VXLAN field is absent, and which lack a linked L3 tunnel. It excludes candidates using resolved network-neighbor relationships, routed VLAN or routing-adjacency information, VLAN relationships, CEF relationships and learned MAC addresses matching discovered interfaces. Port-channel members and cases with missing L2 identities also affect the exclusion logic. The final operation marks surviving interfaces as `l2edge=true`. [REL100-C23, C24](evidence/rea-relationships-v0.10.0.json)

This is negative-evidence classification over model records. Its interpretation depends on what was collected and what earlier derivations succeeded. The selected query only sets qualifying rows true; it contains no operation resetting excluded rows to false. An external reset or rebuild may exist, so this observation identifies a lifecycle question rather than demonstrating stale classification in the running product. [REL100-C23, C24](evidence/rea-relationships-v0.10.0.json)

The same provider has a parent-MAC enrichment method. It fills a missing child-interface MAC through parent-interface name, snapshot and equal hardware-serial joins across device records. That is another identity-derived update, with no explicit parent-cardinality check in this method. It is not a physical connection observation. [REL100-C25](evidence/rea-relationships-v0.10.0.json)

## 8. Boundary for an independent Atlas resolver

A conservative Atlas projection can consume verified saved collection results, associate each observation with its actual local device and interface, and resolve a peer candidate only when the independently chosen identity rules leave one remote interface. It can preserve unresolved, ambiguous, one-sided and reciprocal evidence separately, with provenance back to the input observation. Those are authored implementation choices. The recovered source establishes useful questions and candidate inputs, not behavioral equivalence for that design. [REL100-C26](evidence/rea-relationships-v0.10.0.json)

Two differences must remain explicit. First, an Atlas index built from collection addresses differs from the recovered L3 interface-address joins; it will intentionally miss candidates whose reported address belongs to another interface. Second, an Atlas rule requiring one unambiguous endpoint is stricter than the recovered one-counted-serial gate and its interface-selection rules. Retaining ambiguity is a deliberate policy even where the recovered SQL can choose a name-sorted or aggregate-selected interface. [REL100-C06, C07, C11–C13, C26](evidence/rea-relationships-v0.10.0.json)

Reciprocal observations can strengthen support for a candidate pair, but the output should remain a derived relationship with its supporting records. Hostname substitution, fuzzy identity guesses, unsupported interface aliases and assumptions about a physical cable should not be silently introduced as if this recovery established them. Any additional Atlas behavior needs its own documented contract and validation. [REL100-C16, C18–C22, C26](evidence/rea-relationships-v0.10.0.json)

## 9. Review loop and remaining questions

An independent reviewer rechecked the selected files against the archive and source-index identities, then challenged four source questions: serial cardinality versus endpoint uniqueness, IPv4/IPv6 predicate differences, link direction fields versus physical meaning, and nullable graph projection plus hostname replacement. The review accepted the core conclusions and required several qualifications: null serials are not counted; equal-name interfaces lack an ID tie-breaker; arrow sums count joined rows; graph results depend on the custom hash function; and the hostname update can replace a value rather than record a conflict. A follow-up challenge added the unresolved composite-type and collation definitions. Those changes are incorporated above and retained in the review receipt. [Independent-review metadata](evidence/rea-relationships-v0.10.0.json)

The remaining questions are specific:

- Which indexed-build caller supplies the null placeholder, invokes the assignment methods and orders competing strategies?
- What transaction, retry, reset and table-rebuild boundaries surround assignment and derivation?
- What are the deployed constraints, SQL helper implementations, composite layout and collation definitions?
- How does the graph consumer handle missing endpoint nodes, hash-function failures or duplicate rows before persistence and display?
- What additional conflict handling or physical validation exists outside the selected sources?

The [metadata-only evidence receipt](evidence/rea-relationships-v0.10.0.json) ties each claim to exact source hashes, inclusive line anchors, byte ranges, slice hashes, canonical REA source nodes, retained parent IDs and exact module-view identities. Its question ledger distinguishes the now-reconstructed method bodies from the orchestration and runtime behavior that remain open.
