# Artifact replay, staging and cleanup boundaries — v0.12.0

This pass reconstructs the indexed PostgreSQL staging provider, its factory/cache identity, and previously unexamined snapshot cleanup branches. It substantiates behavior that a high-level “read, validate, store, apply” diagram would hide: empty batches still acquire resources; release failures can replace earlier errors; raw-data encoding differs from metadata encoding; cached provider identity can outlive a changed argument; and cleanup can remove an artifact before discovering invalid log metadata.

These are bounded source findings. No recovered JavaScript, database, broker or device was executed. The [claim receipt](evidence/rea-replay-boundaries-v0.12.0.json) contains 27 claims, 42 exact byte-slice anchors and 12 conditional counterexamples. Claims cited below use its `REP120-Cxx` identifiers. Source identities are retained independently from interpretive claims.

## 1. What is newly closed, and what remains separate

The [v0.10 consumer chapter](reconstruction-consumer-v0.10.0.md) already identified a historical emitted branch that calls a staging alias before applying selected artifacts. The new selection closes an **indexed source chain** from the exported factory through the provider registry to `PostgresStagingDataProvider.upsertArtifacts`. It also revisits `deleteDevicesFromSnapshotFolder` and `deleteDevicesFromDb` as separately exported callables. The exact-name indexed searches do not establish callers for either deletion helper. (`REP120-C01`, `C02`, `C16`, `C17`, `C26`.)

| Boundary | Evidence established here | Boundary still open |
|---|---|---|
| Indexed staging factory | Export, registry entry, concrete provider, cache lookup and constructor arguments | Deployed initialization and actual connection configuration |
| Historical consumer staging branch | Existing feature/error gate, mapped fields and awaited call order | Identity of `nWT`, common-build binding to the indexed factory, active flag value |
| Staging database operation | Preparation call, COPY format/generator and conditional SQL replacement | Missing preparation procedure, table definitions, database effects and transaction owner |
| Snapshot artifact cleanup | File preference, read/remove/log-path order, per-item catch and returned-ID filter | External caller, admissible metadata, relationship to staging/application and shared rollback |

The historical and indexed layers must not be spliced into a single proven runtime transaction. The same method name and a compatible record shape are useful leads, but do not resolve a minified alias or establish common-build equivalence. This chapter extends the [ingestion](reconstruction-ingestion-v0.9.0.md), [storage](reconstruction-storage-v0.9.0.md) and [consumer](reconstruction-consumer-v0.10.0.md) studies without claiming those missing links. (`REP120-C16`, `C17`.)

## 2. Provider identity is a cache decision

The public factory reads PostgreSQL configuration. Its internal helper requests models using database name and username, obtains a `Pg` handle, and passes the models, database name, handle and provider name to the registry. The registry caches under a `Postgres-<databaseName>` bucket plus provider key. It creates the concrete provider only when the lookup is falsey; no eviction or reset appears in that selected module. (`REP120-C01`–`C03`.)

That has a precise conditional consequence: within one loaded registry module, asking for the same database-name/provider key after a truthy instance was cached returns the earlier instance even if the later call passes different model or `Pg` objects. The argument objects do not participate in the visible cache key. This is an identity boundary to preserve in a reconstruction; it is not evidence of a production credential mix-up or proof of the lifespan of a deployed process. The behavior of `getPg` and the surrounding configuration lifecycle is outside this selection. (`REP120-C04`.)

`StagingArtifact` declares string metadata and an object-shaped `rawData` type. Those TypeScript declarations do not provide runtime validation. The selected base and method do not supply a preflight validator or local deduplication pass. Upstream admission may still restrict what reaches them; this study does not convert the absence of a local guard into an externally reachable defect. (`REP120-C05`.)

## 3. Staging has distinct resource, encoding and SQL boundaries

### Connection and error ownership

The method awaits connection acquisition **before** entering its `try`. After acquisition it awaits preparation, the COPY pipeline and the final insertion, then awaits release in `finally`. An acquisition rejection is outside that release scope. If an acquired-connection path rejects and release also rejects, normal JavaScript `finally` semantics allow the release rejection to replace the earlier one. Release can also turn an otherwise successful method body into a rejection. These are conditional language consequences, not observed pool incidents. (`REP120-C06`, `C07`.)

There is no empty-array shortcut. With successful dependencies, an empty input still goes through connection acquisition, preparation, COPY pipeline and insertion. This does not tell us how many rows the database changes: that depends on definitions absent from the recovered material. (`REP120-C11`.)

### Preparation and encoding

The COPY target is the constant `pg_temp.artifacts_temp`; the preparation procedure is called without arguments. The visible names contain neither snapshot nor run. That does **not** prove unwanted table reuse: the procedure might reset, recreate or otherwise manage the table, and its body is missing. The migration points to `createStagingLayer.sql`, but no outer member of the retained archive has that exact basename. Consequently table lifetime, column definitions and preparation semantics remain open. (`REP120-C08`, `C15`.)

The method requests CSV with quote byte `0x01` and delimiter byte `0x02`. It directly interpolates `snapshotId`, `type` and `name`, then appends `JSON.stringify(rawData)` and LF. These fields take different encoding paths. A literal delimiter, quote control or LF in metadata would remain in the generated text; ordinary control characters inside JSON string values take JSON escaping. The source does not show metadata quoting or escaping here. It also does not establish that upstream validation admits such metadata, or that a particular generated sequence produces corruption in a real database. (`REP120-C09`, `C10`.)

Serialization is performed while the generator is consumed. A direct caller could provide a cyclic object for which `JSON.stringify` throws; the later insertion await would not be reached, and the acquired connection would enter `finally`. This example is intentionally conditional: the historical reader's ordinary JSON parsing cannot itself manufacture an object cycle. Earlier yielded rows are not proof of committed rows; stream cleanup and database rollback are not reconstructed. (`REP120-C12`.)

### Replacement identity and atomicity

The visible SQL requests conflict handling on `(snapshot_id, type, name)` and replacement of `raw_data` when `stage.artifacts.raw_data != EXCLUDED.raw_data` evaluates true. There is no run key in that conflict target. The source therefore does not supply an append-only, per-run staging history. It supplies a conditional replacement request. (`REP120-C13`.)

The missing DDL matters here. The source does not establish the `raw_data` type, whether SQL NULL is allowed, the deployed uniqueness constraint, or the preparation table's restrictions. This chapter does not claim a live NULL-comparison failure, duplicate-input SQL failure, affected-row count, or idempotence guarantee from the statement alone. The method returns `void` and does not inspect affected-row counts. (`REP120-C13`–`C15`.)

There is no explicit `BEGIN`, `COMMIT` or `ROLLBACK` in the selected body, nor a transaction argument. That limits what the body proves; it does not exclude an external connection owner, driver, procedure or trigger imposing transactional behavior. Both “the whole operation is atomic” and “earlier database work definitely commits on a later failure” exceed the evidence. (`REP120-C14`.)

## 4. Artifact removal and returned identity can diverge

The cleanup helper first constructs device and cloud paths using the existing filename helper. It prefers the device path and checks cloud only when device does not exist. If neither is selected, it returns no task ID for that serial. Both existence checks precede the per-item `try`; this locates the local error boundary without asserting that a particular `fs-extra` implementation rejects on a particular filesystem error. Filename normalization remains the subject of the earlier storage chapter. (`REP120-C18`, `C25`.)

The selected file is read with `readJsonFile(filePath)`. That selects the helper's default `sanitize=false` branch: UTF-8 read followed by `JSON.parse`. Optional sanitization is present elsewhere in the helper, but this call does not request it. Invalid JSON fails before the artifact-removal call; the catch warns and returns no task ID, assuming logging completes. A malformed device file does not cause a second attempt using the cloud file. (`REP120-C19`, `C20`.)

After JSON reading and field extraction both succeed, the order is more subtle: await removal of the artifact, compute the directory of `logFile`, add that directory to a Set, then return `vTaskId`. If artifact removal succeeds but `path.dirname(logFile)` throws on unusable log metadata, the catch returns no ID after the artifact has already been removed. A valid JSON `null` root can instead fail during destructuring before removal; an object missing `logFile` can pass extraction and reach the later failure. Passing `removeLogs=false` does not avoid that computation: the flag gates only the later folder-deletion phase. (`REP120-C21`, `C22`.)

The final result filters task IDs by `typeof id === 'string'`. Thus an artifact with a non-string task ID can be removed and its log folder registered, then disappear from the returned identity list. The returned IDs cannot be treated as a complete removal ledger without additional guarantees from callers and metadata validation. This conclusion does not imply a broader ID format that the helper never checks. (`REP120-C23`.)

When log removal is enabled, the helper awaits a `Promise.all` over the deduplicated folder paths **outside** the per-item catch. A rejection at that stage can reject the helper after artifact removals have completed; no compensating restore appears locally. Which other parallel deletions finish, and whether an external coordinator records or reverses effects, remain unknown. The database-deletion helper is separate, and the search did not close its ordering or transactional relationship with this filesystem helper. (`REP120-C24`, `C26`.)

## 5. Twelve concrete counterexamples to overly broad models

Each row states a precondition and a consequence derived from the selected source. These are conditional static cases, not target-runtime tests, incident reports, or claims that an external user can supply the input. Full case records and claim mappings are in the receipt.

| Case | Precondition | Consequence the source supports |
|---|---|---|
| X01 | Empty artifact array; dependencies succeed | Preparation, COPY pipeline and insertion are still awaited. |
| X02 | Connection acquisition rejects | The release `finally` is never entered. |
| X03 | Insertion rejects, then release rejects | The release rejection can replace the insertion rejection. |
| X04 | Metadata contains literal `0x02` or LF; a JSON string contains the same character | Metadata is interpolated unchanged; raw-data strings follow JSON escaping. |
| X05 | A conflict exists on the visible target and the raw-data predicate is true | SQL requests replacement for that identity, rather than a new per-run history entry. |
| X06 | A directly supplied cyclic object reaches serialization | The later INSERT await is not reached; this is not an input ordinary JSON parsing creates. |
| X07 | Same database-name/provider cache key, but a later caller supplies a different handle | The earlier truthy cached provider is returned. |
| X08 | Device and cloud files both exist, but device JSON is invalid | Device is selected and fails; cloud is not a decoding fallback. |
| X09 | Selected artifact JSON is invalid and warning logging completes | Per-item artifact removal is not reached, and no task ID is returned. |
| X10 | Artifact removal succeeds, then unusable `logFile` makes dirname throw; `removeLogs=false` | The artifact is already removed and its task ID is omitted. |
| X11 | Artifact/log metadata are usable, but task ID is not a string | Removal and folder registration can happen before the ID is filtered out. |
| X12 | Artifact removals finish, then a requested folder removal rejects | The helper rejects outside the per-item catch after earlier effects. |

These cases motivate explicit error provenance, command/artifact identity and separation of “operation attempted,” “effect recorded” and “cleanup complete” in an independent implementation. They do not require copying the recovered provider or its failure policy. Atlas's independently observed [route conflict repair](route-conflicts-v0.12.0.md) is qualified separately; these source cases are not counted as its executed tests.

## 6. Evidence and limits

The new REA producer analyzed **9 exact source files / 23,689 bytes** once. It retained complete Evidence; two reference pages exhausted **228 module-role rows**. Canonical `source-module` identities were selected before exact item views. The two previously analyzed sources were reopened through their original retained parents, giving **11 exact item views** without repeating their producers. All fresh syntax and examination records are complete, with no parse failures or skipped JavaScript files. Semantic coverage is still **unknown**, with **482 unknowns** retained. The older `services/collect.ts` source keeps its prior alias-selection-budget limitation. (`REP120-C27`.)

| Sources | Role in this pass |
|---|---|
| `REP120-S01`–`S03` | Staging implementation, abstract contract and concrete-provider export |
| `REP120-S04`–`S06`, `S09` | Registry/cache, factory, minimal base and package exports |
| `REP120-S07` | Migration's reference to the absent staging SQL resource |
| `REP120-S08` | UTF-8 JSON helper and cleanup's unsanitized default branch |
| `REP120-R01` | Reused exact indexed cleanup helper source |
| `REP120-R02` | Reused historical consumer excerpt, kept in its own evidence layer |

The refined search covered **16,913 hash- and length-verified indexed bodies / 35,456,999 bytes** with recorded case-sensitive terms. The missing SQL-resource check covered **19,031 outer archive member names**. Neither boundary proves absence from another build, nested resource, generated alias, external deployment or missing carrier. Source bytes match the retained archive and index; original carrier/source-map provenance was not rederived. (`REP120-C15`, `C17`.)

The receipt preserves source hashes, exact line and byte ranges, slice hashes, REA parent/module/item identities, search receipts and independent review status. No selected-source count, module-page count or counterexample count is an all-functions denominator or universal behavior claim.
