# Independent review loops — v0.12.0

**Review checkpoint, 2026-12-11:** the four review loops below are closed within their stated scopes. The original Atlas local qualification passed. **GitHub delivery and hosted v0.12 CI are pending at this checkpoint.** This document does not supply a hosted test result or claim that every recovered function or appliance path was audited.

The deeper reconstruction now has two reviewed behavior studies with **58 claims**, of which **54 have source anchors**. They retain **111 claim-anchor memberships** across **33 source memberships: 32 indexed source bodies and one separately labeled historical emitted excerpt**. The fresh REA selections total **26 files / 185,721 bytes**; seven source memberships reuse complete evidence from earlier passes. These memberships bind **six retained parent evidence IDs**, including the two fresh producers. Claim anchors, scenario counts and syntactic function records are different denominators.

The [sanitized aggregate receipt](evidence/rea-review-v0.12.0.json) records the report paths, byte lengths, hashes, scope counts, closed findings and canonical content digests. Full review reports, raw logs, source bodies, AST records and rejected attempts remain private. The [coverage chapter](REA-COVERAGE-v0.12.0.md), [route application study](reconstruction-route-application-v0.12.0.md), [replay study](reconstruction-replay-boundaries-v0.12.0.md) and [original Atlas repair](route-conflicts-v0.12.0.md) provide the public detail for each evidence track.

## 1. Four separate reviews

| Loop | Author and separate reviewer | What the reviewer actually checked | Closed result |
|---|---|---|---|
| Census integrity | Coverage investigator; integration reviewer | Exact indexed bytes, retained function/body spans, line/column records and aggregate counts | Accepted retained-record integrity; **no independent AST reparsing** |
| Route source behavior | Route investigator; coverage investigator | 31 claims, 12 cases, 22 source memberships, three complete parents, 69 claim anchors and 30 case anchors | Passed after two wording corrections and a later provenance precision follow-up; zero open findings |
| Replay source behavior | Replay investigator; route investigator | 27 claims, 12 cases, 11 source memberships, three complete parents and 42 claim anchors; exact-symbol search reproduced | Passed after a control-flow precision correction and a binding-anchor addition; zero open findings |
| Original Atlas repair and local log | Integrator; replay investigator | Original parser/inspector code, 15 new test methods, independent boundary/display probes, exact saved test outcomes and frozen input identities | No material implementation findings; verification-helper mistakes were corrected and retained |

“Independent” here means a different reviewer within this reconstruction effort. It does not mean an external certification. Reviewers read the selected evidence, returned concrete corrections and verified the resulting claims or checks. A review is not counted as another execution of the recovered target.

## 2. Census review: record integrity is not a semantic function audit

The census covers the indexed source namespace: **16,913 source bodies / 35,456,999 bytes**. Its retained parser output records **58,922 function nodes with syntactic bodies**, or **58,314 nodes across 15,318 distinct content-and-grammar inputs**. The integration reviewer independently verified all 16,913 source identities, all 58,922 retained function records and **117,844 function/body byte spans**, plus the line/column and aggregate relationships. The recorded inputs remained unchanged during that review.

That review did **not** independently run another parser over every source, prove that Babel found every executable function, classify the semantics of every function, or establish runtime reachability. The accepted denominator is the integrity of the retained records under the census definition. A syntactic function node is not a distinct runtime function object, and an indexed source namespace is not the entire appliance, its dependencies or every emitted build.

The census tooling itself needed a correction. Its first method-kind counter used a normal object; the `constructor` key encountered the inherited prototype member. The later Python aggregation rejected the resulting nonnumeric value. That attempt was explicitly retained as **not accepted as complete**. The analyst corrected the counters to avoid prototype inheritance and added a constructor-specific authored fixture before accepting the corrected run. The original helper, fixture verifier, incomplete records and attempt receipt are preserved beside the corrected helper and fixture results.

This correction is evidence about the analyst's census helper. It is not a recovered-product defect, and the rejected attempt is not counted as a successful census. The independent review of the corrected records remains narrower than an independent AST reparse.

## 3. Route review: preserve branch order and identity dimensions

The route review checked the source chain from the task and IOS/IOS XE mapper through CEF projection, validation, writer construction, generated models/transformers and three pathlookup methods. All 22 source memberships were rehashed. The reviewer verified three complete parents, canonical module/item identities, **69 claim-anchor instances / 59 distinct ranges**, and the 30 anchors attached to the twelve source-derived cases.

The substantive distinctions survived review. The recursive cache checks parent VRF but does not include leak VRF in its reuse condition. First-match route resolution does not use the same ranking as downstream SQL. CEF grouping and prefix exclusion can omit VRF dimensions. Route rejection happens after projection, and the existing CEF field is carried forward. A device-wide existence query is different from a VRF/range query. The missing exact interface helper and missing provenance for the route `network` field remain explicit gaps.

Two wording findings changed the chapter and claim ledger:

- **Chunking precedes formatting.** The inherited insert method chunks optionally ordered input records, then formats records within each chunk callback. The draft had blurred or inverted that order. The corrected claim states the exact order.
- **Conversion direction is explicit.** The text helper converts numeric values to strings. The phrase “numeric text inputs are converted” was replaced because it did not make the direction clear.

These changes matter because reconstruction must preserve the actual expressions and sequence, including small details that can affect malformed-input and failure cases. The reviewer re-read the corrected source claims and returned a closed result with zero open findings.

A later separate reviewer also tightened the archive description from “authenticated original-source archive” to **“pinned, hash-verified recovered-source archive.”** Byte verification of a supplied archive does not establish vendor-origin authentication. A separate follow-up report pins the corrected chapter and confirms that the original immutable review and canonical claims/sources/cases are unchanged; it does not replace the earlier semantic review.

The final route claims, sources and case records are bound by canonical SHA-256 **`9fa01a5daf74899f9d1c818995ebfde860ccf84d0b8d89908a79a0da758ca996`**. Review-status metadata can change without changing that content. The review requests/resolutions and final identities are retained; a separate complete pre-correction route-prose file was not captured, and this record does not imply that it was.

## 4. Replay review: separate source layers and failure locations

The replay reviewer read all 27 claims and twelve conditional cases against exact inert bytes. It rehashed 11 source memberships, verified all 11 item views and three complete parents, and checked **42 claim anchors / 40 distinct ranges**. It also independently reproduced the exact, case-sensitive search over **16,913 indexed bodies / 35,456,999 bytes**. Every recorded match agreed. The absent staging-SQL basename check covered **19,031 outer archive member names**.

The review retained the important evidence boundary between the historical emitted consumer excerpt and the newly selected indexed provider factory. The minified historical staging alias is not treated as a proven binding to the indexed factory. Missing table/procedure definitions are not replaced by assumptions about SQL NULL, unique constraints, table reset, committed rows or transaction ownership. Metadata interpolation and JSON serialization remain different encoding paths, with input-admission assumptions stated.

One control-flow sentence needed a more precise precondition. The cleanup code reads JSON and destructures its fields on the same line before artifact removal. **Successful parsing alone does not establish successful field extraction.** A valid JSON `null` root can fail before removal. An object missing `logFile` can pass extraction, be removed and then fail when the code computes the log directory. The corrected claim and prose state both successful steps before describing the later failure. The existing counterexample already required removal to succeed.

A separate traceability improvement added the exact import line connecting the cleanup caller to the selected `readJsonFile` helper. This closes that indexed binding without pretending to close the unrelated historical alias. No new source or REA producer was needed. The pre-correction replay chapter/receipt, final claims and independent review are retained.

The final replay claims-plus-sources SHA-256 is **`cc673bcb711a664092babeaeeaad3af777a64b45bb1a4f705d8e5ed33661bea8`**. The twelve case records have separate SHA-256 **`c30ff785087b91b742c1922b9475cc49ed0d6125ef83519c3188f91e963c980a`**. Both remained unchanged when the closed review metadata was embedded.

## 5. Original Atlas review: a demonstrated defect and bounded repair

The source-derived scenarios above were not executed against recovered vendor bodies. The Atlas route-conflict defect belongs to a different evidence track: execution of the **original Atlas implementation** with authored synthetic inputs.

The old parser compared duplicate prefix observations against only the first row, and the repeated-next-hop loop stopped at the first matching identity. Metric sequences such as 20, 20, 30 could leave an earlier member of the contradictory group unflagged. The repaired parser keeps conflict flags consistent across every retained group member without selecting a winner or dropping original observations. The inspector now surfaces the recorded contradiction separately from syntactic parsing completeness.

The retained finite probe contains **648 cases**: metric tuples of length three or four over `{20, 30, 40}`, for prefix and next-hop groups under default, BLUE and literally named `default` contexts. The same probe passed **252 cases before the repair and all 648 afterward**. Those are synthetic case counts, not unittest method counts, hardware cases or a percentage of all parser paths.

The separate reviewer read the parser, inspector and **15 new test methods**, then authored eight additional boundary probes. Four passed against the baseline and all eight passed against the repaired parser. They cover the last admitted prefix row, the first omitted row, interleaving, normalized interface aliases, next-hop VRF separation, age-only changes, candidate-default changes and a late context fence. Six additional display checks passed, including strict boolean flags, duplicate-only paths and a recorded contradiction beyond the eight-path preview.

The first independent probe wrapper itself had an incorrect expectation: it expected a late record-limit message to appear in the retained diagnostic strings. Both implementations already limit those strings to 100 while counting every diagnostic event. The corrected check requires **4,096 diagnostic events and exactly 100 retained messages**, together with the original retained-row and zero-conflict assertions. The first wrapper and its rejected expectation are preserved. No product change or full-suite rerun was made for that verification correction.

## 6. Local log review: terminal outcomes, not just test headers

The saved local qualification log contains **874 unique unittest methods**, all ending in `ok`, with **zero skips** and **all ten SSH methods passing**. The independent reviewer segmented the log at exact method headers and required one terminal result before the next header. Method identities matched the saved inventory and an independent inert AST enumeration of the current test files. All **80 recorded input identities** matched before, after and in the recovery tree.

The initial qualification verifier had rejected the run because it required SSH outcomes on their header lines. Warning/debug output placed two successful SSH outcomes later in their respective segments. The initial rejected receipt and corrected receipt bind **the same raw log and frozen inputs**. The correction changed how the existing log was interpreted; it did not rerun the tests, alter the product or invent a pass from the overall `OK` line.

The full log SHA-256 is **`bf306e244f545f85581a6ac5b19e7f4863ff5aba85d80867856552dc7c7c2b4e`**. The aggregate receipt pins the original and corrected qualification helpers/receipts, the exact-method outcome inventory and the independent review. Local original-Atlas integration tests and authored helper execution are distinct from recovered vendor execution. No recovered appliance JavaScript, vendor Postgres SQL, broker workflow or hardware environment was executed by these source studies.

## 7. What is preserved, and what remains pending

| Retained material | Purpose |
|---|---|
| Census attempt-1 helper, rejected receipt and incomplete records; corrected helper and authored fixtures | Show why the first census attempt was rejected and which helper changed |
| Route review findings and final canonical content; replay pre-correction drafts and final content | Preserve the source-review correction loop without inventing missing draft snapshots |
| Initial local qualification verifier/receipt, corrected verifier/receipt and the unchanged full log | Separate a verification error from a test failure or rerun |
| Initial independent boundary-probe wrapper and corrected probe report | Preserve the diagnostic-cap expectation correction |
| Original Atlas before/after finite probes, independent code review and exact local outcomes | Bind the demonstrated defect, repair and bounded qualification |
| Complete source parents, canonical identities and byte anchors | Permit exact source inspection without publishing recovered bodies |

The four loops are closed with no open findings in their declared scopes. They establish substantially more than a component diagram, while keeping three forms of evidence separate: **record integrity**, **static source claims**, and **executed original Atlas behavior**. None establishes universal function semantics, complete appliance/runtime equivalence, common-build identity for unresolved aliases, or live-device qualification.

At this checkpoint, publication to the configured [GitHub repository](https://github.com/tanveerahamed81/atlas-collection-engine) and its hosted v0.12 checks are still pending. The [validation record](VALIDATION-0.12.0.md) is the place to record any subsequent delivery revision and hosted results. This review checkpoint makes no claim that those later gates have already passed.
