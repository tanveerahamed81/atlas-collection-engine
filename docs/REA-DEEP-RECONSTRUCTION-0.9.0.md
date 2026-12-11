# Deeper reconstruction: storage, ingestion and validation — v0.9.0

## What this release establishes

This release adds three source studies below the previous discovery/collection surface, and turns the previous finalization proposal into an executable Atlas feature. The source work follows an artifact into its filesystem provider, examines applied-artifact admission and callable database writers, and separates the validation policies that can allow, transform or reject a result. The implementation adds immutable seal-intent recovery for interrupted report/manifest publication. These are two different kinds of evidence: recovered source observations and independently written, executed Atlas behavior.

Start with the [v0.8 identity, execution and publication study](REA-DEEP-RECONSTRUCTION-0.8.0.md) for device bootstrap, identity refinement, feature dependencies, caches and message publication. Continue with the three new chapters:

| Study | Question answered | Detailed evidence |
|---|---|---|
| [Storage](reconstruction-storage-v0.9.0.md) | What actually happens after the worker asks to save an artifact? | 28 claims, 49 claim-anchor instances; [receipt](evidence/rea-storage-v0.9.0.json) |
| [Ingestion](reconstruction-ingestion-v0.9.0.md) | What do admission, confirmation, barriers and the callable writer path guarantee? | 31 claims, 61 claim-anchor instances; [receipt](evidence/rea-ingestion-v0.9.0.json) |
| [Validation](reconstruction-validation-v0.9.0.md) | Which validation failure stops work, which merely logs, and which may change data? | 12 claims, 12 claim anchors plus 3 reused caller-context anchors; [receipt](evidence/rea-validation-v0.9.0.json) |

The actual Platform consumer of the artifact-created event remains unrecovered. The older on-premise callable writer is available, but the evidence does not connect it to that consumer. An implementation diagram that silently joined those paths would be more complete-looking and less accurate.

## 1. Source scope and reproducibility

The REA 6.10.1 JavaScript/TypeScript source analyzer ran three fresh producers. Each complete evidence bundle was retained before bounded reference pages and exact module views were requested from its parent identity. These are actual tool executions, not a retrospective architectural sketch. The recovered code was treated as inert text; no vendor application code was executed.

| Fresh pass | File selections | Text bytes | Parsed files | AST nodes visited | Static findings | Retained semantic unknowns |
|---|---:|---:|---:|---:|---:|---:|
| Storage | 12 | 15,035 | 12 | 1,855 | 66 | 569 |
| Ingestion | 29 | 184,929 | 29 | 18,291 | 672 | 5,340 |
| Validation | 4 | 11,483 | 4 | 936 | 40 | 203 |

These are per-producer counts. `packages/update-device/src/index.ts` appears in two selections. After deduplication, the fresh work covers **44 distinct path/hash identities and 210,789 bytes**, rather than 45 distinct files. Eight distinct unchanged files, 194,478 bytes, reuse three exact v0.8 complete parents. Together the release references **52 distinct source identities, 405,267 bytes, 71 numbered claims and 125 line-anchor occurrences**. The last count comprises 122 numbered-claim anchors and 3 additional validation caller-context anchors. Repeated anchors are counted as occurrences, not distinct lines or independent proofs.

The three fresh parent evidence identities are:

| Pass | Complete parent |
|---|---|
| Storage | `ev_53fb43fc52c14d660d607177af6235d669ff95bbed2f36bf00791395f36a15ce` |
| Ingestion | `ev_d5818ee90928fbfcdf16fc746ef9ed8ea5b2501e1de7f9ae6bab05540faa3652` |
| Validation | `ev_164164da6f9e90bdf7fd0e55eb39218e48f196bbbb2178e8911843ccfb93bbe3` |

The public receipts identify logical source paths, exact source hashes, line anchors, canonical module identities, producer requests, complete-output hashes and retained views. Full graphs and recovered source bodies remain in the private reproducibility checkpoint. Syntax parsing does not establish complete semantic understanding. Static findings are not a vulnerability count; semantic unknowns remain unknown.

A separate literal search checked all **16,913 indexed source bodies / 35,456,999 bytes** against their recorded lengths and hashes before searching for the artifact-event and applied-row call sites. That broader search is not 16,913-file semantic analysis. Six exact imported schema suffixes were also checked against indexed paths and 19,031 archive-entry names without a match. This supports a bounded missing-source statement, not absence from the original installed product. [Ingestion receipt](evidence/rea-ingestion-v0.9.0.json); [validation receipt](evidence/rea-validation-v0.9.0.json)

The recovered archive establishes the selected bytes. Original carrier/source-map bytes are absent from that archive, so their declared provenance is not independently reconstructed here. The work does not establish a complete 8.2.6 binary audit.

## 2. The artifact boundary is now concrete

The worker's save request is followed through directory selection, filename transformation, reference conversion, provider creation and the filesystem write. The selected JSON provider serializes the value and writes directly to the normalized final path with a requested flush. It returns a file URL after the awaited write. Its optional put options are unused. The method contains no temporary-file publication, rename, content digest or conditional replacement gate. [Storage claims ST090-C01–C13](reconstruction-storage-v0.9.0.md)

The stream path also opens the final destination and awaits a pipeline. That closes the wrapper's awaiting behavior, but not the internals of the imported Node stream implementation. `move` is an awaited copy followed by an awaited delete. A completed copy followed by a failed delete can leave both paths. This is a source-derived conditional outcome; no appliance failure was executed or observed. [ST090-C12–C15, C28](reconstruction-storage-v0.9.0.md)

The later reader uses file URLs in this selected implementation. Its `readJson` reads UTF-8 and parses JSON without a provider-level schema or digest check. A successful JSON parse therefore does not itself prove that this is the intended artifact or an applicable model. Provider destruction immediately resolves and tracks no active writes, so that method is not an independent write-drain barrier. [ST090-C16–C25](reconstruction-storage-v0.9.0.md)

Identity transformations also matter. The filename helper substitutes slash/backslash runs and appends `.json`; it does not append an attempt identifier. An input identifier could already contain one. The provider's key normalization can merge some input forms. Those are conditional helper-domain consequences, with upstream input admission still unclosed. They are not evidence that production artifacts actually collided. [ST090-C26–C28](reconstruction-storage-v0.9.0.md)

**Design consequence for Atlas:** artifact identity, successful write, publication and recovery authority are explicit separate steps. The implemented immutable seal protocol below is an original policy selected in response to these boundaries; it is not attributed to the recovered provider.

## 3. Applied-artifact admission is not exclusive ownership

The recovered admission method keys an applied-artifact row by snapshot, run, type and name. It admits a newly inserted row and an existing unconfirmed row. It rejects an already confirmed row. The precise contract is therefore retry-permissive admission until confirmation. It is not a lease or exclusive processing claim. [Ingestion applied-artifact contract](reconstruction-ingestion-v0.9.0.md)

Confirmation is a separate update. The selected admission and confirmation calls use the default unguarded query path and do not supply a shared transaction. The lower-level query API does have a guarded scoped-transaction branch; reviewers caught and corrected a draft statement that was too general. The consumer that decides when to confirm, its success predicate and its error behavior remain missing. No exactly-once downstream application guarantee follows from the recovered row API alone. [Ingestion transaction review](reconstruction-ingestion-v0.9.0.md)

Run-barrier storage is also concrete: insertion, multi-topic release, ordered reads and cleanup are present. Expected-topic calculation and the final fold are not closed. A row in a barrier table is not by itself proof that every expected artifact was successfully applied.

The two supported paths should be read separately:

```mermaid
flowchart TD
    A[Worker artifact] --> B[Filesystem provider]
    A --> C[Artifact-created publication]
    C --> D[Consumer not recovered]
    D -. "Connection unproven" .-> E[Admission and confirmation API]
    F[On-prem message entry] --> G[Device update routine]
    G --> H[Five awaited writer waves]
    H --> I[Database records]
```

The dashed relationship marks a missing connection, not an implemented or recovered call. The older callable on-premise entry is a separate source path. [Storage chapter](reconstruction-storage-v0.9.0.md); [ingestion chapter](reconstruction-ingestion-v0.9.0.md)

## 4. The callable database path is substantially deeper

The recovered on-premise routine saves or reuses the device before creating loaders and running five awaited writer waves. Within those waves, concurrency depends on settings and the selected promise helper. Numeric zero maps to serial execution in that helper. The imported decimal-setting parser was not closed, so literal environment defaults are not silently treated as a fully proven runtime setting. [Ingestion orchestration](reconstruction-ingestion-v0.9.0.md)

Persistence behavior varies by record family. Device reuse, interface comparison/update, VLAN conflict-ignore and neighbor insertion are not one uniform retry policy. Nonempty bulk creation opens its own transaction unless one is supplied; empty input returns earlier. The orchestration does not establish one shared transaction covering every writer and applied-artifact confirmation. Partial database progress is therefore a relevant boundary to investigate, not a basis for declaring observed corruption. [Ingestion model and transaction claims](reconstruction-ingestion-v0.9.0.md)

The neighbor writer points `_from` at the local interface and `_to` at a supplied `l2Void` placeholder. This is evidence of initial neighbor insertion, not resolved device-to-device topology. The later peer-resolution step still needs its own source closure.

The outer on-premise catch logs a downstream failure without rethrowing, assuming error formatting and logging themselves return normally. A normally resolved caller promise therefore need not establish successful completion of all database writers. Separately, the DataLoader caller omits the `params` expected by its key helper. The resulting undefined key components are real, but separate factory caches and UID contributions prevent a justified claim of cross-device contamination from that observation alone. These limits are retained in the [31-claim ledger](evidence/rea-ingestion-v0.9.0.json).

## 5. Validation is several policies, not one gate

The shared registry requests Ajv 2020 with strict/all-errors settings and installs formats. Caller options are spread later and may override constructor defaults. Compiled validators are cached by a string schema `$id`; the selected wrapper does not compare a content digest for that key. The imported schema version is checked as valid semver, but the actual imported constant was not recovered. [Validation claims VAL090-C01–C05](reconstruction-validation-v0.9.0.md)

At the worker artifact boundary, a returned schema-invalid result is logged and storage continues. A compilation or validator exception is a different path and reaches the publication catch. This distinction changes what a saved artifact means: existence does not necessarily establish schema acceptance. The shared registry returns the same data reference; that is not an immutability guarantee. [VAL090-C04, C12](reconstruction-validation-v0.9.0.md)

Task validation uses a different registry configured with `removeAdditional: true`. Dispatch checks a structural `safeParse` shape first, then a string `$schema`, then a Joi-shaped route. Its exact strict-false check, throwing behavior and strip-unknown defaults matter. A structural shape does not authenticate a schema's origin, and parsed/validated data may differ from the input. Feature-flag defaults are also source declarations, not evidence of the environment used in a running appliance. [VAL090-C06–C11](reconstruction-validation-v0.9.0.md)

**Design consequence:** collection success, syntax parsing, schema validation, normalization, persistence and final application must retain distinct outcomes and provenance. Atlas's existing raw captures and partial/unknown states support that separation. This release does not implement the proprietary schema catalog or distributed database ingestion.

## 6. Implemented response: recoverable local finalization

Atlas now writes a content-addressed staged report, immutable seal intent, public report, manifest and completion receipt. Resume validates the intent and artifact bytes, then compares the exact terminal SQLite snapshot/task/event projection against the staged report before opening the original writer. Missing publication steps can complete without another device command. Identical incumbent bytes are accepted; conflicting bytes are refused. [Protocol and failure matrix](finalization-recovery-v0.9.0.md)

This closes the previous report-before-first-manifest interruption for valid v0.9 intents. A legacy orphan report without intent remains refused. A completion receipt with a subsequently missing manifest also remains refused. Stage bytes alone grant no recovery authority. The unchanged package/configuration resume guard prevents a new version from silently recollecting into an old directory.

The implementation does not add a distributed transaction, cross-process finalization lock or externally signed authenticity. The process-exit checks establish the tested replay behavior; they do not certify power-loss behavior on all filesystems. Read [validation](VALIDATION-0.9.0.md) for 763 local tests, 33 new methods, eight independent CLI checks and the exact hosted release result when available.

## 7. Source-review loops changed the result

The work used separate producer/author and reviewer roles. Reviewers read selected original bodies, challenged exact predicates and interleavings, requested repairs and checked the repaired ledgers. The [review record](REVIEW-0.9.0.md) retains seven source-claim corrections and three implementation findings, including their before/after meaning. The storage subset reviewed by at least one other reviewer is explicitly 19 of 28 numbered claims; the other receipts list their actual review scopes. No claim that every assertion received two reviews is made.

The useful outcome is narrower and stronger contracts: a helper does not append a suffix, a default query path is unguarded, an empty bulk call opens no transaction, a returned object is the same reference, and structural dispatch is not origin authentication. These distinctions affect implementation and failure handling.

## 8. Next reconstruction priorities

| Priority | Missing evidence | Why it matters |
|---|---|---|
| 1 | Actual artifact-event consumer, acknowledgment and confirmation callers | Connect publication to applied-artifact state and establish retry/failure ordering. |
| 2 | Expected-topic calculation and finalization fold | Explain when a snapshot's model is considered complete and how missing artifacts are handled. |
| 3 | Imported schema bodies, literal version constant and setting parser | Close exact schema contracts and runtime concurrency interpretation. |
| 4 | Remote neighbor resolution and remaining writer families | Trace observations into resolved relationships without treating placeholders as topology. |
| 5 | Authorized device captures and model/release qualification | Establish hardware output coverage for the existing XE/XR profiles. |
| 6 | Original carrier/source-map or binary identity | Independently rederive provenance and support a genuine binary-level audit. |

The current repository is a working independent collection engine plus a much deeper, bounded source reconstruction. Full proprietary-engine parity, a complete network model, arbitrary vendor support and a portable Windows executable remain outside this release.
