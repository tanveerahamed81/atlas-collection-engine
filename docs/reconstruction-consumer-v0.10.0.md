# Historical artifact application and the unresolved Platform handoff — v0.10.0

This pass recovers a useful artifact-application routine that was outside the source index searched in v0.9. Three retained historical JavaScript excerpts expose a `DataLoadingScenario`, an artifact-type table, and an on-prem handler. The scenario contains calls for pending admission, URI loading, schema validation, handler execution, and confirmation. **Its registration, event aliases, handler-table accessor, and broker acknowledgement owner remain unavailable.** The result is a more precise callable application boundary, not a verified end-to-end Platform pipeline for the indexed build. [CON100-C01–C03, C10, C12](evidence/rea-consumer-v0.10.0.json)

The [v0.9 ingestion chapter](reconstruction-ingestion-v0.9.0.md) correctly bounded its negative search to 16,913 indexed original-source bodies. This pass extends discovery to the archive's other members instead of repeating that search unchanged. It finds a historical caller of the admission and confirmation method names, while preserving the separate identity of the indexed SQL implementation and writer sources. No recovered vendor code, database, broker, or appliance was executed. [CON100-C01, C17–C19](evidence/rea-consumer-v0.10.0.json)

## 1. Evidence layers and provenance

| Evidence layer | What this pass establishes | What it does not establish |
|---|---|---|
| Indexed original sources | The existing source-index identities and previous SQL/writer analysis remain reusable | That those bodies are the exact originals of the historical API excerpts |
| Three historical excerpts | Exact retained bytes, hashes, source ranges, parsed syntax, and visible control flow | The missing surrounding bundle, runtime reachability, or installed-build identity |
| Historical extraction metadata | Recorded carrier identity and byte ranges for the selected excerpts | A new extraction from the original carrier, which is absent |
| Expanded archive search | A bounded inventory of symbol references and unavailable definitions | Absence of equivalent code in external packages, omitted carriers, or dynamic dispatch |

Sources: [CON100-C01–C03, C18, C19](evidence/rea-consumer-v0.10.0.json).

The supplied metadata attributes the excerpts to `./opt/ipf-api/index.js`, with recorded SHA-256 `c20e2e7eb62bbc68981889713cdac9d36d1d27b5c670def60c7d8499dd4baa30` and length **16,548,398 bytes**. An archived preparation script contains checks against that historical carrier and its selected ranges. This pass reads that script as evidence; it does not rerun it against an unavailable input. The present verification checks the retained excerpts against their recorded lengths and hashes. [CON100-C02](evidence/rea-consumer-v0.10.0.json)

The indexed `onPremDeviceMessage` source is associated with a separate `discovery-api-worker.js` carrier. Its visible structure corresponds to the historical on-prem excerpt, but no supplied source-map binding establishes exact original-source or same-build identity. Different carrier hashes alone also do not establish different product versions. These layers therefore remain separate in every cross-reference. [CON100-C18](evidence/rea-consumer-v0.10.0.json)

The new symbolic search checks contract/data-shape and registration terms across all **16,913 indexed bodies / 35,456,999 bytes**, verifying each indexed body first. A second search covers the **2,118 nonindexed outer members**. Independent provenance review then checks exact alias tokens across all **19,030 UTF-8 outer members / 204,217,106 bytes**, together with all **seven assets / 19,680,665 bytes** inside the sole nested ZIP. That nested ZIP contains report/template assets; it does not supply the missing carrier. [CON100-C01–C03](evidence/rea-consumer-v0.10.0.json)

The fresh REA producer analyzes only the three historical excerpts: **4,908 bytes**, all parsed, with no parse failure, skipped JavaScript file, or invalid UTF-8 result. REA reports complete application coverage for that three-file directory, semantic coverage **unknown**, and **765 semantic unknowns**. “Complete” here is a selected-directory denominator, not an appliance-wide claim. The complete parent is retained under `ev_c37306b12748f9f58f5eb72198b864a95c0e58de4cd5099f492e5dd8e047d83b`; its three canonical source-module identities and exact module views are preserved. [CON100-C19](evidence/rea-consumer-v0.10.0.json)

## 2. What enters the callable scenario

The historical class is named `iFn`; its logger component identifies it as `DataLoadingScenario`. The class declares a `subscriptions` field using `iU7`, but that value's definition is absent. No retained constructor call or runner registration establishes who creates this scenario or invokes its batch method. [CON100-C03, C04, C16](evidence/rea-consumer-v0.10.0.json)

Its `onBatch` method accepts events, a topic, and a run argument. After logging, it returns unless the topic matches `iEW.IPF_ARTIFACTS` and the run argument is defined. It selects events whose `type` equals `iEX`. For a nonempty selection, it checks `stopped.has(runId)` and either discards the batch or awaits `handleArtifactBatch`. This establishes the visible guards; it does not resolve the topic object's value, the event-type constant, or the stopped-tracker implementation. [CON100-C04](evidence/rea-consumer-v0.10.0.json)

| Symbol or edge | Retained evidence | Remaining boundary |
|---|---|---|
| `iU7` | Referenced by `subscriptions` | Subscription entries and registration mechanism |
| `iEW.IPF_ARTIFACTS` | Compared with the supplied topic | The topic object's definition and literal value |
| `iEX` | Compared with each event's `type` | The event-type constant's definition |
| `iFt(type)` | Used for schema/label and handler lookup | Accessor implementation and validation of unknown types |
| `iFe` | A retained artifact-type table | Whether `iFt` reads that table |
| Runner → `onBatch` | A callable method exists | Actual invocation, grouping, offsets, acknowledgement, and retry policy |

Sources: [CON100-C03, C04, C12, C16](evidence/rea-consumer-v0.10.0.json).

The alias search finds `iFt` only at its two uses inside `iFn`, and `iU7`, `iEX`, and `iEW` only once each there. The recorded carrier ranges leave 90 bytes between the retained `iFe` and `iFn` excerpts. That is a known unretained interval, **not evidence that it contains `iFt`**. The absent accessor cannot be reconstructed from proximity alone. [CON100-C03](evidence/rea-consumer-v0.10.0.json)

Run identity also comes from the caller. The admission and confirmation calls combine `event.data.snapshotId`, `type`, and `name` with the run argument passed through the batch methods. The excerpt does not read `event.data.runId` or compare it with that argument. An upstream runner may perform that binding and check; its implementation is not retained. No mismatched event or resulting identity failure was observed. [CON100-C05](evidence/rea-consumer-v0.10.0.json)

## 3. Admission, loading, and validation

The validation method has an explicit sequence:

| Step | Visible operation | Consequence established by the excerpt |
|---|---|---|
| 1 | Check `stopped.has(runId)` | A true result returns before admission |
| 2 | Await `tryRecordProcessedArtifact(snapshotId, runId, type, name)` | A falsey result returns before URI loading |
| 3 | Construct a URL and await `storageReader.readJson` | The loaded value precedes schema lookup and validation |
| 4 | Obtain schema/label through `iFt(type)` and call the validator | A falsey `result.ok` causes an exception |
| 5 | Return the loaded value | The method returns the original loaded value, not a separate validator result value |

Source: [CON100-C06](evidence/rea-consumer-v0.10.0.json).

This is a stricter visible acceptance condition than merely calling a validation function: the historical scenario explicitly rejects a reported validation failure. The schema aliases and registry implementation are unavailable, so the result does not establish schema completeness, supported URI schemes, payload normalization, or exact storage behavior. The `readJson` call is visible; its reader is constructed through an unresolved alias. [CON100-C06](evidence/rea-consumer-v0.10.0.json)

The first batch mapping supplies `concurrency: 8` to an unresolved helper named `bH`. Each callback returns an event/message pair only when the validation method's returned value is truthy, and the outer method flattens those callback results. This records the requested concurrency option, without claiming the absent scheduler's behavior. It also preserves a small data-shape boundary: a successfully validated falsey JSON value would not become an application record if the unavailable schema admitted one. The analysis does not invent such an admitted value. [CON100-C07](evidence/rea-consumer-v0.10.0.json)

## 4. Batch failure and optional staging

The batch method keeps an error array and a failure recorder. On the ordinary reporting path, that recorder logs the error, calls `stopped.mark(runId)`, and appends the error. The ordering matters: a throwing formatter or logger can interrupt the recorder before the stop request or append. The stopped-tracker body is also outside the retained scope. [CON100-C09](evidence/rea-consumer-v0.10.0.json)

After the validation mapping resolves, optional staging occurs only when no validation errors were recorded and `ENABLE_ELT_PIPELINE` evaluates truthy. The staging call receives the selected records' snapshot IDs, types, names, and loaded values as `rawData`. The method awaits that upsert and then logs before entering the second application mapping. The feature-flag evaluator and staging implementation remain unavailable; no staging durability or common transaction follows from the call. [CON100-C08](evidence/rea-consumer-v0.10.0.json)

The minified comma expression is easy to overread. A recorded validation error suppresses staging, **but the second mapping is still invoked**. Its callbacks resolve a handler through `iFt(type)` and call `handleArtifactEvent`; that method can return at its entry stop check. By contrast, a rejected staging upsert or a throw from the following staging log exits before the second mapping. If callback errors are recorded and the mapping otherwise resolves, the final expression throws the first recorded error. [CON100-C09](evidence/rea-consumer-v0.10.0.json)

| Source-derived condition | Visible continuation | Qualification |
|---|---|---|
| Admission returns falsey | No URI read or application pair for that callback | Meaning of that result depends on the unresolved historical provider |
| Validation reports failure | Callback catches it and invokes the failure recorder | Reporting or tracker failures can alter that path |
| Validation errors are recorded | Staging is skipped; application mapping is still called | Handler entry may return if the tracker reports stopped |
| Staging rejects | Application mapping is not reached through this method | This is separate from per-artifact callback error recording |
| A selected handler rejects | Its callback records the error | Other in-flight callbacks may already have passed their entry checks |
| Errors remain after mapping | The first recorded error is thrown | Runner retry and acknowledgement treatment remain unknown |

Sources: [CON100-C06–C10, C15](evidence/rea-consumer-v0.10.0.json). These are conditional static consequences, not fault-injection observations.

## 5. Handler resolution and confirmation

`handleArtifactEvent` checks the stopped tracker at entry, awaits snapshot context, builds the handler parameters, then awaits the supplied handler with the stored lock. Only after that handler resolves does it await `confirmProcessedArtifact`. The visible precondition is therefore **handler promise resolution**. The excerpt does not independently measure completed writes or supply a shared transaction argument around admission, handler work, and confirmation. [CON100-C10](evidence/rea-consumer-v0.10.0.json)

The retained `iFe` assignment has entries for `on-prem`, `cloud`, and `aim`, each with schema, label, and handler references. Its on-prem entry names `iDr`. The scenario obtains its handler from `iFt(type)`, however, and the missing accessor prevents promotion of the table assignment into a closed call edge. [CON100-C12](evidence/rea-consumer-v0.10.0.json)

The `iDr` excerpt is still useful independently. It performs validation and status handling, can invoke an underlying device writer, recursively handles access points, and contains outer and AP-specific logging catches. When formatting and logging complete normally, an underlying writer rejection can become normal completion of the handler. **If** the missing accessor selects this handler, the scenario's subsequent confirmation would be compatible with such a caught failure. The supplied evidence does not establish that dispatch edge or reproduce a false-confirmation incident. [CON100-C13](evidence/rea-consumer-v0.10.0.json)

The handler/confirmation sequence also has a `finally` branch. For on-prem events whose source differs from `/ipf/discovery`, it attempts an information-status emission. That attempt can follow a handler or confirmation rejection. Emission failures are caught and logged, assuming the warning path itself does not throw. Status emission is consequently a separate operation, not proof of successful application or broker acknowledgement. [CON100-C11](evidence/rea-consumer-v0.10.0.json)

The separately indexed PostgreSQL source retains the v0.9 admission truth table: its four-field identity inserts pending state, preserves existing confirmation on conflict, allows new or pending identities, and skips confirmed ones. Confirmation is a separate update. Those facts remain tied to their exact previous REA parent; this chapter does not substitute them for the unavailable historical `nWT("api")` implementation. Their matching method names make the comparison relevant without closing implementation identity. [CON100-C17](evidence/rea-consumer-v0.10.0.json)

## 6. Context caching and cancellation boundaries

The scenario's snapshot-context cache is keyed by the supplied run ID. It reuses a cached promise, stores a newly requested load otherwise, and removes the entry if that promise rejects. The load concurrently requests L2 and L3 void vertices, snapshot settings/job context, phone OUIs, and enabled OUI records. Snapshot-to-run consistency is an external assumption; a snapshot ID is not part of the visible cache key. No cache collision or incorrect context reuse was observed. [CON100-C14](evidence/rea-consumer-v0.10.0.json)

Cancellation is similarly bounded. `onCancel` calls the tracker’s `mark` method. The handler checks `has` before awaiting snapshot context and does not repeat that check afterward. A cancellation occurring after that entry check is therefore not a source-visible fence against the later handler and confirmation calls. Another runner or tracker mechanism could impose stronger coordination, but it is absent from the excerpt. [CON100-C15](evidence/rea-consumer-v0.10.0.json)

`onDone` clears tracker state and deletes the run's cache entry. `close` calls the device emitter's close method, clears cached state, awaits the storage reader's destruction, and logs. No explicit drain of outstanding batch calls, broker commit, consumer-group action, or run-barrier fold appears in this class. These local lifecycle hooks should not be interpreted as proof of downstream completion. [CON100-C16](evidence/rea-consumer-v0.10.0.json)

## 7. Source-review corrections and remaining questions

Independent provenance review verified the retained historical slice identities and challenged an older archived narrative that presented `iFn → iDr` as a closed emitted chain. The current evidence preserves the missing accessor edge. The review also corrected an early shorthand that placed `iFt` inside the 90-byte gap: the gap is known, its contents are not. [CON100-C03, C20](evidence/rea-consumer-v0.10.0.json)

A separate direct source review checked the batch expression and confirmation semantics. It required the chapter to distinguish staging suppression from application-mapping invocation; account for logging before stop/error recording; preserve cancellation after the entry check; qualify falsey loaded values against the unavailable schema; and separate the run-keyed cache from upstream run/snapshot validation. All of those corrections are retained in the claim ledger. [CON100-C07, C09, C13–C15, C20](evidence/rea-consumer-v0.10.0.json)

| Reconstruction question | Status after this pass |
|---|---|
| Is a caller of admission and confirmation available anywhere in the supplied archive? | **Yes:** in the retained historical scenario, outside the original-source index |
| Is URI loading followed by a reported-validation-failure gate visible? | **Yes:** in that callable historical method |
| Is handler resolution followed by confirmation visible? | **Yes:** subject to the method's visible control flow |
| Is the exact event literal bound to this scenario? | **Unclosed:** the historical event alias is unavailable |
| Is the scenario registered and instantiated by a recovered runner? | **Unclosed:** only its subscription field and callable methods are retained |
| Is the on-prem table entry connected through the accessor? | **Unclosed:** the table exists, the accessor body does not |
| Are acknowledgement, offset, retry, and run-finalization policies recovered? | **Unclosed:** no owning runner is supplied |
| Are the historical scenario and indexed SQL/writer bodies one verified build? | **Unclosed:** their carrier/source-map identities are separate |
| Does confirmation prove all writes are durable and atomic? | **Unestablished:** handler resolution, caught errors, independent calls, and missing integrations prevent that claim |

Sources: [CON100-C02–C06, C10–C18](evidence/rea-consumer-v0.10.0.json).

The next evidence needed is concrete: the historical carrier or exact missing accessor/registration slices; the scenario runner and its Kafka callback configuration; bindings for the reader, schema registry, stopped tracker, and provider factory; and the consumer's actual acknowledgement and finalization ordering. The [metadata-only receipt](evidence/rea-consumer-v0.10.0.json) preserves source hashes, byte and line anchors, canonical REA identities, complete-parent references, search bounds, and review outcomes. Full recovered source bodies and analysis graphs remain private.
