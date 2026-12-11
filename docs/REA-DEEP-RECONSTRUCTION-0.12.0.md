# Deeper collection-engine reconstruction — v0.12.0

This release adds a complete syntax census of the available indexed source, two focused REA studies, independent source-review loops, and an executed repair in the original Atlas engine. It makes the boundary between **available code**, **parsed code**, **reviewed behavior** and **executed behavior** explicit.

**We cannot honestly claim that every function in all 757 packages was semantically audited, or that every appliance code path was executed.** The available evidence does not establish a 757-package inventory. This pass does establish 16,913 byte-verified indexed source files and 58,922 body-bearing function/method nodes. Those are syntax counts, not semantic-audit or runtime-coverage counts. The [coverage chapter](REA-COVERAGE-v0.12.0.md) and [census receipt](evidence/rea-census-v0.12.0.json) define the exact denominators and remaining provenance gaps.

Study date: **2026-12-11**. The code remains an engineering preview. Read the [validation record](VALIDATION-0.12.0.md) for the actual qualification and GitHub delivery state; local evidence must not be mistaken for a completed hosted matrix.

## Read the reconstruction in this order

| Step | Read | What you can assess |
|---|---|---|
| 1 | [Coverage and source census](REA-COVERAGE-v0.12.0.md) | Which files exist, which syntax was counted, and which broad claims remain unsupported |
| 2 | [Route application, identity and persistence](reconstruction-route-application-v0.12.0.md) | Recursive selection, cache context, CEF projection, rejection, insert construction and query differences |
| 3 | [Artifact replay, staging and cleanup](reconstruction-replay-boundaries-v0.12.0.md) | Provider identity, resource ownership, encoding, replacement keys and cleanup error boundaries |
| 4 | [Original Atlas route conflict repair](route-conflicts-v0.12.0.md) | A reproduced order-dependent defect, its bounded repair, and concrete before/after checks |
| 5 | [Independent review](REVIEW-0.12.0.md) and [validation](VALIDATION-0.12.0.md) | What reviewers challenged, what changed, and what actually ran |

## 1. The evidence layers have different meanings

| Layer | Evidence established in this pass | What it does not establish |
|---|---|---|
| Source availability | All 16,913 indexed bodies, 35,456,999 bytes, agree with the pinned archive and source index | Complete appliance files, dependencies, deployed binaries or source-map regeneration |
| Syntax inventory | All indexed bodies parsed; 58,922 function/method nodes across logical paths; 58,314 after content-and-grammar deduplication | That every function's behavior or every dependency was understood |
| New selected source study | 26 fresh source bodies, 185,721 bytes; seven reused memberships; six complete REA parents used | A new whole-corpus semantic analysis, or common-build equivalence for every historical excerpt |
| Behavioral claims | 58 claims across the two new chapters; 54 anchored claims and 111 claim-anchor memberships | That an anchor covers an entire function, file, package or runtime path |
| Conditional scenarios | 24 source-derived cases that challenge broad architectural assumptions | 24 executed appliance tests or 24 production incidents |
| Original Atlas execution | 874 local test methods, all ten local SSH methods, before/after route probes, demo and package checks | Vendor appliance execution, production hardware qualification or full engine parity |

The selected-study total has 33 source memberships: 32 indexed originals and one retained historical emitted excerpt. Fresh selection and reuse are reported separately. REA parsed inert files; it did not import or execute recovered modules. Its complete retained Evidence supports reopening exact module/item views, while application coverage remains partial and semantic unknowns remain visible. Source paths, full hashes, byte ranges, slice hashes and parent/module/view identities are retained in the two claim receipts.

The census used an analyst-owned AST inventory over the full indexed corpus. It is not mislabeled as a full-corpus REA semantic audit. An independent pass reopened every source body and verified all 117,844 recorded full-node/body byte spans, including hashes and line/column conventions. That second pass did not independently reparse the AST or prove the parser found every possible semantic callable. [Coverage details](REA-COVERAGE-v0.12.0.md).

## 2. Route application is not one uniform selection operation

The new route study follows inputs beyond command parsing. Several boundaries can change which observations survive or how they are represented:

```mermaid
flowchart TD
    A["Default and named route observations"] --> B["Recursive next-hop mapping"]
    C["CEF observations"] --> D["CEF replacement and projection"]
    B --> D
    D --> E["Validate route records"]
    E --> F["Accepted route rows"]
    E --> G["Rejected route rows"]
    D --> H["Previously built CEF"]
    F --> I["Route persistence inputs"]
    H --> J["CEF persistence inputs"]
```

This diagram describes the selected static ordering. It does not prove that an appliance executed the chain. In particular, validation can drop a route after the CEF projection has already been built; the selected envelope carries that CEF forward. Accepted-route count and CEF content therefore need separate provenance. [RTAPP120-C16–C17](evidence/rea-route-application-v0.12.0.json).

### New behavior that an architecture overview would miss

| Finding | Exact distinction | Why it changes the reconstruction |
|---|---|---|
| Recursive selection differs from SQL ranking | The mapper sorts by mask and selects the first eligible covering route. Later queries add minimum next-hop AD; metric and an explicit tie breaker are absent. | A generic “best route” function would erase different selection policies and unresolved ties. |
| The recursive cache has a partial context key | It is indexed by next-hop IP and checks parent VRF for reuse. The explicit leak VRF used for fresh lookup is absent from that reuse check. | Same IP and parent VRF with different leak contexts is a conditional order-sensitive case. The parent-VRF guard must still be represented. |
| Presence differs from truthiness | A present empty leak property suppresses inference. One VNI-preservation branch uses truthiness, so zero takes a different branch. | Missing, empty and valid zero values cannot be collapsed into one state. |
| Nonempty CEF differs from usable CEF | Nonempty CEF input takes the early enrichment return, even if no record qualifies for replacement. An empty array-valued label stack can qualify a record. | Default-gateway fallback and MPLS replacement use different predicates. |
| Projection loses identity dimensions | Selected CEF grouping keys and an interface-only prefix exclusion omit VRF. | A reduced projection cannot be treated as complete routing-context or endpoint ownership evidence. |
| Availability has different scopes | `hasRoutes` is device/snapshot-wide; `getRoutes` is VRF/range-specific; `getRouteForIp` has different protocol filtering. | A device-wide availability result cannot answer a particular VRF's forwarding question. |

The [route chapter](reconstruction-route-application-v0.12.0.md) gives exact inputs, source claims and twelve conditional cases. It also closes the writer/model/transformer chain more deeply. The writer stamps snapshot and device attribution, the inherited insert routine chunks input before formatting each chunk, and declared transformers determine which fields enter storage. Undefined, null and zero remain distinct where the selected helpers preserve them.

Some links remain open. The exact imported CEF interface helper is absent from the indexed archive. Generation of the route `network` field is not closed, even though one query later casts it to INET. Applicable constraints, triggers and actual query callers are not qualified. These are explicit reconstruction gaps, not demonstrated deployed database defects. [RTAPP120-C18–C29](evidence/rea-route-application-v0.12.0.json).

## 3. Replay and cleanup need separate error and effect records

The second study follows the indexed staging provider and separately exposed cleanup helpers. It does not splice a historical minified alias and a newer indexed factory into a proven common-build runtime.

| Finding | What the inspected source supports | Remaining boundary |
|---|---|---|
| Provider cache identity | A truthy provider cached under database name plus provider key can be returned when later handle/model arguments differ. | Configuration lifecycle, actual callers and deployed process lifetime |
| Connection ownership | Acquisition occurs before `try`; release is awaited in `finally`. A release rejection can replace an earlier rejection. | Actual pool behavior and any external owner |
| Empty input | No early return prevents preparation, COPY and insertion for an empty batch when dependencies succeed. | Preparation procedure and actual changed rows |
| Encoding | Metadata is directly interpolated with control delimiters; raw data uses JSON serialization. | Upstream admissible metadata and actual database effects |
| Replacement identity | Visible SQL requests conflict handling on snapshot/type/name and a conditional raw-data replacement, with no run key in that target. | Missing DDL, nullability, constraints, transaction ownership and commit outcome |
| File preference | A selected malformed device file does not trigger a second decoding attempt with the cloud file. | External retry/coordinator behavior |
| Effect before bookkeeping | After successful reading and field extraction, removal precedes log-path derivation and task-ID filtering. | External recovery and whether such metadata reaches the helper |

A precise cleanup case illustrates the need for source-review loops. A valid JSON `null` root can fail during destructuring before removal. An object with a missing `logFile` can pass extraction, be removed, and then fail at path derivation. Setting `removeLogs=false` does not skip that path derivation. The source reviewer required this distinction before closing the claim. A returned task-ID list is consequently not a complete removal ledger without additional metadata/caller guarantees. [REP120-C18–C24](evidence/rea-replay-boundaries-v0.12.0.json).

The [replay chapter](reconstruction-replay-boundaries-v0.12.0.md) records twelve conditional cases and exact negative-search boundaries. The staging SQL resource and preparation body are missing. No database, broker or recovered helper was executed for these claims. The method's lack of an explicit transaction does not prove that no external transaction exists.

## 4. The reconstruction produced a separately tested Atlas repair

Atlas preserves route observations rather than implementing the recovered CEF/SQL engine. The new checks found that its conflict marking compared a duplicate group with its first member and failed to propagate a later contradiction to every earlier equal duplicate.

For three observations with the same retained identity, the old result depended on order:

| Metrics in input order | Before: conflict flags | After: conflict flags |
|---|---|---|
| 20, 20, 30 | true, false, true | true, true, true |
| 20, 30, 20 | true, true, false | true, true, true |
| 30, 20, 20 | true, true, true | true, true, true |

The repair retains all observations and makes group conflict monotonic: once a retained member contradicts the group, all earlier and later retained members carry the flag. Equal repetitions remain duplicates without a contradiction. Routing context and next-hop VRF keep their existing identity boundaries. An omitted observation beyond the row/path budget cannot introduce an accepted fact.

The inspector now displays recorded prefix and next-hop conflicts separately from parse completeness. A conflict after its eight-path preview still produces a row-level warning. Historical reports are displayed as recorded; they are not silently reparsed to invent new flags.

The finite probe used all three- and four-item tuples over three metric values, for prefix and next-hop groups in three context cases. Before the repair, **396 of 648 cases failed** the group-consistency expectation; after the repair, **648 of 648 passed**. An independent reviewer added eight boundary cases, including the last retained route and the first omitted route, plus six display checks. The implementation adds 15 unit/integration methods; the complete local suite has 874 methods. These counts have different denominators and must not be added into an appliance path-coverage total. [Repair contract](route-conflicts-v0.12.0.md), [validation](VALIDATION-0.12.0.md).

## 5. The review loops changed the result

| Loop | Challenge | Resolution |
|---|---|---|
| Corpus inventory → independent record check | Can every counted source and recorded function/body span be reopened and hashed? | All 16,913 source bodies and 117,844 spans verified; syntax inventory still distinguished from semantics |
| Route author → independent source reviewer | Does persistence format before chunking, and which way does text conversion operate? | Corrected chunk-before-format ordering and numeric-to-text wording; all 31 scoped claims and 12 cases reviewed |
| Replay author → independent source reviewer | Is parsing success sufficient to reach deletion, and is the helper binding positively anchored? | Added successful field extraction to the precondition, distinguished null from missing log metadata, and added the exact import anchor |
| Atlas repair → independent implementation reviewer | Do late contradictions, budget limits, context partitions and hidden preview paths retain the intended flags? | Eight extra boundary cases and six display checks passed |
| Qualification → independent raw-log check | Do warning/debug lines split a test header from its result? | Corrected the analyst's result parser; the same untouched log proves all 874 outcomes, including all ten SSH methods |

An initial census helper counter also mishandled the key `constructor` through a plain JavaScript object. Its partial attempt is retained; a null-prototype counter and owned fixture corrected the inventory helper before the accepted full pass. The independent probe's first expectation also overlooked the existing diagnostic-message cap; its failed helper and corrected expectation remain recorded. These were analyst-tool corrections, not vendor runtime failures. The [review record](REVIEW-0.12.0.md) states exactly which prior artifacts and correction descriptions are preserved.

## 6. What would justify the next stronger claim

The next work should close named evidence gaps rather than increase an unqualified headline count:

1. Obtain an authoritative package inventory and define whether “757” means installed packages, dependencies, extracted directories or another unit. Bind it to an appliance/build identity.
2. Recover matching carrier binaries and source maps, then rederive source identities rather than carrying their hashes as index declarations.
3. Close the missing CEF interface helper, route-network generation, staging DDL/preparation procedure and relevant callers. Preserve different historical source classes until common-build bindings are proven.
4. Turn selected conditional source scenarios into controlled runtime experiments with declared dependency versions, initial state, effect observations and failure injection. Record what ran and what did not.
5. Track function-level semantic review as a separate ledger against the syntax inventory, with explicit reviewed contracts, callers, effects, unknowns and reviewer evidence. A file selection alone does not complete its functions.

Earlier reconstruction layers remain available: [v0.11 L3 address meaning and completion](REA-DEEP-RECONSTRUCTION-0.11.0.md), [v0.10 artifact application and relationships](REA-DEEP-RECONSTRUCTION-0.10.0.md), [v0.9 storage and ingestion](REA-DEEP-RECONSTRUCTION-0.9.0.md), and [v0.8 execution and publication](REA-DEEP-RECONSTRUCTION-0.8.0.md). The current release adds these narrower, testable contracts while retaining their unresolved boundaries.
