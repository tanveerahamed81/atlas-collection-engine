# Ordered tasks, cached dependencies and interface results

## Result and evidence standard

**Inferred — static.** The selected collection path has two separate failure boundaries: commands required by a feature, and the feature's own position in the device plan. The IOS/IOS XE L2 interface feature makes this distinction concrete. Its interface command is required, its switchport command is optional, and the enclosing L2 feature is itself nonfatal. A required-command failure can therefore stop that feature while the worker continues with an empty feature default. An optional-command failure can also disappear into an empty dependency default while the interface mapper continues. [EXEC-L2-DEPS, EXEC-DEPENDENCY-DEFAULT, EXEC-TASK-DEFAULT, EXEC-L2-OUTER-FAILURE]

**Atlas policy.** This is the reason Atlas v0.8 adds an explicit derived-model layer with dependency states and source references. The new layer preserves the distinction between observed emptiness, unavailable input and incomplete interpretation. It implements a bounded IOS XE interface join using already collected observations. The recovered cache and task behavior below informs that design; it is not a claim of full appliance equivalence.

This chapter uses four labels:

| Label | Meaning |
|---|---|
| **Observed — static** | A declaration, branch, call, await, data transformation or error policy directly present in the identified recovered source. |
| **Inferred — static** | A consequence obtained by following the identified source across a bounded set of calls. No runtime execution is implied. |
| **Unknown** | An edge, runtime setting or behavior not established by the selected evidence. |
| **Atlas policy** | An independently implemented decision in this repository. It may deliberately differ from the recovered behavior. |

Claim identifiers resolve in the [execution metadata receipt](evidence/rea-execution-v0.8.0.json). Each claim carries source paths, SHA-256 hashes, exact line ranges, canonical REA source nodes and retained Evidence references. The source-anchor table at the end makes the principal line ranges readable without opening the full receipt. Source bodies and full REA graphs are not published in this repository.

## Artifact identity and actual REA work

**Observed — static artifact evidence.** The supplied recovery archive has SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Its recovered source index has 16,913 entries and SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. Exact logical paths were selected from that inventory. For each selected file, the archive member's byte length and digest matched the index, the extracted local file and the retained REA source-module identity.

REA 6.10.1 analyzed the JavaScript and TypeScript as inert source through its supported CLI, following the reverse-engineer-anything skill and JavaScript application guide. The CLI entry digest was `029dbe9918c9af46f724915f255c94712b53afb8707a829fea35527a4d6a5576`. No recovered application code, device command or Redis operation was executed.

| Measure | Ordered execution and cache slice | Descriptor and result-schema closure |
|---|---:|---:|
| Selected / parsed files | 22 / 22 | 4 / 4 |
| Source bytes | 197,981 | 16,943 |
| Visited AST nodes | 21,530 | 2,289 |
| Findings | 862 | 93 |
| Parse failures | 0 | 0 |
| Complete syntax / examination | 22 / 22 | 4 / 4 |
| Application graph coverage | Partial | Complete within the selected container |
| Semantic coverage | Unknown | Unknown |
| Semantic unknowns | 7,207 | 966 |
| Reported graph truncation | None | None |

The complete retained parent Evidence records are:

- Execution/cache parent: `ev_f373ab88983a53ec66863796d02e544aac71e13f6ad4567beec99af32b41dc2c`.
- Descriptor/schema parent: `ev_4d26e7a39e82ced01dbc0951b2126392902e0a855c00319b866b1bd048920c59`.

The second producer closed newly identified command-descriptor, L2 validation and re-export gaps. It did not rerun the unchanged first slice or merge the two graphs. Together these scopes contain 26 selected source files and 214,924 source bytes. They are counts for this investigation, not a count of newly recovered files across every Atlas release.

Eleven exact module-item views reused the retained parents. A separate module/reference page returned 64 of 630 rows and was explicitly incomplete; reference rows are not a source-file count. The full parent records were used to reconcile all 26 canonical source-module identities. Producer requests, summaries, full Evidence digests and view IDs are retained in the metadata receipt.

**Unknown.** Matching the supplied recovered bytes does not establish correspondence to a running appliance build. Original carrier and source-map hashes remain inventory declarations because those carrier/map bytes were not independently rehashed in this pass. Complete syntax parsing also does not resolve dynamic dispatch, external packages, aliases or all semantic relationships. The behavioral argument below combines REA source identity and syntax observations with manual reading of the named methods and their callers.

## The original execution layers

### Device-level plan

**Observed — static.** `cliConnect` constructs a new `IpfCache` and connection-bound worker parameters. After connection, it loads the identity descriptor, supplies the resulting version to initialization selection, reduces the initialization configuration, obtains the serial number and then reduces the feature configuration. Initialization and feature results are assigned into accumulators. Feature processing checks whether the connection is still active and whether collection may continue; the serial-number branch can stop further processing and disconnect after a duplicate-device decision. [EXEC-ENTRY; SRC-EXEC01:1898–2031]

The worker expresses ordered processing through its reduce calls. Individual features can request their own nested dependencies. The selected path therefore establishes an ordered feature driver plus feature-specific command dependencies. It does not establish a complete, universal dependency graph for all supported vendors.

The worker's descriptor error handler rethrows when the descriptor is fatal or the error is `ABCommandTimeout`. Otherwise it deep-clones the descriptor's default into the result. If the overall chain resolves without an already assigned status, the worker adds `ok`. That status is compatible with earlier nonfatal default substitution. [EXEC-TASK-DEFAULT; SRC-EXEC01:1923–1929,2026–2057]

### Nested dependencies

**Observed — static.** `loadDependencies` validates a nonblank descriptor key, a function producer, a boolean fatal flag and a defined default. A missing fatal flag becomes false. It processes configuration keys through `promiseMapSeries` unless both the explicit parallel flag and API-task mode are enabled. The selected series implementation awaits each mapper before advancing. The parallel implementation waits for all settlements, then chooses the first rejected result in input order. That is different from selecting the earliest rejection in wall-clock time. [EXEC-DEPENDENCY-ORDER, EXEC-DEPENDENCY-DEFAULT; SRC-EXEC03:36–67; SRC-EXEC09:35–45,94–110]

The dependency loader has three materially different outcomes:

| Condition | Returned or propagated value | Information retained in the returned dependency structure |
|---|---|---|
| Dependency completes or is cached successfully | Loaded value | Value under the configured dependency name |
| Dependency is excluded | Descriptor default, returned by reference | No explicit excluded state in that value |
| Nonfatal dependency rejects, other than command timeout | Deep-cloned descriptor default | No explicit failure state in that value |
| Fatal dependency rejects, or error is command timeout | Error propagates | No normal dependency result |

The returned command dependencies are merged with previous dependencies; new keys replace previous entries with the same name. Exclusion and error substitution are different branches, including their copy behavior. Both can nevertheless return the same-shaped empty value. [EXEC-DEPENDENCY-DEFAULT; SRC-EXEC03:68–117]

## What the cache actually stores

### Key and ownership boundaries

**Observed — static.** The loader normally uses the descriptor's key as the local cache key. Global caching requires both a dependency global key and an API-setting prefix. An optional key-update function runs before selection, and the global dependency suffix is URI-encoded. `preventCaching` directly awaits the producer and bypasses the cache/lock path. [EXEC-CACHE-KEY; SRC-EXEC02:116–163]

**Inferred — static.** This local-key function does not independently bind command arguments, interface, version or route context. A caller may encode those into its descriptor key. Whether a particular descriptor is safe for reuse requires examining that caller; the generic key function is not evidence of an actual collision.

The CLI connection owns its local cache instance. During `finishTasks`, it clears the local namespace, removes the in-flight address and destroys the connection. Both the connection-ended handler and the finalization path call that cleanup function. This identifies cleanup ownership; it is not an exactly-once cleanup proof. The global namespace is a separate, explicit cache choice. [EXEC-CACHE-LIFETIME; SRC-EXEC01:1898,1931–1946,2057; SRC-EXEC02:165–178]

### Completed values behind a lock

**Observed — static.** A keyed lock encloses cache lookup and, on a miss, producer execution. The loader awaits the producer's result before storing the completed value with a TTL. Its lock wrapper awaits release in a `finally` block. A later hit returns the completed cached value. The object stored by this path is not the producer's in-flight promise. [EXEC-CACHE-COMPLETED; SRC-EXEC02:199–253; SRC-EXEC13:18–36]

The load result includes a status distinguishing a fresh producer value, a local-cache hit and a global-cache hit. The dependency loader destructures only `value`, dropping that cache-origin status from its returned dependency structure. Its command-start log call is also after the load resolves; that log label alone is not evidence of the instant a device command began. [EXEC-CACHE-STATUS-LOSS; SRC-EXEC02:142–162; SRC-EXEC03:82–96]

### Selected failures persist

**Observed — static.** On an uncached error carrying `useCache`, the loader writes an exception record with its name, message, stack and sanitized properties, then propagates failure. Later hits recognize that record and reconstruct selected parse, mapping and request error classes. Those classes inherit the cache flag. `ABCommandFailed` and `ABCommandTimeout` do not inherit it. This is selected negative caching subject to expiry or clearing; it is not automatic eviction of a rejected promise. [EXEC-CACHE-NEGATIVE; SRC-EXEC02:63–98,254–275; SRC-EXEC10:19–79]

An authored cache example illustrates the distinction:

| Request | Selected-source consequence, assuming the corresponding cache operation succeeds |
|---|---|
| First request for descriptor K returns parsed value V | Producer is awaited and V is stored. |
| Later request for K finds V | V is returned without another producer invocation. |
| First request for K throws a cacheable parse exception | Exception storage is initiated; caller receives the error. |
| Later request for K finds the exception record | A selected error class is reconstructed; this failure does not require another device command. |
| First request for K throws a noncacheable command failure | This negative-cache branch does not store that failure. |

These are static consequences under stated conditions, not traces captured from a device or live cache.

**Inferred — static.** The negative-cache write occurs in the catch outside the released lock and is not awaited. Another caller can therefore reach the lock before failure storage is visible. The local provider mutates its map synchronously, whereas the Redis provider awaits its client call, so the timing is provider-dependent. This is a bounded scheduling possibility, not a reproduced race or evidence of production loss. [EXEC-CACHE-FAILURE-WINDOW; SRC-EXEC02:254–275; SRC-EXEC13:30–36; SRC-EXEC15:98–120; SRC-EXEC16:83–102]

## Concrete feature: IOS/IOS XE L2 interfaces

### Inputs and command construction

**Observed — static.** Cisco IOS and IOS XE dispatch to the IOS L2 dependency function. It requests `showInterfaces` first with a fatal override, then `switchport` without one. The L2 feature descriptor itself has an empty-array default and a false fatal flag. “Required” therefore has a specific owner: the interface command is required by this feature, while the feature remains optional to the outer worker handler. [EXEC-L2-DEPS; SRC-EXEC19:82–96; SRC-EXEC20:1–13; SRC-EXEC18:350–362]

The interface descriptor selects `show interfaces` for IOS/IOS XE, with an optional suffix from the pipe helper. It dispatches parsing by vendor/family and wraps parse failures in `ABParseError`. For selected Catalyst platforms it can first request a QoS configuration dependency that informs output-drop units. Its ASA/FTD branch falls back from the detailed command to the singular command only for `ABCommandFailed`; that separate branch does not establish a universal fallback policy. [EXEC-INTERFACE-COMMAND; SRC-EXEC23:18–138]

The switchport descriptor selects `show interface switchport` for IOS/IOS XE, again with its pipe helper. Normal execution awaits dependencies, sends the command and parses the result. The SG per-interface branch is separate. Its descriptor default is an empty array and it has no fatal override. [EXEC-SWITCHPORT-COMMAND; SRC-EXEC24:14–83,119–150]

**Unknown.** The pipe helper's complete output, platform/WLC helper behavior and actual runtime settings are not closed by this selected descriptor slice. Existing Atlas parser reconstructions are separate evidence. Atlas does not collect the additional QoS dependency in this release, so its output-drop unit remains explicitly unknown.

### Mapping and validation

**Observed — static.** The IOS mapper iterates the interface observations, including a wireless CAPWAP exclusion branch. For each retained interface it chooses the first switchport observation with an exactly equal normalized name. It stringifies matched switchport values. Without a match, its helper can derive a numeric VLAN ID from a `Vl` name prefix. [EXEC-L2-JOIN; SRC-EXEC21:1–25; SRC-EXEC22:3–18]

The parent mapper checks duplicate original names, with selected vendor exceptions, then applies first-name retention through `uniqBy(name)` before validation. Mapping or validation failure is wrapped as a task-mapping error. The visible Joi branch requires the normalized name, original name and L1/L2 state fields. It validates Cisco switchport modes and string VLAN lists, expands literal `all` to `1-4095`, permits VLAN ID zero through 4095 and requires unique names in the result array. [EXEC-L2-DUPLICATES, EXEC-L2-VALIDATION; SRC-EXEC18:233–267; SRC-EXEC25:52–112,156–224]

**Unknown.** A feature flag instead selects imported JSON schemas. Those schema bodies, the shared validation wrapper and the actual flag state are not closed here. The visible Joi declaration cannot be presented as the universal schema executed by every deployment.

## Failure boundaries made explicit

The following diagram is a static control-flow summary for the selected L2 producer invocation. A completed task-cache hit can bypass that producer. The drawing omits cache internals and other features; its nonfatal branches exclude command timeout.

```mermaid
flowchart TD
    A[Worker feature loop] --> B[L2 task]
    B --> C[Required interfaces]
    C -->|value| D[Optional switchport]
    D -->|value| E[Map and validate]
    D -->|ordinary failure| F[Optional default]
    F --> E
    C -->|ordinary failure| G[Propagated feature failure]
    E -->|mapping failure| G
    G --> H[Outer feature default]
    H --> I[Continue worker plan]
    E -->|result| I
    C -->|command timeout| J[Propagate past both defaults]
    D -->|command timeout| J
```

### Optional switchport parse failure

**Inferred — static.** Assume an authored example in which the interface dependency returns two valid observations and switchport parsing then throws `ABParseError`. The cache can initiate storage of that parse exception. The nested dependency loader catches it, sees a false fatal flag and a non-timeout error, and substitutes a cloned empty switchport array. The L2 mapper can still return the base interfaces. A reader of the returned array alone cannot determine whether the optional command returned no rows, was excluded or failed. [EXEC-CACHE-NEGATIVE, EXEC-DEPENDENCY-DEFAULT, EXEC-L2-JOIN, EXEC-L2-OUTER-FAILURE]

The worker loads feature descriptors through the same cache mechanism. Consequently, if mapping after the optional default succeeds, the completed feature value can itself become a successful cached value. This follows from the worker load site, completed-value cache and nested default behavior. It does not imply that the outer worker's default array is itself stored as a successful producer return. [EXEC-ENTRY, EXEC-CACHE-COMPLETED, EXEC-DEPENDENCY-DEFAULT]

### Required interfaces parse failure

**Inferred — static.** If the required interface dependency throws, its fatal override prevents normal L2 mapping. The enclosing L2 task remains nonfatal, so the worker can clone the task's empty-array default and continue. Dependency-fatal and device-fatal are different conditions in this path. An empty L2 feature result cannot alone prove that the device has no interfaces. [EXEC-L2-OUTER-FAILURE; SRC-EXEC20:5–13; SRC-EXEC03:97–108; SRC-EXEC18:350–362; SRC-EXEC01:1923–1929]

### Timeout countercase

**Inferred — static.** `ABCommandTimeout` bypasses nonfatal substitution at both boundaries. The L2 vendor dependency dispatch returns child promises without awaiting them inside its local try; its synchronous catch therefore does not itself wrap a later child rejection. A timeout propagated by these selected calls retains its special handling. This is why the optional-failure example must not be generalized to timeout. [EXEC-L2-TIMEOUT; SRC-EXEC03:97–108; SRC-EXEC18:271–281,340–354; SRC-EXEC19:82–96; SRC-EXEC01:1923–1929]

## Atlas v0.8: an explicit derived result

**Atlas policy.** The implementation is [`derive_interface_model(identity, index)`](../atlas_collector/interface_model.py), using the shared [`ObservationIndex`](../atlas_collector/provenance.py). It qualifies IOS XE identity using signature confidence and the existing version admission in [`resolve_plan`](../atlas_collector/profiles.py). An unqualified or different-family identity returns `not_applicable` with no dependency reads. This does not alter the supplied identity, command plan or platform eligibility.

The function requests the existing `interfaces` observation for `show interfaces` and the `interfaces` parser, and the existing `switchport` observation for `show interface switchport` and the `switchport` parser. It performs no collection operation.

The observation index verifies command-record uniqueness, the final successful attempt, command/parser identity, snapshot/address/device-attempt metadata, capture path namespace, digest/byte-count metadata, parser recognition/count and the bounded row envelope. A failed transport or unknown parse cannot authorize stale facts. Its row references check inclusive one-based spans inside the decoded command body and record the line-splitting rule. Those spans are not raw-byte offsets. The index does not reread raw files; stored-byte integrity belongs to the artifact and manifest verification path.

### Result meanings

| Input condition | Derived result |
|---|---|
| Required observation unavailable or invalid | `blocked`; no derived rows. |
| Nonempty required input has no rows with acceptable attribution/projection | `blocked` with `no_attributed_interface_rows`. |
| Required input partially parsed, with independently valid rows | Retain those rows; model is `partial`. |
| Optional input missing, failed or invalid | Keep usable base rows; explain unavailable/invalid enrichment; model is `partial`. |
| Optional input partially parsed | Keep independently attributable supported values; model is `partial`. |
| Both inputs observed, with no exact name match | Enrichment is `unobserved`; the declared subset can be `complete`. |
| Optional input explicitly observed empty | Preserve `recognized_empty`; this differs from unavailable input. |
| Duplicate base names or an explicit name conflict | Retain attributable base rows; withhold enrichment as ambiguous. |
| Duplicate optional names, even with equal values | Withhold enrichment; expose bounded candidate references and count. |
| A selected field or counter is contradictory | Withhold that value, retain uncontested values and report the conflict. |

`complete` describes this declared projection and its accepted inputs. It does not establish that every possible device feature was collected, or that an interface is healthy. A missing switchport match is not evidence of routed mode, absent L2 configuration or absent VLAN membership.

Each result contains the `interface_model` key, schema version, status, reason, dependency summaries, rows, counted bounded diagnostics and source-contract claim identifiers. Each row contains the exact interface name, a typed base observation, explicit switchport state, source references and row diagnostics. Base and optional source references remain separate so an enrichment can be traced to its own capture. The function leaves its inputs unchanged and creates copies of selected values, including nested counters and VLAN lists.

### Deliberate differences

| Recovered behavior in this slice | Atlas v0.8 policy |
|---|---|
| Nonfatal command/task defaults can be empty arrays | Explicit dependency state and model status preserve the failure distinction. |
| First exact switchport match and later first-name retention | Ambiguous inputs remain visible; enrichment has no arbitrary winner. |
| Switchport values are stringified for the task shape | Existing typed Atlas observations remain typed. |
| A name prefix can provide a VLAN ID | No VLAN membership or VLAN ID is inferred from an interface name. |
| Visible schema expands `all` to `1-4095` | Existing Atlas VLAN domain is 1–4094, with symbolic `all`, observed `none` and unobserved states kept distinct. |
| Selected platform dependency informs output-drop units | Units remain unknown because that additional dependency is not collected. |
| Descriptor values and selected errors can be cached | This release adds no generic cache or scheduler to the derived layer. It consumes attempt-bound observations. |

Explicit administrative shutdown already observed by the parser may be preserved. Operational up/down does not establish configured administrative up. Counters remain exact bounded integers; missing is distinct from zero. No counter delta, rate, health, forwarding, physical-link or redundancy inference is added.

### Bounds and checks

The projection admits at most 4,096 rows per dependency, 100 global diagnostic records with the full diagnostic count, 32 diagnostic codes per output row, 16 displayed references for ambiguous enrichment, 512 characters per selected text field and 1,048,576 copied VLAN IDs. Exceeding a bound withholds the affected value or rows and prevents a complete result. Candidate reference omission is counted. Unsupported text is not silently truncated into a supposedly complete observation.

The dedicated [interface model tests](../tests/test_interface_model.py) contain 27 independently authored tests. They cover successful joins, exact names versus aliases/case/prefixes, optional empty versus unavailable, stale facts after failures, partial inputs, duplicate and conflicting names, source-span failures, wrong parser/attempt attribution, zero and large integers, administrative-state restraint, symbolic VLAN states, copied-value bounds and deep input immutability. The focused run passed. These tests do not execute recovered vendor code or contact devices, and their pass count is not an appliance parity claim. Release-wide validation is reported separately in this repository's validation results.

## Remaining unknowns

The selected sources do not establish actual runtime feature flags, cache TTL settings, deployed Redis lock behavior, dynamic dispatch across every vendor, real command outputs or running-appliance equivalence. Alias imports and external package edges remain partially unresolved. The imported JSON schema bodies, common validation wrapper, pipe helper and wireless/CAPWAP details are explicit unfinished edges in this pass.

The key function alone does not prove argument-safe cache reuse, and the unawaited failure-write path alone does not prove a production race. Additional claims would require the corresponding caller/configuration or runtime evidence. The new Atlas model resolves a concrete, supported dependency/result problem while keeping those limits visible.

## Source anchors

All line ranges below refer to the exact recovered file hash in the metadata receipt. They are source-text anchors, not line offsets in an executed bundle. The principal claim labels are preserved so the receipt and implementation provenance use the same identifiers.

| Claim | Label | Source anchors |
|---|---|---|
| `EXEC-ENTRY` | Observed — static | SRC-EXEC01:1898–2031 |
| `EXEC-TASK-DEFAULT` | Observed — static | SRC-EXEC01:1923–1929,2026–2057 |
| `EXEC-DEPENDENCY-ORDER` | Observed — static | SRC-EXEC03:36–51; SRC-EXEC09:35–45,94–110 |
| `EXEC-DEPENDENCY-DEFAULT` | Observed — static | SRC-EXEC03:50–117 |
| `EXEC-CACHE-KEY` | Observed — static | SRC-EXEC02:116–163 |
| `EXEC-CACHE-COMPLETED` | Observed — static | SRC-EXEC02:199–253; SRC-EXEC13:18–36 |
| `EXEC-CACHE-NEGATIVE` | Observed — static | SRC-EXEC02:63–98,254–275; SRC-EXEC10:19–79 |
| `EXEC-CACHE-FAILURE-WINDOW` | Inferred — static | SRC-EXEC02:254–275; SRC-EXEC13:30–36; SRC-EXEC15:98–120; SRC-EXEC16:83–102 |
| `EXEC-CACHE-STATUS-LOSS` | Observed — static | SRC-EXEC02:142–162; SRC-EXEC03:82–96 |
| `EXEC-CACHE-LIFETIME` | Observed — static | SRC-EXEC01:1898,1931–1946,2057; SRC-EXEC02:165–178 |
| `EXEC-L2-DEPS` | Observed — static | SRC-EXEC20:1–13; SRC-EXEC19:82–96; SRC-EXEC03:50–51; SRC-EXEC18:350–362 |
| `EXEC-L2-JOIN` | Observed — static | SRC-EXEC21:1–25; SRC-EXEC22:3–18 |
| `EXEC-L2-DUPLICATES` | Observed — static | SRC-EXEC18:233–267 |
| `EXEC-L2-VALIDATION` | Observed — static, flag-dependent | SRC-EXEC25:52–112,156–224 |
| `EXEC-L2-OUTER-FAILURE` | Inferred — static | SRC-EXEC20:5–13; SRC-EXEC03:97–108; SRC-EXEC18:350–362; SRC-EXEC01:1923–1929 |
| `EXEC-L2-TIMEOUT` | Inferred — static | SRC-EXEC03:97–108; SRC-EXEC18:271–281,340–354; SRC-EXEC19:82–96; SRC-EXEC01:1923–1929 |
| `EXEC-INTERFACE-COMMAND` | Observed — static | SRC-EXEC23:18–97,99–138 |
| `EXEC-SWITCHPORT-COMMAND` | Observed — static | SRC-EXEC24:14–83,119–150 |

The following full hashes identify the files used in those arguments. The [receipt](evidence/rea-execution-v0.8.0.json) carries all 26 selected source records, byte counts and exact REA identities.

| Source ID and recovered logical path | SHA-256 |
|---|---|
| SRC-EXEC01 — `packages/discovery-shared/src/worker/app.js` | `e9dbc21821f47c35393e9408d66c735e6f1ba32df24891f4db981a633b0c544f` |
| SRC-EXEC02 — `packages/discovery-shared/src/lib/IpfCache.ts` | `9c21e46ba99cb3cd5d46e52858ee8e7b2df9417cb7e4bee10461db90a33f4b59` |
| SRC-EXEC03 — `packages/discovery-shared/src/worker/configuration/commands/loadDependencies.ts` | `80e4814e5b125ef74c368194431ba8201aaa0f07eef0559eb06e7cf8fb631c2f` |
| SRC-EXEC09 — `packages/backend-utils/src/lib/promise.ts` | `86d821632dbf8ce2a8dc29a071f5bc611577f532859597fc05e40f7718dd7a12` |
| SRC-EXEC10 — `packages/backend-utils/src/lib/errors/exceptions.ts` | `45b88ea626b31b2c5dd8beca8fbf910002f4639d0f89e1c5d9eb46c6bf55d0ac` |
| SRC-EXEC13 — `packages/locks/src/types/Lock.ts` | `5ca819dc32ab6144376bf9536e5490ee06d96d3f52842f4ca9a15047d9cbfaef` |
| SRC-EXEC15 — `packages/cache/src/providers/Local.ts` | `a747075264486ae349560b317e2cd55454f9f0201ba71d7cee790c88d4cb8f4a` |
| SRC-EXEC16 — `packages/cache/src/providers/Redis.ts` | `eac39b7bacb407cc325d45293c84b7e79d047c647ab1b2ab63af4b91354e74f1` |
| SRC-EXEC18 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/index.js` | `ccacccd0d5c37e371277a10c0e30ebca9bd135ab54981dcaa34434b7f34739b3` |
| SRC-EXEC19 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/cisco/index.js` | `ebe78ccc7ac57e623efd98ff435c81f17564eadc8e915272eb4f67f1d370ea07` |
| SRC-EXEC20 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/cisco/ios/getDependencies.js` | `dff1c68ec3dbb17ff32388d699063069a457507e6752dbee7a503c5d9c39fcf8` |
| SRC-EXEC21 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/cisco/ios/mapResult.js` | `42770942ed03d1d60ff982f95afb6f2b8e72f1a100f7da2c8e9ba83f6f372f91` |
| SRC-EXEC22 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/cisco/helpers.js` | `c5dec74ebef42b40d3f2ef3b2a0f7fe5127cd50a5e88714a07f84b668968014c` |
| SRC-EXEC23 — `packages/discovery-shared/src/worker/configuration/commands/cisco/showInterfaces/index.js` | `6be7144d41276920224d1a961a0e83cf715b72883b866686c1cd45f85c7cac33` |
| SRC-EXEC24 — `packages/discovery-shared/src/worker/configuration/commands/cisco/switchport/index.js` | `124833f39451e262b353efdfe3d8f3fd722077b8b58bb56fc1bf6e79fd0d6226` |
| SRC-EXEC25 — `packages/discovery-shared/src/worker/configuration/tasks/l2Interfaces/validate.js` | `de4e1b31fc9a38c2ab5a17eea62638db55115fd0b7bcadc275fbf7f6330890e7` |
