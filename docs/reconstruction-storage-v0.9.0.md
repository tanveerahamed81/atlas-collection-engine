# Artifact storage: from a collected result to a file URL

## What this pass resolves

The v0.8 reconstruction stopped at an awaited artifact-storage helper. The newly selected provider now resolves that boundary: the recovered filesystem implementation writes JSON directly to its normalized final path, requests `flush: true`, awaits that operation and returns a `file:` URL. It does not publish through a temporary file followed by rename in the selected method. Its `move` operation is copy followed by delete. These differences matter when describing retries, interrupted writes and what a successful storage return establishes.

This is a reconstruction of selected recovered source. The Node runtime, operating system, mount, storage device and deployed configuration were not executed or qualified. Requesting a flush is a stronger source observation than merely calling an unspecified write helper; it is still not a witnessed crash-durability result. [ST090-C11–C15, C28]

The [storage evidence receipt](evidence/rea-storage-v0.9.0.json) binds every numbered claim to exact file hashes, one-based line anchors and actual REA parent/module identities. The full source bodies, complete analysis and review notes remain in the private evidence checkpoint. The earlier publication chapter remains a historical statement of its narrower scope; this pass supplies the previously missing provider closure. [v0.8 publication reconstruction](reconstruction-publication-v0.8.0.md)

## Evidence scope

REA 6.10.1 analyzed **12 newly selected files, totaling 15,035 text bytes**. All 12 parsed and completed their selected source examination. The analysis visited 1,855 AST nodes, recorded 66 static findings and retained 569 semantic unknowns. Findings are analyzer observations, not vulnerability counts. The producer reports complete application coverage for this extracted 12-file container; that does not mean complete appliance or runtime coverage. Semantic coverage remains unknown.

The complete fresh parent is:

`ev_53fb43fc52c14d660d607177af6235d669ff95bbed2f36bf00791395f36a15ce`

The exact complete bundle is 2,326,286 bytes, SHA-256 `43f69cf8ef8a13cee8f3f87e51de8fc20a0dbebc94c4a39fc01e14541bf4071b`. A retained reference page exhausted its 44 matching module-role rows; 12 are canonical source modules, while other rows represent unresolved imports or semantic roles. Six focused item views inspect the provider, key normalizer, reader, registry and filename/path helpers. Reusing those views did not rerun source analysis.

Three unchanged caller files reuse the complete v0.8 publication parent, `ev_4a871adb9c46c0c66aa90d1b4cb97880d7e9b4d0268ee394025a9fcfe4168a75`: the worker, artifact adapter and Tasker. Their exact archived, extracted, indexed and REA source identities agree. They are not counted as fresh files. The update-device export index is also selected by the separate ingestion pass; aggregate release counts must deduplicate that overlap.

## Follow one artifact

Consider an authored on-prem example whose collection ID is `vCollect/run-example` and whose observed serial is `RACK/01`. Assume the source's default snapshot folder and an otherwise admissible `ok` result.

1. The worker selects the on-prem construct type and `devices` folder.
2. The target-path helper returns the serial from `message.sn.sn`.
3. The filename helper changes the slash to an underscore and appends `.json`: `RACK_01.json`.
4. The adapter replaces the collection placeholder in its base directory using the collection-key helper, then joins the `devices` folder.
5. It obtains a filesystem provider for that directory, clones the result and performs the compatibility prefix conversion on two reference fields.
6. The provider normalizes the filename, checks or creates the directory and awaits the direct JSON write with flushing requested.
7. Only after that write returns does the provider return a file URL. The worker places its `href` in the artifact notification.

The concrete example is a static walkthrough of these functions. It is not a transcript of an appliance write. [ST090-C01–C11]

```mermaid
sequenceDiagram
    participant W as Worker
    participant A as Snapshot adapter
    participant P as Filesystem provider
    participant F as Node filesystem API
    W->>A: Store ok result and selected path
    A->>A: Select folder, clone, prefix references
    A->>P: Await writeJson
    P->>F: Check or create directory
    P->>F: Write final path with flush requested
    alt Write returns
        F-->>P: Operation resolved
        P-->>A: File URL
        A-->>W: File URL
    else Write throws
        F-->>A: Error through provider
        A-->>W: Log and rethrow
    end
```

The worker's subsequent notification/ACK behavior belongs to the publication chapter. The storage diagram does not establish broker confirmation or downstream application.

## How the target name is selected

The three helper decisions must be read together:

| Input condition | Construct type | Folder | Target-path value |
|---|---|---|---|
| `collectorType` is `AIM` | `aim` | `aim` | `versionDetail.api.id` |
| Otherwise, cloud flag is truthy | `cloud` | `cloud` | `versionDetail.api.id` |
| Otherwise | `on-prem` | `devices` | `sn.sn` |

AIM takes priority if both signals are present. The target-path helper's TypeScript return annotation does not validate these dynamic message fields. A missing cloud/API identifier can therefore reach later code as missing, rather than becoming a valid filename merely because the helper declares a string result. [ST090-C02–C04]

`getDeviceSnapshotFile` is a name transformation: runs of forward slash or backslash become `_`, and `.json` is appended. It does not append a content hash or device-attempt token, and it performs no conditional-version or collision lookup. For example, authored values `RACK/01` and `RACK_01` both yield `RACK_01.json`. This is a property of the selected helper's input domain; it does not establish that upstream device-identity validation admits both values in a real snapshot. [ST090-C04, C26]

The collection folder uses `arangoIdToKey`. That helper stringifies its input and returns the second slash-separated component when it is nonempty; otherwise it returns the entire converted value. It is not a general last-component extractor. The selected worker configuration spreads the shared defaults, whose snapshot path contains a collection placeholder. Runtime changes to that configuration remain unobserved. [ST090-C05]

### The clone and reference compatibility conversion

The adapter creates a `structuredClone` of the result before modifying `vCollectId` and `vTaskId`. A field is prefixed only if it is truthy, is a string and does not already start with the supplied table name. This is a `startsWith(tableName)` condition, not an exact `tableName/` condition. A value already beginning with those letters can be left unchanged even without the slash separator. The original result object is not the object passed to this in-place compatibility step. [ST090-C07]

The source comments identify cloning and whole-message serialization as memory concerns. The visible operations establish that the clone and `JSON.stringify` are used; they do not measure peak memory or prove the application's complete out-of-memory behavior. A worker `RangeError` branch disables another identical device attempt and records a selected size/serialization failure. Other errors retain their own handling. [ST090-C08]

## Key normalization is a separate transformation

The provider forms its path by joining the configured base path with `normalizeKey(key)`. The normalizer:

- Rejects an initially blank string.
- Condenses whitespace runs and consecutive forward slashes.
- Changes three-or-more-dot sequences followed by slash into a traversal-shaped token.
- Rejects a slash-separated token exactly equal to `..`.
- Removes selected `/.` forms and leading/trailing slash and dot runs.
- Rejects a normalized result that is blank.

These are exact string operations using forward-slash segmentation; they are not a platform-independent path policy. They are not a filesystem `realpath` check, symlink check or proof of exclusive ownership. The method also changes identity: distinct whitespace forms can converge on one normalized key. The filename transformation runs before this provider normalization in the artifact path. [ST090-C10–C12, C26, C28]

The rule does not apply uniformly to every provider method. `list(prefix)` joins its prefix directly with the base path and recursively enumerates directory/file entries; it does not call the key-normalization helper for that prefix. The reader's list method reaches that path. This distinction is recorded as method scope, not promoted into a claim that the product exposes arbitrary untrusted prefixes. [ST090-C23]

## What a successful write proves

### Direct JSON write

`writeJson` waits for the directory check and then passes the final path and serialized JSON to `writeFile` with `flush: true`. It returns a file URL only after the awaited write resolves. The selected method passes no exclusive-create flag, expected prior version or content hash; its optional `PutOptions` argument is unused. There is no temporary file followed by rename in this method. [ST090-C11–C12]

The useful conclusion is therefore specific: **the provider requests a flushed direct write before returning the URI**. It does not establish an atomic old-or-new replacement contract, parent-directory durability, crash recovery or the storage system's behavior under power loss. Exact Node/runtime support for the option and the actual mounted filesystem remain separate evidence requirements. An absent explicit `fsync` call in this source is not evidence that the requested Node flush can never call one internally. [ST090-C28]

### Stream write

`writeStream` also opens the final destination with flushing requested, then awaits `pipeline`. This is a stream lifecycle boundary, but the selected source does not contain the Node implementation of stream close, destruction or flush. It cannot substantiate a stronger statement about those internals or actual failure cleanup. The ordinary artifact adapter uses `writeJson`, not this streaming method. [ST090-C07, C13]

### Copy and move

`copy` ensures the destination directory and awaits `copyFile`. `move` then calls `delete` on the source after that copy returns. No rename appears in this selected move path. If deletion fails after a successful copy, both paths can remain. That is a conditional consequence of the visible order; no vendor storage fault was injected. [ST090-C14–C15]

### Errors and partial progress

| Failure point | Selected consequence | What remains unknown |
|---|---|---|
| Required directory missing and creation disabled | Provider creation fails. | Deployed base paths and permissions. |
| A directory path is a file, or stat raises another error | Error propagates. | Exact operating-system error and concurrent changes. |
| Clone or serialization fails | Adapter logs and rethrows; worker takes its publication error path. | Whether process-level memory exhaustion can be caught. |
| Final-path write fails | No success URL is returned through this call. | Exact remaining destination bytes and runtime cleanup. |
| Copy succeeds, delete fails | Move rejects after a completed copy. | How the caller reconciles two surviving paths. |
| Artifact read sees invalid JSON | The provider's `JSON.parse` raises. | Downstream retry or quarantine policy. |

These boundaries are intentionally narrower than “the artifact is durable” or “all failed writes leave the old file intact.” [ST090-C08–C16]

## How the file URL is read later

Tasker constructs an `ObjectStorageReader` and uses it to read selected non-cloud/non-AIM artifact messages for discovery bookkeeping. The reader obtains a provider from its registry, extracts a key from the URL and delegates `readJson`. [ST090-C17, C27]

The registry’s `createStorage` and reader’s `extractKey` switches accept only `file:` and throw for other schemes. The separate registry `getCacheKey` switch returns an empty string for unsupported schemes, which is not a supported provider. The registry uses one `file://` cache key and creates the provider with base path `/`; the reader obtains the absolute path with `fileURLToPath`. The provider then applies its normal key transformation under that root base. This is an absolute-file-URL reader, not a newly established snapshot-only access boundary. Whether other callers constrain the URI is a separate question. [ST090-C17]

`readJson` reads UTF-8 text and invokes `JSON.parse`. Its generic return type does not validate an application schema. The selected provider method has no digest comparison, artifact-version comparison or application validator. This does not exclude validation elsewhere in the larger pipeline. [ST090-C16]

`readStream` first checks existence, then creates a read stream. Those are separate operations; no stable-file or immutable-version guarantee follows if another actor replaces or removes the path between them. `exists` returns false for the selected ENOENT classification and propagates other errors. The code does not collapse every permission or I/O failure into absence. [ST090-C20–C21]

## Lifecycle, caches and health

The adapter's provider cache and the general reader registry check for an existing instance before awaiting creation, then cache the completed provider. They do not store a shared in-flight creation promise. Concurrent first callers can both pass the empty-cache check before either stores a result. This is a possible interleaving, not an observed leak or duplicate operational failure. [ST090-C06, C18–C19]

`FsObjectStorage.destroy` immediately resolves. The adapter and registry call that method and then clear their own stored instances. The provider has no active-write set or drain wait in this implementation. Therefore its successful destruction cannot, by itself, establish that an independently active write is complete. Lifecycle sequencing outside this provider can still impose additional ordering. [ST090-C24–C25]

`head` returns the supplied key, file size and modification time. It does not calculate a digest. `healthCheck` tests read/write access on the base directory and maps errors to `DOWN`; it is not a write/readback probe, free-space test, recovery test or downstream-ingestion acknowledgment. [ST090-C22]

## Source-review questions and design consequences

The review loop challenges concrete predictions: whether a flush option implies atomic rename, whether optional write conditions are honored, whether move can leave two paths, whether all methods normalize their input, whether first-call caches provide exactly-one creation, and whether destroy waits for active writes. Each prediction is checked against the actual caller and provider rather than accepted from comments or method names. Two independent reviewers checked the provider/caller boundaries. Their source reviews required two wording repairs: the helper does not append an attempt suffix, and the named provider/key-extraction switches must be distinguished from the cache-key switch. Both repairs are preserved with the original ledger and review receipts; no runtime result was invented to settle the review.

For the independent Atlas implementation, these observations justify keeping four contracts separate:

1. **Identity:** which snapshot/device/attempt and bytes does a record refer to?
2. **Write completion:** which persistence operation has actually returned?
3. **Publication:** which report/manifest or external notification became visible?
4. **Application:** which consumer has committed the artifact into its model?

The source does not compel Atlas to copy a mutable final-path write or a copy/delete move. Any new Atlas recovery contract must define its own exact accepted-artifact inventory, report/manifest identities, interrupted-write states and refusal rules. Its tests establish that independent contract, not proprietary equivalence. Current executable scope and validation are recorded in the repository's release overview and validation record.

## Remaining evidence gaps

The imported storage option/metadata/health type declarations are absent at their referenced paths in the recovered index. Third-party runtime bodies, the exact installed Node version, filesystem/mount behavior, actual runtime settings and crash traces remain unqualified. Original carrier and source-map bytes are also absent, so this source audit does not rederive full binary or exact shipped-build provenance.

This storage closure does not supply the missing Platform event consumer, its transaction boundaries or an applied-artifact acknowledgment. The separate ingestion chapter documents only the callable and database paths it can actually reach. An artifact URL and a successful parse remain insufficient proof of a committed network graph.

## Source anchors

The metadata receipt contains every full path/hash, the fresh or reused REA identity, and all 49 claim-anchor instances. The principal entry points are:

| Source | Role | Key lines |
|---|---|---|
| `SRC-STR02` | Reused worker success/error publication caller | 406–483 |
| `SRC-STR01` | Reused snapshot adapter and provider cache | 13–34, 42–89 |
| `SRC-ST09` / `SRC-ST10` / `SRC-ST11` | Construct type, target path and folder | Complete short helper bodies |
| `SRC-ST05` / `SRC-ST06` | Filename and collection-key transformations | 1–3 / 1–9 |
| `SRC-ST03` | Filesystem provider | 34–99, 116–236 |
| `SRC-ST04` | Key-normalization policy | 1–39 |
| `SRC-ST01` / `SRC-ST02` | File-URL reader and registry | 8–58 / 15–90 |
| `SRC-STR03` | Reused Tasker reader caller | 180–196, 950–985 |

These are source-text lines for exact hashed files, not offsets in an executed binary.
