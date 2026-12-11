# Publication, acknowledgment, completion and restart

## Result and boundary

The recovered collection path has several independent completion points: local worker retirement, artifact write, Rabbit publication confirmation, input-message ACK, Tasker bookkeeping, Kafka run barrier and downstream application. They cannot be collapsed into a single “collection succeeded” flag. The selected source explicitly separates Discovery from downstream Platform ingestion. A successful producer-side barrier therefore does not establish that the final graph or inventory model has been applied. [PUB-02, PUB-05, PUB-07–13, PUB-18–21]

This reconstruction covers 22 recovered JavaScript/TypeScript files. It is a static, source-backed reconstruction; recovered application code was never executed and no network devices were contacted. It deliberately stops before the downstream Platform ingestion implementation. The separate Atlas implementation is compared against repository commit `287aa642143012d244f599e34c1cb3c8b8f809d3` (v0.7.0), so ongoing v0.8 changes cannot silently change the baseline comparison.

## Evidence receipt

The source archive SHA-256 is `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. The recovered source index has 16,913 entries and SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. The archive and local index bytes matched. Each of the 22 selected local files matched its archive member and indexed source SHA-256; the source-map/carrier declarations in the index were not independently rederived because the corresponding carrier/map bytes were outside this pass.

REA 6.10.1 analyzed the selected inert source files through its supported installed CLI. The full retained parent Evidence is:

`ev_4a871adb9c46c0c66aa90d1b4cb97880d7e9b4d0268ee394025a9fcfe4168a75`

| Measure | Observed result |
|---|---:|
| Selected / parsed sources | 22 / 22 |
| Selected text bytes | 291,958 |
| Visited AST nodes | 30,969 |
| Findings | 571 |
| Invalid UTF-8 / parse failures | 0 / 0 |
| Complete syntax/examination | 22 / 22 |
| Semantic unknowns | 11,412 |
| Application graph coverage | Partial |
| Semantic coverage | Unknown |
| Graph truncation | None reported |

One fresh producer call retained the complete 38,697,466-byte Evidence. Ten explicit analysis-view calls reused that parent: a module page, a complete reference view and eight exact source-module views. Twenty-two `source-module` identity nodes were reconciled to the selected source paths/hashes. The reference view's 415 rows include unresolved references and are **not** 415 analyzed source files.

A literal feature trace for the artifact-message routing key returned `no-match`: Evidence `ev_9d35ad145a61ee769c85671396eb4da1f03e29d93cb459a80fb17788c2613b78`, zero matched seeds and zero traced paths. The literal occurs in the selected worker and Tasker sources. This is an explicit analyzer limit, not evidence that the feature is absent. The ordering below comes from manually checking the identified source methods and callers; REA identities and syntax observations support their provenance without upgrading an incomplete semantic graph into a runtime proof.

The [public metadata receipt](evidence/rea-publication-v0.8.0.json) contains source hashes, exact line ranges, source-module IDs, view IDs, complete-parent hash/size and the bounded trace result. Source bodies and full graphs remain private.

## Observed worker-to-Tasker sequence

```mermaid
sequenceDiagram
    participant Q as Rabbit input
    participant W as Worker
    participant S as Artifact store
    participant T as Tasker
    participant K as Kafka producer
    Q->>W: Device task
    W->>W: Redelivery decision and cache record
    W->>W: Process device and retire local pool item
    alt Result is ok
        W->>S: Await artifact write
        S-->>W: Artifact URI
    end
    W->>T: Publish artifact/status notification
    Note over W,T: Rabbit confirmation or buffered/failed branch differs
    W->>Q: Attempt original input ACK
    alt Tasker receives ok artifact
        T->>K: Await artifact-created send
        T->>S: Read artifact for discovery expansion
    end
    T->>T: Update task, then cache confirmation
    Note over T: Consumer attempts Rabbit ACK in finally
```

The drawing shows logical message flow and observed await order, not a measured deployment topology. The worker-to-Tasker publication is another Rabbit exchange/queue boundary; the Kafka producer is separate. [PUB-05, PUB-07–12]

### Admission, redelivery and dead letters

The worker's message pool uses a local mutex and an in-progress flag. Replacing a message for an existing key preserves that flag. Admission marks it in progress before emitting the callback, and the callback's `done` operation removes the local record and returns the Rabbit message. That local retirement happens before result publication in the normal worker path. It does not acknowledge the broker or prove artifact durability. [PUB-02, PUB-05]

The cache record is scoped to collection and task. In-progress records have a 24-hour TTL; processed records have a 12-hour TTL. For a redelivered or dead-lettered message, a newer stored attempt means ACK the stale input, an older stored attempt means process the incoming attempt, and equal or unknown attempt counts use the record's status: processed means ACK, other status means reject. If either attempt count is absent, comparison treats them as equal. A missing record/status means process. [PUB-03]

The reject branch removes the pool item, calls reject with requeue disabled, then updates the cache's redelivered marker. Queue declarations route the durable worker queue into a dead-letter exchange and give the durable dead-letter queue a five-minute message TTL before routing back to discovery. These are declared retry mechanics; actual broker enforcement and policy overrides were not observed. Neither local mutex use nor separate cache get/set calls proves atomic ownership across workers. [PUB-04; U-PUB-04, U-PUB-06]

### Artifact persistence and result publication

For an `ok` result, the worker constructs the snapshot path, validates the artifact contract, writes the artifact, receives the URL and includes that URI in the notification. Other statuses do not enter that success-artifact write branch. The storage helper clones/transforms the result and awaits `writeJson`; its errors propagate. The underlying storage provider is not in the selected scope, so the awaited write establishes source-level sequencing but does not establish fsync, atomic replacement or crash durability. [PUB-07; U-PUB-02]

The artifact validation branch is permissive: it logs a failed validation result without throwing. Calling the validator therefore cannot be treated as an acceptance gate in this path. [PUB-06]

The Rabbit helper creates confirm channels. With a live connection it publishes compressed JSON and awaits publisher confirmation before returning true. With no connection it places the notification in an in-memory buffer and returns false. The worker awaits that helper but does not inspect its boolean. On an exception it converts the notification to error status and tries again; a second publication exception is logged and swallowed. The caller can consequently reach its original-input ACK site after a buffered result or a swallowed failure. Whether the ACK actually succeeds depends on the runtime channel state. This is a concrete static failure path, not a demonstrated production-loss incident. [PUB-08, PUB-09]

### Tasker and downstream ingestion

For an `ok` artifact, Tasker first awaits the Kafka artifact-created notification. It then enters a separate try block. For non-cloud/non-AIM artifacts it reads the URI, saves newly discovered tasks, updates existing prefixes and calculates additional prefixes. It also writes the task's status and publishes task-update events. Failures in that later block cause an error task update. Its finally invokes the cache delivery-confirmation helper. [PUB-10, PUB-11]

The cache helper refuses to mark a newer attempt processed from an older result. Otherwise it writes processed with the 12-hour TTL. This is redelivery bookkeeping. The selected task status UPDATE itself is scoped by task ID and snapshot ID and does not include an attempt-count predicate. That bounded absence does not rule out other guards or constraints elsewhere. [PUB-11, PUB-14]

The outer Rabbit consumer ACKs in a finally block even if decompression or processing raises. The initial Kafka notification happens before the inner try/finally; a failure there skips inner delivery confirmation while the outer ACK remains reachable. Thus Rabbit ACK, cache processed state and successful Kafka event publication are distinct observations. [PUB-12]

The selected source explicitly says database ingestion moved from Discovery/Updater to Platform. Its comment explains that downstream ingestion errors no longer affect Discovery. The applied-artifact model declares a separate confirmed field, but its declaration is not proof of any actual consumer commit. The downstream consumer, migration SQL, deduplication strategy and graph/model apply transaction remain unknown here. [PUB-13, PUB-25; U-PUB-03]

## What “finished” means

| Boundary | What the selected code establishes | What it does not establish |
|---|---|---|
| Pool `done` | Local item removed; Rabbit message returned | Artifact persisted or broker ACKed |
| Awaited `writeJson` | Selected storage helper returned | Filesystem durability or downstream use |
| Rabbit confirm | Connected producer awaited publisher confirmation | Tasker processed it or Platform applied it |
| Worker input ACK | Worker attempts removal of original input after helper returns | Confirmed result notification on every branch |
| Tasker input ACK | Consumer finally attempts ACK | Task update, cache confirmation or downstream apply succeeded |
| Cache processed | Delivery-confirmation bookkeeping, with attempt comparison | Artifact ingestion committed |
| Run completed flag | Topic stops admitting local sends | Barrier successfully reached Kafka |
| Run barrier | Producer's completion event, after tracked sends settle | Every send succeeded or every device/model is complete |

These distinctions follow from PUB-02, PUB-05, PUB-07–12 and PUB-18–21. They are the main behavioral contract the reconstruction contributes.

### Collection completion predicate

Tasker checks separate task, scanner and trace work counts, DNS work, API-task fetching, pending errors, license permission and explicit stopping state. Scanner remaining work is clamped per row before aggregation, preventing overshoot on one row from canceling remaining work on another. An explicit stop updates pending task classes and marks cancellation. When the collection continuation predicate no longer holds, Tasker publishes a service stop, sets local finishing state and calls its finalization routine. [PUB-15]

That routine ACKs and clears the discovery-request message **before** namespace clearing, metadata publication and run barriers. Cache clearing errors are ignored. Errors in its statistics/metadata block wait five seconds and recursively retry. A missing run ID closes the producer without publishing barriers. Otherwise it completes the run and then awaits producer close. [PUB-16]

The completion status is error only when the snapshot is not canceled and its selected status is error. Cancellation can therefore produce a done barrier. Treat done as producer end-of-run status with the accompanying collection state, not unconditional proof of complete device discovery. [PUB-17]

### Run barrier and termination waits

RunEventPublisher registers send promises before the first await. Completion marks the selected topics closed before draining them, so new sends are dropped. It snapshots their pending sets, waits with `Promise.allSettled`, then sends the run-completed events. There is no extra timeout in that drain; the source delegates settlement to the producer's delivery timeout. [PUB-18, PUB-19]

All-settled is not all-successful. A rejected earlier send does not automatically alter the supplied completion status. If barrier publication itself rejects, the local completed flags remain set, so a later call filters those topics out. The local `isCompleted` result therefore proves closed admission only. [PUB-20]

Tasker requests `acks=all` and idempotent publication, and the selected producer passes acknowledgment/idempotence options to its SDK, awaits batch sends and optionally maps returned offsets. Those choices address producer behavior. They do not constitute downstream consumer-application acknowledgment, and the observed Tasker path does not establish an end-to-end transaction. [PUB-21]

Worker termination has different waits: cancel the listed consumers; if a prepare-exit listener exists, wait for an exit-now event with a 10-second timer; await selected storage cleanup and retry requests. Its Rabbit-close handler closes the local pool, whose close operation simply marks it closed and purges records under a mutex. Those functions do not establish a universal drain of all active device callbacks. Superclass exit behavior remains outside scope. [PUB-22, PUB-23]

The selected after-restart scenario updates ready/run/finishing snapshots to server-restarted and clears finish status. It marks interruption; it contains no resume sequence. Other recovery facilities are not disproved by this bounded observation. [PUB-24]

## Atlas implemented boundaries and proposed recovery

Atlas v0.7 uses a different local contract. It writes an immutable device artifact before accepting that result under a live lease/token check. Accepted-artifact state and newly discovered neighbors are committed in the same SQLite transaction. Finalization waits until no queued or leased work remains and treats an empty or degraded collection as partial. It does not implement the recovered distributed Rabbit/Kafka/Platform pipeline. [ATLAS-PUB-01, ATLAS-PUB-02]

There is a separate local publication boundary: collection state becomes terminal before the report is sealed. `seal` writes the report before writing the manifest. On first publication, a crash in between leaves an orphan report; the current resume policy deliberately rejects a report without a manifest. That is a bounded availability gap with conservative refusal, not evidence that already accepted artifacts are silently trusted or lost. [ATLAS-PUB-03]

### Implemented in Atlas v0.8

The v0.8 change adds derived interface observations and a separate XR identity-refinement result after existing collection, before immutable device-artifact acceptance. It does not add a Rabbit/Kafka publication pipeline or a downstream Platform ingester. The shared observation index binds inputs to the existing command/device attempt, and applicable partial or blocked derivations make the device result partial. The base fingerprint, collected facts and executed command plan retain their own fields. These are independent Atlas contracts, not recovered distributed behavior. See [`models.py`](../atlas_collector/models.py), [`provenance.py`](../atlas_collector/provenance.py) and the `_worker` integration in [`engine.py`](../atlas_collector/engine.py).

The new read-only explanation command verifies the saved report and manifest before presenting stored command/derivation decisions. It does not rerun current parsers on historical captures or connect to devices. Its verification is relative to the saved unsigned manifest; the queue database and downstream model ingestion are explicitly outside that manifest claim. See [`explain.py`](../atlas_collector/explain.py). The report-before-manifest publication boundary described above remains unchanged in this release.

### Future proposal, outside v0.8

A useful future Atlas improvement is a durable seal-intent record binding run/configuration/implementation identities, accepted artifact inventory, exact report digest and intended manifest. It would be written before report publication. Recovery could finish a missing manifest only after revalidating that complete intent and every referenced byte against terminal state, without another device connection. Legacy orphan reports without intent, modified evidence, changed identities, unexpected files, symlinks and conflicting manifests would remain refusal cases. This is an independent proposed improvement and **is not implemented in v0.8**.

That recovery policy needs dedicated fault injection before and after intent, report and manifest writes, plus altered-evidence, storage-error, concurrent-writer and supported-OS cases. Hash agreement still is not an authenticity proof against wholesale replacement of both evidence and manifest. The deeper source reconstruction supplies the distinction between collected, accepted, published and applied; it does not justify claiming that any one flag proves all four.

## Source and claim navigation

The metadata receipt lists each source ID's exact logical path, SHA-256, source-module node and REA parent. Claim anchors are inclusive one-based source lines. The full private claim ledger also retains the statement, inference class, scope and limitation per claim. The most useful starting points are:

| Source ID | Role | Key anchors |
|---|---|---|
| SRC-PUB02 | Local worker pool | 24–54, 143–205 |
| SRC-PUB03 | Worker publication and teardown | 271–483, 935–949, 2443–2507 |
| SRC-PUB04 | Rabbit helper | 431–444, 480–533 |
| SRC-PUB06 | Attempt comparison | 10–58 |
| SRC-PUB07 | Artifact write adapter | 56–89 |
| SRC-PUB09 | Tasker and stop ordering | 422–440, 927–1058, 1171–1191, 1554–1737 |
| SRC-PUB10 | Delivery confirmation | 24–50 |
| SRC-PUB11 | Run publisher/barrier | 118–221 |
| SRC-PUB15 | Kafka producer | 42–113, 161–181, 261–276 |
| SRC-PUB16 | Task database update | 31–60 |
| SRC-PUB17 | Outstanding work counts | 180–265 |
| SRC-PUB20 | Restart status update | 10–14 |
| SRC-PUB21/22 | Applied-artifact model and migration declaration | 5–20 / 11–18 |
