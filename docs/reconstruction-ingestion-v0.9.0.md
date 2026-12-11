# Ingestion reconstruction: applied-artifact state and callable writers

Version 0.9.0 · 11 December 2026

**Later evidence:** [v0.10 historical artifact application](reconstruction-consumer-v0.10.0.md) extends the search to nonindexed archive members. It recovers a callable historical scenario while preserving missing aliases, registration and build identity. The indexed-only absence statements below describe the v0.9 search boundary. The [v0.10 relationship study](reconstruction-relationships-v0.10.0.md) closes additional peer-assignment SQL without establishing its orchestration.

## What this pass establishes

The recovered source now supports a much deeper account of artifact admission, confirmation, run barriers, record identity, writer ordering and transaction boundaries. It also preserves the central missing connection: the supplied source does not reveal the application consumer that takes `ipf.artifact.created` and coordinates artifact application. The generic Kafka consumer, PostgreSQL API and callable on-prem writer are distinct recovered pieces. Joining them into one established production call chain would exceed the evidence. [ING090-C01–C03, C06–C13, C31](evidence/rea-ingestion-v0.9.0.json)

The most consequential findings are:

- An existing **pending** applied-artifact record still permits processing. Admission is not an exclusive lease.
- Confirmation is a separate update; its caller and transaction relationship to model writes remain missing.
- The callable on-prem writer has five awaited writer waves, different identities and replay policies for different record kinds, and a catch that can turn a write failure into a normally resolved promise.
- The neighbor writer stores a local interface endpoint and a placeholder remote endpoint. It does not itself establish resolved topology.
- The selected model implementation can transact one bulk insertion, but the selected orchestration does not establish a transaction spanning all artifact-derived writes and confirmation.
- A DataLoader key caller omits the parameters its key helper expects. This narrows what can be claimed about lock scope; it does not demonstrate cross-factory cache contamination. [ING090-C07–C09, C16, C18, C23–C30](evidence/rea-ingestion-v0.9.0.json)

This chapter extends the [v0.8 publication reconstruction](reconstruction-publication-v0.8.0.md). The [v0.9 validation chapter](reconstruction-validation-v0.9.0.md) owns the validation-wrapper and schema-availability analysis. Filesystem publication and reading are treated in the storage chapter. Here, **source observation** means an expression or call present in recovered bytes, **static inference** means a conclusion reasoned from those expressions, and **unknown** means the evidence does not close the link. Nothing in this pass executes recovered vendor code.

## 1. Evidence scope and the missing consumer

The search covered every source body identified by the authoritative recovery index: **16,913 bodies totaling 35,456,999 bytes**. Each body was checked against its indexed SHA-256 and byte count before exact, case-sensitive searches. Terms included the event literal, event/topic constants, the applied-artifact table, admission and confirmation method names, barrier methods, and the on-prem entry-point name. A second inventory search checked all **19,031 archive member names** for the two referenced migration SQL basenames. The metadata receipt preserves the terms, matching paths, line numbers, search boundaries and receipt hashes. [ING090-C02, C10, C31](evidence/rea-ingestion-v0.9.0.json)

The event literal resolves to its declaration. Its constant is used by Tasker's publisher. The admission, confirmation and barrier-write names resolve to an interface and implementation, without recovered callers under those names. `onPremDeviceMessage` resolves to its export, definition and recursive AP call. These results do not prove the appliance lacks a consumer: omitted services, separately supplied packages, aliasing or generated dispatch remain possible. They mean this recovery does not establish that consumer. [ING090-C02, C31](evidence/rea-ingestion-v0.9.0.json)

| Recovered boundary | What is established | What remains open |
|---|---|---|
| Tasker artifact publication | Successful artifact notification supplies `type`, `name`, `objectUri`, `snapshotId`, `runId` | The consumer that receives and applies it |
| Generic Kafka wrapper | Topic subscription, normalization, caller-supplied batch callback | Application callback, offset policy and artifact-level success condition |
| PostgreSQL applied-artifact API | Four-field identity, pending admission and separate confirmation | Who calls it, when confirmation is allowed, and its relation to writer commits |
| Callable on-prem updater | Device creation/reuse, loader construction, writer ordering and selected record writes | Whether the missing consumer calls it in the recovered deployment |
| Run-barrier API | Insertion, retrieval, cleanup and declared status vocabulary | Expected-topic calculation, fold policy and finalization owner |

Sources: [ING090-C01–C14, C18, C31](evidence/rea-ingestion-v0.9.0.json).

The fresh REA producer analyzed **29 files / 184,929 bytes**. All 29 selected files parsed without a parse failure, skipped file or invalid UTF-8 result. Its application coverage is **partial**, semantic coverage is **unknown**, and it retains **5,340 semantic unknowns**. Those counts are coverage information, not vulnerability counts. Two module-reference pages exhausted all 427 graph-role rows; canonical `source-module` identities were selected and all 29 source hashes checked. Seven exact module views were then read from that same retained parent. Five unchanged sources reuse their exact v0.8 parents. The package re-export file overlaps the storage producer by 658 bytes and is explicitly recorded as overlap. [REA metadata receipt](evidence/rea-ingestion-v0.9.0.json)

## 2. Producer contract and generic consumption

In Tasker's successful artifact branch, the publisher receives the artifact topic constant and the created-event constant. The data object contains the artifact's type and name, its object URI, snapshot identity and current run identity. This closes the producer-side handoff fields. A URI in that event establishes a reference, not observed acquisition, validation or application by a receiver. [ING090-C01](evidence/rea-ingestion-v0.9.0.json)

The recovered Kafka wrapper has a separate responsibility. It requires an initialized consumer and a topic, subscribes to that one supplied topic, defaults concurrent partition consumption to one, normalizes each batch's messages and awaits the provided `eachBatch` callback. Its configuration requests reading from the beginning, enables autocommit unless explicitly false, accepts an interval when autocommit is an object, and defaults its isolation choice to `READ_COMMITTED`. These are source configuration choices. They do not reveal the application's supplied settings or prove a deployed commit order. [ING090-C03, C04](evidence/rea-ingestion-v0.9.0.json)

Normalization converts offset and timestamp through `BigInt`, decodes non-null message values through JSON parsing, and maps null input to null. A generic type annotation does not turn this decoder into artifact-schema validation. The application callback could add validation, locking or transactional coordination, but none of those behaviors can be attributed to the missing callback from this wrapper alone. [ING090-C05](evidence/rea-ingestion-v0.9.0.json)

## 3. Applied-artifact admission and confirmation

The newly closed SQL API uses this identity:

| Field | Meaning in the recovered call contract |
|---|---|
| `_ci` | The supplied snapshot ID |
| `runId` | The supplied run ID |
| `type` | The artifact type |
| `name` | The artifact name |

`tryRecordProcessedArtifact` inserts that identity with `confirmed=false`. Its conflict clause preserves the existing confirmation value and returns it. The method returns true whenever the returned confirmation value is not exactly true. [ING090-C06, C07](evidence/rea-ingestion-v0.9.0.json)

| Returned database state | Admission result | Source-derived interpretation |
|---|---|---|
| Newly inserted, unconfirmed | `true` | Processing is permitted |
| Existing, unconfirmed | `true` | Processing is still permitted |
| Existing, confirmed | `false` | Processing is skipped |

This truth table assumes the normal row shape requested by the SQL. The optional-chain expression also yields true if no row is present; the reconstruction does not invent a database scenario that normally produces that result. [ING090-C07](evidence/rea-ingestion-v0.9.0.json)

The distinction between a pending record and exclusive ownership matters. Two processors can each encounter the same unconfirmed identity and each receive permission to continue under this API. The SQL can serialize access to its conflict row without making the resulting boolean an exclusive claim. Preventing simultaneous application therefore requires another coordination mechanism. Its presence or absence in the complete product is unknown. [ING090-C08](evidence/rea-ingestion-v0.9.0.json)

`confirmProcessedArtifact` separately sets confirmation true for the same identity while it is still false. It awaits the update, checks no affected-row count, returns no application result, and accepts no transaction parameter. The recovered model declares the six fields including `_id` and `confirmed`; it does not recover the caller's confirmation predicate. [ING090-C06, C09](evidence/rea-ingestion-v0.9.0.json)

Two migration wrappers call SQL resources for the applied-artifact table and run-barrier table. Neither referenced SQL basename appears in the supplied archive inventory. Consequently, the conflict target above is an observed query contract, not a separately verified deployed unique constraint. The DDL's indexes, foreign keys and defaults remain unavailable. [ING090-C10](evidence/rea-ingestion-v0.9.0.json)

## 4. What run barriers record

The recovered API can append one barrier with `recordRunBarrier`, or insert one row for each topic supplied to `releaseRun`. Both paths catch the selected PostgreSQL foreign-key violation and return; other failures are rethrown. The methods take their topic inputs from a caller. They do not compute the expected topic set themselves. [ING090-C11](evidence/rea-ingestion-v0.9.0.json)

Retrieval joins the run job to barrier rows, orders the aggregate by barrier `_id`, and returns the job action together with the log. No result becomes an action of null and an empty barrier list. Cleanup deletes rows only when their associated job is done and their recorded timestamp precedes the supplied cutoff; it returns distinct affected run IDs. [ING090-C12](evidence/rea-ingestion-v0.9.0.json)

The type vocabulary is `done`, `error` and `canceled`. Comments describe an append-only log, redelivery rows and folding against an expected set. These comments provide design intent; the newly selected API provides the write/read operations. The missing consumer or finalizer's decision rule remains missing. A barrier row, an artifact confirmation and a successful model transaction are therefore three separate facts in this reconstruction. [ING090-C13, C29](evidence/rea-ingestion-v0.9.0.json)

## 5. The separately recovered on-prem writer

`onPremDeviceMessage` is exported by the update-device package. It calls the validation wrapper, then handles an `ok` message by invoking `updateDevice` unless `skipSavingController` is set. Its `error` branch performs no write. The validation call and its returned-value handling are examined in the validation chapter; successful function return is not assumed to prove validation or complete persistence. [ING090-C14](evidence/rea-ingestion-v0.9.0.json)

The routine may recursively process access points from a controller message. It passes an AP-specific validated message and optional parent device, uses a lock key built from snapshot key and AP serial, and requests concurrency 20. That is the call-site concurrency setting; the selected source does not qualify the lock provider's deployment-wide scope. Both the AP handler and outer routine catch failures and log them. If error formatting and logging return normally, an underlying writer rejection can become a resolved outer promise. A caller must understand that behavior before treating resolution as completed ingestion. The missing event consumer's treatment is unknown. [ING090-C15, C16](evidence/rea-ingestion-v0.9.0.json)

Before creating a device, `updateDevice` returns null for selected collection-only context cases: global virtual-system discovery, Checkpoint VSX without a current context, and FortiGate context discovery. Otherwise it awaits the device writer and creates two separate loader closures: one with the device added to its parameters, and one with the base parameters. [ING090-C17, C18](evidence/rea-ingestion-v0.9.0.json)

### Five ordered writer waves

| Wave | Selected examples from the recovered array | Established ordering |
|---|---|---|
| 1 | L3/L2 interfaces, AAA, VRFs, certificates, cloud subnets and other base records | Runs after device creation/reuse |
| 2 | Cloud private links | Runs after the first wave resolves |
| 3 | Cloud network interfaces | Runs after the second wave resolves |
| 4 | Neighbors, ARP, routes, ACLs, VLANs and several extensions | Runs after the third wave resolves |
| 5 | STP, CEF, MAC and IGMP-related work | Runs after the fourth wave resolves |

Each wave is an awaited mapping call. This establishes ordering between waves; most imported writer bodies remain outside the selected slice. Within a wave, the concurrency value is configurable. The constants declare string-zero environment defaults, and the reused mapping helper treats **numeric zero** as serial execution, positive infinity as `Promise.all`, and other values through Bluebird's mapping implementation. The imported decimal parser is not closed here, so the exact numeric-zero branch is stronger evidence than an unqualified claim about arbitrary runtime settings. [ING090-C18, C19](evidence/rea-ingestion-v0.9.0.json)

### Record identity and replay behavior differ

| Record path | Identity / write behavior observed | Practical boundary |
|---|---|---|
| Device | Query by snapshot and serial; create only when absent; otherwise return existing device | This function does not update an existing device record |
| L2 interface | Query by snapshot, device and name; create for zero matches, reuse for one, reject multiple | Query-before-create is not proof of a uniqueness lock |
| Neighbor | Local interface becomes `_from`; supplied `l2Void` becomes `_to`; bulk insert | Remote peer resolution is still open |
| VLAN | Snapshot, device and VLAN ID form requested conflict columns; conflict action is ignore | Actual supporting DB constraint is not recovered |

Sources: [ING090-C20, C22, C25, C26](evidence/rea-ingestion-v0.9.0.json).

The device writer concurrently awaits its device lookup and inventory-update helper, then emits `device-saved` only after creating a new device. It can also insert an AP parent edge. The implementation of the inventory provider is a separate boundary. [ING090-C20](evidence/rea-ingestion-v0.9.0.json)

The L2 writer combines interface data with optional name-matched enrichments, uses name plus device ID as its loader identity, and includes snapshot ID in the record. It awaits that record before calling the counter writer with the resulting hash. The loader strips counters out of the model record and requests object replacement semantics for an update. This closes the visible separation between interface and counter calls, without claiming the omitted counter implementation or every transformation is reconstructed. [ING090-C21, C22](evidence/rea-ingestion-v0.9.0.json)

The neighbor writer's placeholder target is especially relevant to reconstruction scope. Saving an observed neighbor record is an earlier step than resolving a remote endpoint and calculating topology. The selected code proves the former and leaves the latter open. [ING090-C25](evidence/rea-ingestion-v0.9.0.json)

## 6. DataLoader key discrepancy, with a bounded interpretation

The key helper reads snapshot ID and device serial from `item.params`. The loader invokes that helper with collection and unique-record fields only, omitting `params`. On that call, both lookups are undefined, and the resulting key has the shape `undefined_<collection>_<uid hash>`. This is a concrete source-level mismatch, independently checked by the reviewer. [ING090-C23](evidence/rea-ingestion-v0.9.0.json)

The rest of the implementation limits its interpretation. Every loader factory creates a new cache. The unique-record object still contributes to the key, frequently including device identity. The get/update callbacks still receive the factory's captured parameters. The mismatch therefore broadens the intended lock prefix, but it does not by itself establish that one device reads another device's cached value. No race, performance impact or incorrect database record was observed. [ING090-C24](evidence/rea-ingestion-v0.9.0.json)

## 7. Transactions and restart reasoning

The model implementation adds an explicit transaction when one is supplied. Its bulk-create method returns immediately for empty input. For nonempty input, it splits records into chunks and runs the insertion callback inside a new Knex transaction unless the caller supplies an existing one. This is meaningful atomicity for that call's insertion work. It does not establish atomicity for all device writers together. [ING090-C27](evidence/rea-ingestion-v0.9.0.json)

On the ordinary query path, the raw query implementation selects its explicit transaction option or the Knex handle. Its cancellation-aware path uses the same selection. There is also a guarded-read branch: it can enter an access-control scope and recurse with that scope's transaction. Admission and confirmation provide no query options, so they use the default `guarded=false` path and supply no explicit transaction. The selected updater neither opens nor passes one common transaction through all writer waves, and the selected device, interface, neighbor and VLAN calls do not carry one. The recovered source therefore does not establish a shared commit boundary around artifact admission, all model writes and confirmation. [ING090-C28, C29](evidence/rea-ingestion-v0.9.0.json)

The following are conditional static scenarios, not observed fault tests:

| Scenario | What the recovered pieces permit us to say | Missing evidence |
|---|---|---|
| Redelivery after confirmation | The admission expression returns false for that confirmed identity | Who acknowledges or skips the event |
| Redelivery while still pending | The admission expression returns true again | Consumer serialization, locking and offset handling |
| Failure between separate writer calls | A transaction inside one bulk call does not prove rollback of earlier independent calls | Actual caller transaction and deployed failure behavior |
| Writer failure reaches the on-prem catch | It can be logged and converted to normal resolution | Whether any consumer incorrectly treats resolution as complete |
| Retry reuses partly present records | Device reuse, L2 comparison/update, VLAN ignore and neighbor insertion differ | Uniform idempotence across all tables and later topology steps |

Sources: [ING090-C07–C09, C16, C27–C30](evidence/rea-ingestion-v0.9.0.json).

These scenarios explain why an event producer, pending marker, file URI, bulk-write transaction and confirmation flag cannot be collapsed into one exactly-once claim. They also give an independent reconstruction concrete review questions: what owns application, what coordinates duplicate work, what success means, and what can be safely retried. Any answers implemented by Atlas are authored design choices until their corresponding recovered call paths are established. [ING090-C02, C08, C29, C30](evidence/rea-ingestion-v0.9.0.json)

## 8. Source-review loop and remaining gaps

An independent reviewer read the source bytes against five predeclared questions: pending admission versus ownership, exception propagation, wave concurrency, neighbor endpoint resolution and cache scope. The review confirmed the boolean truth table, the logging-dependent resolved-promise behavior, the placeholder neighbor target and the per-factory cache boundary. It required the concurrency statement to separate the literal default, the numeric-zero helper branch and the unclosed decimal parser. A further direct review of transaction claims required two repairs: bulk insertion opens its local transaction only for nonempty input, and the raw query's guarded branch can supply a scoped transaction even though admission and confirmation do not request it. The corrected statements and source anchors are retained. [Review metadata](evidence/rea-ingestion-v0.9.0.json)

The complementary review of storage claims read the provider, key normalizer, registry, reader and adapter directly. It accepted the bounded flushing, copy/delete and lifecycle inferences, while correcting “filename contains no attempt suffix” to “the helper does not append an attempt suffix”: an incoming identifier could already contain one. Both the challenge and repair are retained. This is an evidence correction, not a measured runtime defect. [Review metadata](evidence/rea-ingestion-v0.9.0.json)

The remaining gaps are specific:

- The Platform consumer, artifact URI acquisition, callback dispatch and offset/confirmation ordering.
- The caller of admission, confirmation and barrier APIs, plus the expected-topic fold.
- The actual DDL and deployed unique constraints, defaults and foreign keys.
- The complete writer set, counter persistence, placeholder resolution and final topology calculation.
- The external lock implementation, decimal parsing, runtime environment values and database/broker behavior.
- Original carrier and source-map bytes needed to rederive exact shipped-build identity.

The [metadata-only evidence receipt](evidence/rea-ingestion-v0.9.0.json) contains the source paths, SHA-256 values, line anchors, canonical REA module identities, retained-parent identities, view hashes, search bounds, claim classifications and review outcomes. The full evidence bundles and recovered source bodies remain outside the public repository.
