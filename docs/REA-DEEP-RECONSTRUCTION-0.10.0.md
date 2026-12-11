# REA reconstruction 0.10.0: artifact application and relationship resolution

11 December 2026 · IP-FABRIC-DECONSTRUCT

This release substantiates two previously open parts of the collection-to-model pipeline. It recovers a **historical callable artifact-application routine** outside the original-source index, and it closes the **indexed SQL predicates used to assign neighbor endpoints and project graph relationships**. It also adds an original, working Atlas relationship projection to saved collection reports and the offline inspector.

The evidence classes remain separate. The historical consumer is not established as the consumer of the indexed build. The indexed relationship methods have no recovered named callers in the searched source corpus. Atlas's executable projection is an independently authored policy, with a narrower address and interface matching contract than the recovered SQL. [Consumer evidence](evidence/rea-consumer-v0.10.0.json) · [Relationship evidence](evidence/rea-relationships-v0.10.0.json) · [Atlas implementation contract](relationship-projection-v0.10.0.md)

## Read the new reconstruction

| Question | Detailed source study |
|---|---|
| What happens after an artifact event reaches an application routine? | [Historical artifact application and the unresolved Platform handoff](reconstruction-consumer-v0.10.0.md) |
| How can a neighbor record acquire a remote interface? | [Neighbor resolution, link derivation and graph projection](reconstruction-relationships-v0.10.0.md) |
| What does the reconstructed Atlas engine actually execute? | [Original Atlas relationship projection](relationship-projection-v0.10.0.md) |
| What did the independent reviews change? | [Source and implementation review](REVIEW-0.10.0.md) |
| Which code and tests were qualified? | [Validation record](VALIDATION-0.10.0.md) |

The preceding [v0.9 storage, ingestion and validation reconstruction](REA-DEEP-RECONSTRUCTION-0.9.0.md) and [v0.8 identity, execution and publication reconstruction](REA-DEEP-RECONSTRUCTION-0.8.0.md) remain the earlier layers. Their release-specific evidence is preserved.

## 1. What became deeper

### Artifact application is now visible in a historical excerpt

The previous indexed-only search found the producer, admission API and callable writers, but no consumer caller. This pass changed the search boundary. Contract and registration searches were followed by inspection of the archive's nonindexed members. That revealed three retained emitted excerpts: a `DataLoadingScenario`, a type table and an on-prem handler. Their bytes are available and verified, while the original historical carrier is absent. [CON100-C01–C03](evidence/rea-consumer-v0.10.0.json)

The callable scenario exposes this ordering: check the stopped tracker; request pending admission; read the object URI; check the validator's result; optionally stage the selected batch; await the selected handler; then request confirmation. It caches context promises by run ID and has cancel/done/close hooks. These are visible source operations, subject to the missing helper and alias implementations. [CON100-C04–C16](evidence/rea-consumer-v0.10.0.json)

Several apparently small details change the interpretation:

- A validation error suppresses staging but does not itself skip invocation of the second batch mapping. Individual handler entry checks can return because the run is stopped.
- A rejected staging operation exits before that second mapping. Logging before stop/error recording is another exception boundary.
- The handler checks stop before awaiting snapshot context. It does not visibly repeat the check before the handler or confirmation calls.
- Confirmation follows handler promise resolution. The separately retained on-prem handler can catch a write failure, log it and resolve. The consequence for confirmation is conditional because the table accessor connecting those excerpts is unavailable.
- The caller-supplied run ID is combined with event snapshot/type/name. The excerpt does not establish the upstream event/run binding, registration, Kafka offset handling or completion fold. [CON100-C05, C07–C16](evidence/rea-consumer-v0.10.0.json)

This is useful reconstruction evidence without filling the missing edges. The artifact-type table does name the on-prem handler; the scenario calls a missing accessor. A recorded 90-byte gap between excerpts does not reveal the accessor's contents. The historical source cannot be substituted for the indexed SQL implementation merely because method names match. [CON100-C03, C12, C17, C18](evidence/rea-consumer-v0.10.0.json)

### Remote endpoint assignment has concrete matching rules

The new indexed source study reaches seven SQL assignment methods. Their predicates use combinations of interface IPs, device chassis identities, host-name patterns and port identifiers. They are separate candidate policies with observable differences; declaration order does not establish invocation order. [Relationship predicate matrix](reconstruction-relationships-v0.10.0.md)

The nonduplicate IPv4 method requires chassis membership as well as interface-address and port conditions. Its IPv6 counterpart lacks that corresponding chassis predicate. Several methods count distinct nonnull serial values after filtering. That establishes a bounded serial-cardinality condition, not a globally unique device row or port. Some address methods select the first aggregate element without an aggregate ordering clause. L2 and stack methods select by interface name, with no ID tie-breaker for equal names. [Relationship claims and exact SQL anchors](evidence/rea-relationships-v0.10.0.json)

The address evidence is associated with L3 interfaces. It is not necessarily the management or login address used to collect a device. That distinction is central to the Atlas implementation: the current collector does not have a complete device/interface-address identity model, so it does not pretend to execute the recovered SQL's broader match. [Matching policies and Atlas boundary](relationship-projection-v0.10.0.md)

### A resolved neighbor, a link row and a graph row are different results

The eLink query inner-joins assigned endpoint records. It does not require reciprocal neighbor advertisements or `netDev=true`. Its directional expressions aggregate selected joined rows; the complete interpretation depends on unrecovered composite-type layout and collation. Two protocol rows do not automatically establish two physical directions. [Link derivation section](reconstruction-relationships-v0.10.0.md)

The separate graph-edge query uses left joins and `netDev=true`, without an explicit nonnull endpoint guard. Null endpoints can therefore survive the relational stage, although the unrecovered custom hash function can affect actual returned values or errors. That method returns query rows; it contains no insertion of graph edges. A hostname routine replaces the neighbor hostname rather than recording a mismatch flag, and the L2-edge routine is a negative-evidence classification with an open reset/rebuild lifecycle. [Graph projection and classification sections](reconstruction-relationships-v0.10.0.md)

These distinctions prevent a diagram from overstating the data. Saving an advertisement is not the same operation as selecting a peer interface. Selecting a peer is not proof of a physical cable. Returning an edge-shaped query result is not proof that an external graph store received it.

## 2. What the Atlas application now adds

Atlas 0.10.0 computes a deterministic relationship projection from the queue's accepted device evidence before the report is sealed. The same report builder is used by read-only finalization recovery. It does not add a device command, reparse historical output or change collection outcomes. The saved explanation and HTML inspector display the recorded result. [Implementation](../atlas_collector/topology.py) · [Shared report builder](../atlas_collector/evidence.py) · [Delivery tests](../tests/test_topology_delivery.py)

The policy is deliberately concrete:

1. Bind each observation to the accepted snapshot, collection address, device attempt and command capture.
2. Match advertised LLDP/CDP addresses against the complete index of recorded collection addresses.
3. Require exactly one eligible remote device and exactly one attributed interface row for each exact port name.
4. Preserve ambiguous, missing, malformed and conflicting observations with reasons.
5. Group accepted candidates by exact endpoint pair. Repeated protocols on one side contribute one direction. Opposing observations contribute two.
6. Withhold all incident pairs when an endpoint has more than one distinct counterpart, including conflicts visible only in incoming advertisements.

The policy has explicit limits and withholds all accepted pairs when a global input budget is exceeded. A partial parse cannot authorize a partial-prefix match. A failed command cannot be rescued by a stale facts object. Duplicate collection addresses remain ambiguous even if one duplicate record failed collection. [Behavior contract and exclusions](relationship-projection-v0.10.0.md) · [Expected-outcome tests](../tests/test_topology.py)

The new **Relationships** inspector view shows endpoint pairs, reciprocal or one-sided evidence, every retained observation decision and input coverage. Source buttons can move from a local advertisement to the exact local or remote interface capture. IOS XE LLDP rows from the existing parser have capture-level provenance and a row index; the view does not invent a line span. Old saved reports without a relationship result remain `not_recorded`. [Inspector](../atlas_collector/inspector.py) · [Explanation](../atlas_collector/explain.py)

## 3. Evidence denominator

| Measure for this pass | Verified scope |
|---|---:|
| Fresh REA producer invocations | 2 |
| Fresh indexed source files | 15 |
| Fresh retained historical excerpts | 3 |
| Fresh source bytes | 125,163 |
| Unchanged claim sources reused from exact retained parents | 4 files / 98,632 bytes |
| Total claim-source memberships | 22 |
| Source claims | 46 |
| Claims with source byte anchors | 42; four additional provenance/search/policy claims have no source slice |
| Exact byte-range anchor instances | 94 |
| Distinct source ranges | 71 |
| Exact module item views | 15: 11 fresh-parent and 4 reused-parent views |

An independent root verification checked every selected source against its retained parent, canonical source-module node, archive member and, where applicable, the original-source index. It checked every claim slice hash and byte-to-line mapping. Historical excerpts were verified as their own evidence class rather than incorrectly required to belong to the original-source index. The review receipt records the full identities. [Aggregate verification metadata](evidence/rea-review-v0.10.0.json)

The original archive contains 19,031 members. Its index identifies 16,913 source bodies totaling 35,456,999 bytes. The new consumer pass also searched the nonindexed member bodies and the nested archive's assets. Search exhaustion describes those supplied bytes; it does not establish the absence of omitted packages, carriers, dynamic registrations or installed behavior. [Consumer search receipts](evidence/rea-consumer-v0.10.0.json) · [Relationship search receipts](evidence/rea-relationships-v0.10.0.json)

REA parsed selected JavaScript/TypeScript inertly. SQL predicates inside template strings were separately read and challenged by reviewers. No recovered vendor JavaScript, SQL, broker or appliance was executed. REA's 765 consumer semantic unknowns and 630 relationship semantic unknowns are coverage records, not vulnerability counts. [Retained-parent metadata](evidence/rea-consumer-v0.10.0.json) · [Relationship analysis metadata](evidence/rea-relationships-v0.10.0.json)

## 4. Review loops changed the result

The provenance loop rejected an archived narrative that treated the historical handler accessor as recovered. The control-flow loop corrected staging, stop-check and logging claims. The SQL loop distinguished serial cardinality from endpoint uniqueness, joined rows from unique advertisements, and relational nulls from custom-function results. The metadata loop caught a corpus-byte total overwriting a receipt-file byte length. Each repair is recorded rather than hidden by a fresh narrative. [Review record](REVIEW-0.10.0.md)

The implementation loop also found two substantive issues. The first integration placed the projection only in the publication path, causing exact finalization-state comparison to refuse a restart. Moving the projection into the shared report builder repaired that mismatch without weakening verification. The endpoint-conflict policy was then strengthened after a review case exposed two one-sided observations converging on one remote port. [Implementation review](REVIEW-0.10.0.md) · [Validation](VALIDATION-0.10.0.md)

## 5. What remains unclosed

The historical consumer still lacks its original carrier, alias definitions, handler accessor, registration and runner. Broker acknowledgement, actual retry semantics, expected-topic folding and final snapshot-completion ownership remain open. The indexed relationship queries still lack established named callers and deployment-specific database definitions, indexes, custom functions and transaction orchestration. None of the new static evidence demonstrates live appliance behavior or hardware interoperability. [Consumer open questions](reconstruction-consumer-v0.10.0.md) · [Relationship limits](reconstruction-relationships-v0.10.0.md)

Atlas remains an engineering preview with bounded IOS XE and IOS XR collection profiles. NX-OS collection, a complete chassis/interface-address identity model, broad vendor support, physical topology certification, packet-path analysis and a packaged Windows runtime are outside this release. The new work makes the available source claims and the independent executable behavior substantially more precise; it does not establish full proprietary-engine parity.
