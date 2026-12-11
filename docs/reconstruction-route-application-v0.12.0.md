# Route application, identity and persistence reconstruction — v0.12.0

This pass follows route observations past command parsing into recursive next-hop enrichment, CEF projection, validation, persistence inputs and three route-query methods. It finds behavior that an architecture diagram would miss: a recursive cache distinguishes parent VRF but omits leak VRF from its reuse check; equal-length covering routes are selected by first match; CEF can replace or collapse observations; validation can remove routes after CEF has been constructed; and the three query methods answer different questions about route availability.

These findings are **inspected source behavior and explicitly labeled inferences**. Recovered JavaScript, SQL and appliance binaries were not executed. The chapter does not claim that an identified counterexample occurred on a deployed appliance. It also does not claim that Atlas implements the recovered FIB, CEF or Postgres pathlookup engine.

Study date: **2026-12-11**. The [machine-readable evidence receipt](evidence/rea-route-application-v0.12.0.json) contains every source identity, canonical REA reference, item-view identity, claim, byte range and slice hash. Claim IDs below refer to that receipt. It also retains the full twelve-case input-variation matrix, including the distinction between a source implication and a proposed original Atlas invariant.

## 1. What is newly substantiated

The earlier [route/VRF chapter](REA-ROUTES-VRFS.md) and [named-VRF chapter](REA-NAMED-VRF-ROUTES.md) established command selection, parser forms and the original Atlas planning boundary. This pass adds **17 newly selected source bodies, 162,032 bytes**, without re-running their earlier producers. Five source memberships are reused from two complete retained parents: native-VRF helpers/constants, update-device dispatch, model lookup and the inherited insert implementation. The denominator is **17 fresh modules + 5 reused memberships = 22 source memberships**, not 22 freshly analyzed modules.

| Bounded source group | Source IDs | New question answered |
|---|---|---|
| Route task, Cisco/IOS dispatch, dependencies, mapper, shared helpers and validator | S01–S07 | Which branches alter or reject observations before storage? |
| Route and CEF writers | S08–S09 | Which inputs are stamped, projected and sent to model methods? |
| Route/CEF generated models and model registry | S10–S11, S17 | Which concrete model receives each named write? |
| Route transformer and shared transformer machinery | S12–S14 | How do omission, null, zero and declared fields reach insert formatting? |
| Pathlookup routing provider and row adapter | S15–S16 | How do range lookup, existence and single-IP lookup differ? |
| Reused native-VRF and persistence dispatch bodies | R01–R05 | Which existing facts close local bindings without repeating a producer? |

All source IDs use the `RTAPP120-` prefix. Source bytes were extracted from the pinned, hash-verified recovered-source archive and checked against the original-source index. Original carrier and source-map hashes remain inherited index metadata; they were not independently recreated from carrier files.

REA ran once on the 17-file selection with summary-first output and a complete retained parent. All 17 files parsed, with zero parse failures. Canonical source-module pages were read before 22 exact item views. Application coverage remains **partial** and semantic coverage **unknown**, including **5,672 semantic-graph unknowns**. Neither a complete page nor a successfully parsed module means that every function, import, branch or runtime path was audited. This study makes no all-757-package claim. [RTAPP120-C31]

## 2. Default, named and fallback inputs do not follow one unconditional path

The Cisco dispatch body sends IOS and IOS XE to the same IOS dependency and mapper exports. The task calls dependency loading before mapping, then awaits validation inside its mapping error boundary. It declares an empty route/CEF default and a nonfatal task flag. Those declarations describe the selected code; they do not prove successful collection or the runtime consequences of every imported helper. [RTAPP120-C01]

The IOS dependency body first requests default routes, routes in VRFs, MPLS-interface information and selected IPv6 inputs. Its second load depends on the MPLS-interface result's length: **strictly zero** selects the IPv4 interface command alone; the other branch also requests two CEF inputs. When command dictionaries are merged, keys from the first load overwrite duplicate keys from the second. Default-gateway loading is reached only when neither default-route nor named-route length is truthy. This is a branch on the selected value, not proof that every requested command completed or that an empty table is authoritative. [RTAPP120-C03]

The mapper concatenates default-route observations first and named-route observations second. It passes an empty own-address list to the shared IPv4 route mapper, along with the available IPv4 interface observations. Context fields remain part of each route; concatenation does not establish that two routing domains are equivalent. The native IOS/IOS XE VRF constant is the empty string, supplied through the reviewed native-VRF helper. Atlas's explicit default-table provenance remains a separate representation. [RTAPP120-C02–C04]

The order of the next two branches matters. A nonempty combined CEF input causes an immediate return through the CEF enrichment helper. Only the other branch can synthesize a DGW default route from a truthy default-gateway input when mapped routes are empty. Thus **nonempty CEF input can bypass default-gateway synthesis even when none of its records qualifies for MPLS next-hop replacement**. That consequence follows from two distinct predicates; it is not a claim about whether an appliance commonly produces such input. [RTAPP120-C05–C06]

For a sole DGW route, the selected code takes the first interface in native context whose address range contains the gateway. Missing interface VRF defaults to native in this branch. A match supplies the interface name; no match emits an error. A containing subnet is useful for choosing a next-hop interface, but it is not evidence that the gateway IP is a local address owned by that device. Overlapping native-context interface ranges are an order-sensitive case worth retaining. [RTAPP120-C06]

## 3. Recursive resolution has several distinct identity rules

### First covering route versus ranked query results

The shared IPv4 mapper sorts a copy by descending prefix length, then takes the first route satisfying its range, VRF, nonempty-next-hop and current-route-exclusion predicates. That selection does **not** compare administrative distance or metric. The outer mapping still traverses the original route array. Consequently, a reconstruction must distinguish “first eligible route in the mask-sorted candidates” from a full route-selection algorithm. The later SQL methods introduce their own administrative-distance ordering; they do not retroactively define the earlier mapper's choice. [RTAPP120-C07, C23, C25]

The recursive guard is also narrower than a generic “five hops maximum.” Interface-bearing next hops return immediately. Leak-only next hops without an IP return before range lookup. Recursive descendants pass a maximum of five and an incremented counter; the unresolved lookup path stops when the counter exceeds that maximum. Terminal-interface checks occur before that guard. No complete forwarding-depth qualification is established here. [RTAPP120-C09]

### Parent VRF is guarded; leak VRF is absent from cache validity

The cache is indexed by next-hop IP. Each entry stores resolved next hops and the **parent route VRF**, and reuse checks equality with that parent VRF. This guard matters: the source does not simply reuse every equal IP across all VRFs. An A/B/A sequence of parent VRFs causes a different-context recomputation and replacement of the single IP slot. [RTAPP120-C08]

Fresh resolution separately derives a search VRF from an explicit leak context or the parent VRF. That search context does not participate in the cache reuse check. Consider two unresolved next hops with the same IP and parent VRF, where the first explicitly leaks into A and the second into B. A and B may have different covering interfaces. The second observation can encounter a cache entry computed using the first leak context. Reversing the observations is therefore a concrete source-derived counterexample to treating IP plus parent VRF as the complete identity. **This is an inference from the inspected expressions; no recovered body was executed to obtain a result.** [RTAPP120-C08, C27]

### Property presence and truthiness are different decisions

Interface-based leak inference runs only when the `vrfLeak` property is absent. A present empty property suppresses that inference. When inference does run, it chooses the first exactly matching interface name; the lookup itself has no interface-VRF predicate. Duplicate names in different contexts therefore require careful treatment rather than an assumption of unique ownership. [RTAPP120-C11]

Recursive merging omits child AD, metric and age so those fields stay with the original next hop. In the branch where the child supplies an IP that is not an own address, preserving the original VNI uses a truthiness test. An original positive VNI takes the preservation branch; zero takes the branch that permits a child VNI to overwrite it. That is a specific branch distinction, not a general statement that every zero field is discarded. [RTAPP120-C10]

### Next-hop deduplication does not deduplicate outer observations

Each mapped route's next-hop list is deduplicated by deep equality. The outer route list is processed in series without a route-level deduplication pass, and the selected writer maps every supplied route into its insert input. This distinction supports keeping observation multiplicity separate from normalized next-hop lists. It does not establish the outcome of unexamined database uniqueness constraints. [RTAPP120-C12, C20]

## 4. CEF is a lossy derived projection

The MPLS enrichment helper records qualifying CEF next-hop lists by VRF, prefix and mask. A record qualifies when at least one next hop has an array-valued label stack; an **empty array qualifies**. Later qualifying entries overwrite earlier entries with the same key. Because instance input is concatenated before detail input, a qualifying detail entry can replace the earlier instance list. Matching nonempty lists replace a route's entire next-hop list, rather than merging individual next hops. [RTAPP120-C05]

CEF formatting then has three projections with different grouping and exclusion rules:

| Projection | Selected identity and filtering behavior | Information not retained as a grouping dimension |
|---|---|---|
| Next-hop IP | Requires IP and interface properties, filters selected protocols and IP/interface patterns, excludes OID next hops, groups by next-hop IP then interface, and makes prefix keys unique | VRF and complete route observations |
| Interface only | Builds a prefix exclusion list from selected protocol forms, excludes matching prefix strings, then groups remaining interface-only entries by interface; prefix list construction retains multiplicity | VRF in both exclusion and grouping |
| OID | Groups OID-bearing interface next hops by OID, interface and unique prefix | VRF and complete route observations |

The formatter concatenates these projections in that order. Equal projected keys can collapse observations from separate VRFs. The interface-only prefix exclusion is particularly subtle: a connected/local-form prefix in one VRF can exclude an otherwise eligible interface-only route to the same prefix in another. These are consequences of the selected projection keys, not evidence that an actual topology edge was incorrectly created. [RTAPP120-C13–C15, C28]

The CEF writer receives this reduced representation. It conditionally adds next-hop OID and IP through separate truthiness checks, initializes the trace-cache flag for an IP-bearing entry, and calls an interface helper with snapshot, device ID and interface name. It does not pass a VRF argument to that helper. The selected CEF model also has no explicit VRF column. **The exact imported `loadL3Interface` path is absent from the indexed archive**, so this pass does not infer its resolution behavior or substitute a similarly named loader. The bounded search and its corpus denominator are retained. [RTAPP120-C22, C29]

## 5. Validation can change route counts after projection

The selected route validator requires prefix/range/mask fields, a nonempty next-hop list, nonempty protocol and string VRF. Its next-hop shape accepts optional nonnegative AD, metric and age and declares paired presence for IP/IP-long, VTEP/VTEP-long and OID/original-OID. At least one next-hop property must be non-undefined. The imported IP schemas and dependency runtime are not newly qualified by this chapter. [RTAPP120-C16]

Mapping occurs before validation. For each IPv4 route, the validator accumulates the parsed result or catches a parse failure, emits an error and omits that row if the callback returns. The envelope then carries forward the existing CEF field. It does not rebuild CEF from the surviving route rows, and it does not require a nonempty route array when paired route/CEF fields are present. [RTAPP120-C17]

This creates a useful boundary case: a mapped route can contribute to a CEF projection and then fail route validation. The selected code does not by itself establish a one-to-one relationship between accepted route count and CEF content. A collector or inspector should therefore distinguish command availability, raw observations, rejected records, accepted records and derived projections. An empty accepted list alone cannot answer all of those questions.

## 6. Persistence inputs are closed more deeply, with explicit remaining gaps

The reused update-device dispatcher places route writes in an awaited group before the later CEF-writing group. The route writer reads the message route list, spreads each row and then overwrites device and snapshot IDs from its context. It passes the resulting array to the registered `vRoute` model with no conflict options. The selected registry binds that name to the generated Route class, which inherits the reviewed Postgres base model. [RTAPP120-C18–C19]

The inherited `createMany` body returns immediately for empty input. Otherwise it chunks the optionally ordered input records, then formats records inside each chunk callback; conflict-key ordering, merge and ignore behavior are conditional options. With no supplied transaction, its insert callback runs through a database transaction. A caught database error is delegated to the error handler and rethrown. This closes the selected write construction more precisely than an arrow labeled “save routes,” while leaving actual database constraint outcomes unobserved. [RTAPP120-C20]

Insert formatting uses a declared collection transformer. For the selected route fields, undefined values are omitted, explicit null is retained where the helper returns a value, strings remain text, numeric values passed through the text helper become strings, and numeric zero survives the ordinary value helper. The transformer dispatcher enumerates declared fields, so spreading an input route at the writer does not mean every arbitrary property is necessarily inserted. [RTAPP120-C21]

One material gap remains: the generated route transformer passes an existing `network` field through text, while the single-IP query casts that field to INET for containment. The selected writer only adds context attribution; no prefix/mask-to-network computation is closed by this chain. Range lookup instead uses numeric bounds. A database default, trigger, migration or earlier producer may supply `network`; those possibilities were not audited. **The gap is evidence of incomplete reconstruction, not a demonstrated deployed database defect.** [RTAPP120-C26]

## 7. The three query methods have different contracts

The pathlookup provider was selected as an inert source body. This chapter reviews only the three methods below and the small row adapter, not every provider method or their callers. No SQL was executed.

| Method | Scope and address predicate | Protocol treatment | Ordering/result behavior |
|---|---|---|---|
| `getRoutes` | Snapshot, device, exact VRF and intersecting address range | Explicitly excludes the literal `hmm` in both family branches | `UNION ALL`; mask descending, then minimum next-hop AD per route, with 255 substituted for missing/null AD |
| `hasRoutes` | Snapshot and device; no VRF or range argument | Same explicit exclusion | Tests whether either family has a matching row; answers a device-wide availability question |
| `getRouteForIp` | Snapshot, device, exact VRF and INET containment; IPv4 uses `network` | No corresponding `hmm` exclusion in the selected method | Same mask/minimum-AD ranking, one row per family branch, then first returned row or null |

The row adapter converts IP bounds to BigInt; it does not add ranking, deduplication or routing-context normalization. Missing AD receives a fallback through the SQL expression, while AD zero remains zero. Metric and an explicit row-ID tie breaker are absent. The selected source therefore does not establish which exactly tied row a real database returns. A device-wide availability result also cannot establish that a particular VRF contains a usable route. [RTAPP120-C23–C25]

## 8. Twelve counterexamples and their original Atlas implications

The receipt gives complete source anchors and input variations. These are **unexecuted source-derived cases**, not twelve passing vendor tests. The last column states a design or verification obligation for original Atlas work; completion of a particular authored check must be supported by the separate implementation validation record.

| Case | Input variation | Source question exposed | Original Atlas obligation |
|---|---|---|---|
| SC01 | Equal-mask covering routes with different AD/metric and interfaces; permute them | First-match mapper selection differs from query ranking | Preserve competing observations and order-independent ambiguity |
| SC02 | Same next-hop IP and parent VRF, different explicit leak VRFs | Leak context is absent from cache reuse validity | Keep every routing-context dimension in a future resolution identity |
| SC03 | Same IP under parent VRFs A/B/A | The parent-VRF guard causes recomputation; it must not be omitted from the analysis | Do not combine contexts solely because addresses match |
| SC04 | Absent versus empty leak property; VNI zero versus positive | Presence and truthiness choose different branches | Preserve absence and valid zero values explicitly |
| SC05 | Duplicate interface names across VRFs; overlapping native interface ranges | First interface-name or gateway-range match | Leave ambiguous ownership non-correlatable |
| SC06 | Duplicate next hops, duplicate outer routes and one conflicting observation, in multiple orders | Inner deduplication differs from outer observation preservation | Attribute every observation and propagate conflicts to the whole identity group |
| SC07 | Repeated CEF key, later empty label-stack array; unusable but nonempty CEF input | Later qualifying overwrite and early fallback bypass | Expose enrichment provenance and distinguish nonempty from usable input |
| SC08 | Equal projected keys across VRFs; connected prefix in one VRF and interface-only route in another | VRF-free grouping and prefix exclusion | Do not promote this projection into cross-VRF ownership or topology proof |
| SC09 | One invalid route after CEF was already built | Row rejection does not rebuild CEF | Separate raw, rejected, accepted and derived counts |
| SC10 | `hmm` and non-`hmm` rows in different VRFs | Availability scope and filter contracts differ | State scope with every availability result |
| SC11 | Missing AD, AD zero and equal AD with different metrics | Fallback values and unresolved ties | Retain zero and preserve tied alternatives |
| SC12 | Empty/duplicate input, mismatched incoming attribution, absent/null network and numeric zero | Context stamping, transformer omission and missing network generation | Keep collection attribution immutable and unknowns explicit |

Source reconstruction and original implementation validation remain separate evidence tracks. The independently discovered Atlas duplicate-conflict propagation defect concerns how Atlas marked repeated observations; the recovered helper instead performs deep next-hop deduplication and preserves outer rows. This chapter does not claim the two engines share that defect. The source study supplies concrete questions, while authored Atlas tests establish the original implementation's behavior. [RTAPP120-C12, C30]

## Review status and remaining work

The retained claim ledger has **31 claims, 28 with source anchors, 69 anchor memberships and 59 distinct byte ranges**, plus the twelve scenario records. Independent review passed after two wording corrections: chunking precedes per-chunk formatting, and numeric values passed through the text helper become strings. The reviewer independently checked all 22 source memberships, three complete parents, 69 claim anchors and 30 scenario anchors, with zero open findings. The evidence receipt pins the reviewed claims, sources and cases. Byte identity, semantic review and authored implementation testing remain separate checks.

The highest-value missing evidence is the exact CEF interface helper, generation of the route `network` field, the applicable deployed database constraints/triggers, and actual callers of the three query methods. Imported error callbacks, shared schemas and dependency libraries were not executed. IPv6 mapping internals, BGP-advertised tables, other vendor families and all other functions remain outside the cited semantic review. These boundaries keep the reconstruction useful without turning partial static evidence into a claim of full appliance equivalence.
