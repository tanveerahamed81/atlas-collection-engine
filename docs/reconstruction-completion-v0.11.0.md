# v0.11 completion reconstruction: job planning and snapshot state

This pass recovers a substantive part of the work after collection: the job plan, its settings and priorities, the creation-time check used for topology, and the snapshot state presented to clients. It also identifies the precise source boundaries that still separate collection completion from a finished topology model. The expected-topic calculation, barrier fold, concrete Kafka runner and final topology job remain unresolved. [COM110-C01–C28](evidence/rea-completion-v0.11.0.json)

The result is a more precise reconstruction of completion, with several different facts kept separate:

| Fact | What the selected source establishes |
|---|---|
| Collection status mapping | A successful input maps to `finishing` / `run` in a callable helper |
| Work after collection | A method schedules topology, optional labels and configurable follow-up jobs |
| Queue selection | PostgreSQL selectors choose eligible rows by priority and schedule time |
| “Topology already run” | A predicate checks whether a topology job was **created** at or after the latest discovery/load job |
| Snapshot presentation | A reader derives client-facing state and sometimes substitutes displayed status |
| Broker handling | A base-job Rabbit callback acknowledges before invoking its supplied handler |
| Final completion | The barrier fold and topology executor are still missing from the recovered connection |

Sources: [COM110-C01, C03–C18, C23–C27](evidence/rea-completion-v0.11.0.json). These are static source observations. No recovered module, vendor SQL, broker operation or appliance process was executed.

## Evidence and review scope

The original archive and authoritative source index were restored with their recorded digests. Before new searches, all **16,913 indexed bodies / 35,456,999 bytes** were checked against their indexed byte counts and SHA-256 values. The fresh search began with snapshot status, coordinator, task and dependency shapes; it did not merely repeat the previous historical-alias search. Exact follow-up searches then tested the newly found helper, scheduler and completion dependency names. [Search receipts](evidence/rea-completion-v0.11.0.json)

One fresh REA 6.10.1 producer, using skill v63, analyzed **11 selected bodies / 96,903 bytes**. All eleven have complete syntax coverage with zero syntax errors, parse failures, skipped files or invalid UTF-8 results. Examination is complete for ten files; `services/collect.ts` has a semantic alias-selection limit at 512. The snapshot model also retains dynamic/returned-reference uncertainty. Overall application coverage is **partial**, semantic coverage **unknown**, and **3,374 semantic unknowns** remain. These are coverage counts, not defect counts. [COM110-C28](evidence/rea-completion-v0.11.0.json)

Two retained-reference pages exhausted all 168 module-role rows. The eleven canonical `source-module` identities were selected and their hashes checked; seven exact module views were read from that parent. Three unchanged PostgreSQL/Kafka sources reuse their exact v0.9 parent and have three new views from that retained parent. Analysis-role nodes and canonical source-module nodes are distinct identities. The public receipt includes source IDs, original-index attribution, parent/module IDs, line ranges, byte offsets and exact byte-slice hashes. The recovered bodies and complete REA bundles remain outside the public repository. [Evidence receipt](evidence/rea-completion-v0.11.0.json)

## 1. Successful collection still has a finishing state

`getCollectStatus` is a small, complete mapping whose result can be stated exactly:

| Input status | Returned `status` | Returned `finishStatus` |
|---|---|---|
| `done` | `finishing` | `run` |
| `canceled` | `canceled` | `canceled` |
| Any other input | `error` | `error` |

The helper does not itself write a snapshot. Its adjacent comment assigns the final `done` transition to topology calculation and explains the need to avoid presenting collection as finished while topology is still running. The mapping is executable source; the topology ownership statement is documented intent. No caller of this helper is recovered by the literal searches in this pass. [COM110-C01, C02, C23](evidence/rea-completion-v0.11.0.json)

The model types also keep separate fields for the snapshot’s `status` and `finishStatus`. Job records separately declare `done`, `status`, `startedAt` and `finishedAt`. The functions below inspect different subsets of those fields. Those declarations do not create a database invariant that makes every representation agree. [COM110-C27](evidence/rea-completion-v0.11.0.json)

## 2. The plan for work after collection

`JobCollection.schedulePostDiscoveryActions` provides the newly recovered scheduling policy. The following table describes **job creation requests and their assigned priorities**. It is not an execution trace.

| Requested job | Priority | Condition in this method |
|---|---:|---|
| Topology calculation | 3005 | Trigger action is not `changedSettings` |
| Calculate labels | 3004 | Trigger is not `changedSettings` and `ENABLE_LABELS` is enabled |
| Load graph cache | 3003 | `graphCache` is not disabled by the effective action selection |
| Save historical data | 3002 | `historicalData` is not disabled |
| Generate report | 3001 | `intentVerification` is not disabled |

Topology is requested first, before snapshot settings are read. The `scheduledFromNewDiscovery` argument is calculated from the conjunction of the `discovery` trigger and the supplied `fromNewDiscovery` flag. The topology scheduling helper passes the trigger action into job arguments, marks the job non-cancellable and stoppable, and calls the shared job-creation method. [COM110-C03, C06](evidence/rea-completion-v0.11.0.json)

### Supplied action filters override the snapshot disable list

After the optional topology request, the method awaits snapshot settings. The selected settings reader obtains settings from the first loaded snapshot record and returns them after optional vendor-API merging/filtering. It assumes that first result exists; this pass does not demonstrate the runtime database result. [COM110-C05](evidence/rea-completion-v0.11.0.json)

For the three configurable actions, the effective selection is precise:

| Call input | Selection used for graph cache, historical data and report |
|---|---|
| No action filter; no disable list | All three are enabled |
| No action filter; snapshot has a disable list | The snapshot list is used |
| Supplied nonempty action filter | The filter is an allow-list; actions outside it are disabled, regardless of the snapshot disable list |
| Supplied empty array | All three configurable actions are disabled |

An empty array is truthy in the tested branch, so it takes the supplied-filter path. This filter does not control the separate topology and labels conditions. With a non-`changedSettings` trigger, an empty filter can therefore still request topology and, if its flag is enabled, labels. A `changedSettings` trigger skips both of those requests. [COM110-C04, C06](evidence/rea-completion-v0.11.0.json)

When intent verification is disabled, the method makes a different awaited call: it asks the report-result model to set all reports for the snapshot to numeric status `2`. The meaning and implementation of that numeric status are not recovered in this slice, so the reconstruction retains the value without assigning a broader product meaning to it. [COM110-C07](evidence/rea-completion-v0.11.0.json)

### Scheduling is a sequence of separate awaits

The method awaits each scheduling call in sequence. No shared transaction or rollback is visible around the complete set. The initial topology request can resolve before a subsequent settings lookup or job request rejects. This gives a concrete source-level partial-failure scenario; it does not establish an observed incident or prove that every possible external transaction owner is absent. [COM110-C08](evidence/rea-completion-v0.11.0.json)

The shared creation method prepares defaults such as `done: false`, `status: scheduled` and null start/finish times, then spreads caller data over them. It checks for an existing row using `args`, `action`, `cronData`, `status` and `vCollectId` before insertion. It then emits creation, logs and returns. Caller data may override the defaults, and the read-before-insert check is not a demonstrated uniqueness constraint or concurrency lock. [COM110-C09](evidence/rea-completion-v0.11.0.json)

## 3. Priority selection does not close worker ownership

The selected source wiring binds the dependency container’s API provider from `getDataProvider('api')`. Job methods delegate their next-job requests to that injected provider, and the container rejects a missing or null binding. This describes the initializer and its accessors; invocation by a deployed process is not observed. [COM110-C12](evidence/rea-completion-v0.11.0.json)

The reused PostgreSQL selectors establish the queue query predicates:

| Selector | Eligibility | Order and result |
|---|---|---|
| `getNextJob` | `done` is false, `scheduledAt` is strictly before the supplied current time, and action is outside the caller’s exclusion array | Priority descending, then schedule time; at most one row |
| `getNextParallelJob` | `done` is false, `scheduledAt` is strictly before current time, and action is in the caller’s parallel-action array | The same ordering; at most one row |

Neither selected query requires `status = scheduled`. Neither method visibly reserves the selected row with an update or explicit row lock. The recovered methods therefore establish selection policy, while worker claims, loop serialization and distributed ownership remain outside this closure. The scheduler comment says the jobs run serially by descending priority; the queries alone do not prove that execution policy. [COM110-C13](evidence/rea-completion-v0.11.0.json)

The five priority assignments are useful evidence of intended ordering: topology before labels, then graph cache, historical data and reports. They do not establish that each earlier job succeeded before the next job started. An independent implementation still needs an explicit choice about dependencies, failures and retries. [COM110-C03, C06, C08, C13](evidence/rea-completion-v0.11.0.json)

## 4. “Topology already run” means a job was created

`hasTopologyCalculationRunSinceLastLoad` fetches the snapshot’s discovery, load and topology jobs. It finds the greatest `createdAt` among discovery/load jobs, using zero as a lower bound, and asks whether any topology job was created at or after that value. [COM110-C10](evidence/rea-completion-v0.11.0.json)

The predicate does not check `status`, `done`, `startedAt` or `finishedAt`. A topology job can satisfy it while merely scheduled, or after an unsuccessful attempt. Its name and explanatory comment must therefore be read alongside the actual predicate. It is a creation-history check, not evidence of successful topology calculation or exactly-once execution. [COM110-C10, C27](evidence/rea-completion-v0.11.0.json)

One real caller is recovered: the snapshot reader exposes `topologyCalculationAlreadyRun` for snapshots whose stored status is `canceled`. This closes the presentation path for that field. It does not recover the manual topology-trigger handler or prove that a backend admission check uses the same function. [COM110-C11](evidence/rea-completion-v0.11.0.json)

## 5. Snapshot state is a projection of jobs and stored status

The API method named `getRunningJobs` uses `NOT done AND status <> 'scheduled'`; its predicate is broader than `status = running` and does not admit a null status through that comparison. The snapshot reader filters those rows to one snapshot, chooses the first job outside the declared parallel-action list as its state job, and separately sets the `running` boolean if any of the snapshot’s jobs actually has status `running`. [COM110-C14](evidence/rea-completion-v0.11.0.json)

The state function then uses this precedence:

| Matching state job or stored status | Derived state |
|---|---|
| Snapshot-load job | `loading` |
| Snapshot-unload job | `unloading` |
| Discovery job | `discovering` |
| No earlier match; stored status is `finishing` | `loading` |
| No earlier match; stored status is `unloaded` | `unloaded` |
| No earlier match; another truthy stored status | `loaded` |
| No earlier match and no stored status | Throws |

This is a reader-side state function. In particular, the display of `loading` for `finishing` does not itself advance the model. [COM110-C15](evidence/rea-completion-v0.11.0.json)

The returned status has another presentation rule: for an unloaded snapshot it substitutes `finishStatus`, defaulting a nullish finish status to `done`. Other stored statuses pass through, and `finishStatus` is also returned as a separate field. A displayed status is therefore not always the stored status. [COM110-C16](evidence/rea-completion-v0.11.0.json)

Each snapshot projection has a catch that logs an error and returns the previous accumulator. If logging completes, a failed projection can omit that snapshot from the result. That is a conditional source path, not a reproduced missing-row incident; a logger failure can still escape. [COM110-C17](evidence/rea-completion-v0.11.0.json)

## 6. The Rabbit callback is a separate acknowledgement boundary

`AbstractJob.attachRabbitListener` supplies a small callback with clear ordering. Null messages return immediately. For a non-null message, it calls `channel.ack` **before** entering the `try` that awaits the supplied handler. Handler rejection reaches a catch that emits an `error` event. [COM110-C18](evidence/rea-completion-v0.11.0.json)

Two conditional consequences follow directly from that placement. If acknowledgement throws, the handler is not reached and this catch does not handle that throw. If error-event emission itself throws, another local catch does not absorb it. Actual broker acknowledgement and listener behavior are not measured. This helper must also remain distinct from the missing Kafka runner and offset policy. [COM110-C19, C26](evidence/rea-completion-v0.11.0.json)

The base class’s `clean` method awaits listener removal. Its default `stop` emits `done` and returns a resolved promise; those bodies do not show a database terminal-state write, a run barrier or an outstanding-handler drain. Subclasses and external listeners may add such behavior, so the base methods do not define the whole lifecycle. [COM110-C20](evidence/rea-completion-v0.11.0.json)

## 7. The remaining coordinator gap has concrete names

The new sources expose five explicit missing module targets. The imports themselves are extensionless; the table shows their exact stems relative to the Kafka directory:

| Imported stem under `packages/backend-shared/src/lib/kafka/` | Where its name is retained |
|---|---|
| `dataProducingScenario` | Type import and constructor dependency in `AbstractJob` |
| `deviceDeleteCompletionEmitter` | Type import and constructor dependency in `AbstractJob` |
| `jobCompletionEmitter` | Type import and constructor dependency in `AbstractJob` |
| `snapshotCompletionEmitter` | Type import and constructor dependency in `AbstractJob` |
| `eventLogConsumer` | Type import and dependency-container accessor |

The first four are type-only imports; the constructor receives dependencies rather than constructing their implementations. The dependency-container comment describes a worker that builds the event-log consumer after Redis and completion emitters, then binds it before starting the job loop. This is valuable intended-lifecycle information, but the concrete bootstrap, scenario list and emitter implementation remain absent. [COM110-C21, C22](evidence/rea-completion-v0.11.0.json)

Exact logical-path checks tested `.ts`, `.js`, `.mjs`, `.cjs` and `.tsx` as candidate extensions for those stems and found no matching indexed path or archive-member suffix. These searched filenames do not establish the missing modules’ actual extensions. Fresh indexed searches found `getCollectStatus` and `schedulePostDiscoveryActions` only at their definitions, and the four named completion/scenario types only in `AbstractJob`. [COM110-C23](evidence/rea-completion-v0.11.0.json)

The expanded follow-up also checked all **2,117 UTF-8 non-indexed outer members / 168,760,107 bytes**, plus all seven members of the embedded ZIP. It found no additional matching helper, scheduling, completion/scenario, expected-topic or topology-calculation body under the recorded terms. This remains a bounded search result: aliases, generated dispatch, a differently named implementation or omitted carrier material can evade it. [COM110-C24](evidence/rea-completion-v0.11.0.json)

The previously recovered barrier API still accepts caller-supplied topics and attempts their insertion. Both write methods catch the selected foreign-key-violation code and return: a resolved promise can therefore follow a failed insertion without recording its barrier. Other errors are rethrown. Retrieval returns ordered log rows plus job action; no returned row becomes a null action and an empty barrier list. Its comments describe folding against an expected set, but this pass does not produce that executable fold. The generic Kafka wrapper still awaits an application-supplied batch callback, without establishing the missing registration and commit policy. Neither new scheduling source nor the Rabbit helper supplies the historical consumer’s missing same-build binding. [COM110-C25, C26](evidence/rea-completion-v0.11.0.json)

## Source-review loop and reconstruction decisions

The predeclared review questions were whether priorities prove execution order, how an empty or supplied action filter behaves, whether topology history implies success, whether scheduling is atomic, where Rabbit acknowledgement sits relative to its catch, and whether presentation code proves a finalizer caller. An independent reviewer checked all 28 claims, 42 byte-slice anchors and 14 source memberships, and independently reproduced the indexed search results for twelve terms. [Review metadata](evidence/rea-completion-v0.11.0.json)

The review required three precision repairs: barrier insertion can resolve after a caught foreign-key violation without recording the requested row; the coordinator imports identify extensionless stems, with file extensions treated as search candidates; and the running-job SQL inequality does not admit a null status. All three findings were closed after source re-reading and revision. The final review reports no open findings within this scope, while preserving the unresolved coordinator and runtime boundaries. [Claim ledger and review outcome](evidence/rea-completion-v0.11.0.json)

For an independent engine, these sources justify separate collection, model-processing and presentation states. They also motivate explicit policies for partial scheduling, job ownership and failed dependencies. Those implementation choices must remain authored decisions until the missing coordinator, topology job and barrier fold are established. A job’s creation, a queue selector’s result, a helper’s `done` event and a client-facing status are individually useful facts; none by itself closes final snapshot completion. [COM110-C01–C27](evidence/rea-completion-v0.11.0.json)

### Source navigation

| Source ID | Selected source | Principal anchors |
|---|---|---|
| `SRC-COM01` | Backend job helpers | 396–411: status mapping and adjacent intent comment |
| `SRC-COM02` | Abstract job | 15–18, 38–47: completion dependencies; 81–92: clean/stop; 129–149: Rabbit callback |
| `SRC-COM03` | Job collection | 109–168: creation; 214–230: delegation; 555–574: topology history; 642–665, 746–834: scheduling |
| `SRC-COM04` | Snapshot model | 468–497: state mapping; 518–657: client projection |
| `SRC-COM05`, `SRC-COM06` | Parallel-job and configurable-action declarations | Exact vocabularies used by selected methods |
| `SRC-COM07`, `SRC-COM08` | Job and snapshot model types | Separate status, completion and timestamp fields |
| `SRC-COM09`, `SRC-COM11` | Dependency container and binding function | Consumer intent, getters and API provider binding |
| `SRC-COM10` | Collection service | 43–77: snapshot-settings acquisition |
| `SRC-COMR01` | Reused PostgreSQL API provider | 324–406: job selectors; 2121–2199: barrier write/read |
| `SRC-COMR02` | Reused API types | 208–232: barrier vocabulary and intended fold |
| `SRC-COMR03` | Reused generic Kafka consumer | 61–78, 144–179: configuration and delegated batch handling |

Complete logical paths, hashes, original-index attribution, REA identities and byte-slice receipts are in [rea-completion-v0.11.0.json](evidence/rea-completion-v0.11.0.json).
