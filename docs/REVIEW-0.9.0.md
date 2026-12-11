# Source-review and finalization review — v0.9.0

## Result and method

Three fresh REA studies received independent source challenges and repair checks. The review corrected **seven source-claim overstatements**. Separately, source inspection and an actual CLI process-exit probe found **three concrete finalization defects**, which were repaired before the frozen 763-test run. Eight independent CLI cases then passed. Source corrections are not counted as runtime software defects, and reruns are not counted as additional cases.

The [metadata receipt](evidence/rea-review-v0.9.0.json) preserves the implementation identities, exact independent CLI outcomes, evidence hashes and links to the source ledgers. Complete source bodies, original review records, failed runs and process-injection script remain in the private checkpoint. Recovered vendor code was inspected as text, never executed. Executed cases use original Atlas code, authored replay data and local test mechanisms.

## 1. Source-claim repairs

| Claim | Initial overstatement | Corrected source contract |
|---|---|---|
| Storage C17 | A generic reference to both protocol switches could hide a third switch. | `createStorage` and `extractKey` reject unsupported protocols. The separate `getCacheKey` default returns an empty string. |
| Storage C26 | The resulting filename contains no attempt suffix. | The selected helper does not append a suffix. Its input could already contain one. |
| Ingestion C27 | The bulk-creation summary omitted the empty-input early return. | Empty input returns first. Nonempty creation opens a transaction unless one is supplied. |
| Ingestion C28 | The query-layer summary omitted the guarded scoped-transaction branch. | A guarded branch exists. The selected admission/confirmation calls use the default unguarded branch and no explicit transaction. |
| Validation C04 | Returning original data could imply immutable input. | The registry returns the same reference. The statement does not establish absence of mutation. |
| Validation C07 | Generic schema-failure language obscured structural dispatch and its predicate. | The wrapper checks a structural `safeParse` shape and specifically `success === false`; shape alone does not authenticate origin. |
| Validation C09 | Arbitrary flag names were treated as own declared keys. | Normal examples apply to declared flags. The generic string lookup uses `in` on a normal object and may select an inherited property. |

Storage received root review of 18 claim IDs and peer review covering 12 IDs; these overlap to **19 distinct claims out of 28**. The ingestion review answered five predeclared outcome questions and then checked four transaction/retry claims. The validation reviewer checked all 12 claims and requested the three precision repairs above. The receipts preserve actual coverage rather than implying every claim received two reviews. [Storage](evidence/rea-storage-v0.9.0.json); [ingestion](evidence/rea-ingestion-v0.9.0.json); [validation](evidence/rea-validation-v0.9.0.json)

The cross-study reconciliation separately verifies source identities, canonical parents and anchor hashes. It does not turn source observations into executed reference-product behavior. Unknown callers, schema bodies, Node internals and the real Platform artifact consumer remain open.

## 2. Finalization defects found and repaired

### REC-MODE-001 — valid existing modes were rejected

The first independent real CLI crash probe failed before its planned interruption because an initial `replay/live` enumeration rejected the existing `synthetic-replay-iosxe` mode. Existing XR and SSH modes also require the established labels. The repair accepts a nonblank printable ASCII label bounded to 128 characters and binds it exactly across run, report, intent and manifest. This preserves identity checking without inventing a new incompatible mode vocabulary. The original failed subprocess result is retained separately from the passing cases.

### REC-TREE-001 — unreadable artifact subtrees could disappear from traversal

Root source review identified that `os.walk` without an error callback can omit an inaccessible directory. The repaired traversal refuses explicit errors and enforces directory-depth and entry budgets. A regression forces a `scandir` permission error and requires refusal. This prevents a successful-looking seal from silently omitting that subtree. [finalization.py](../atlas_collector/finalization.py); [test_finalization.py](../tests/test_finalization.py)

### REC-MANIFEST-001 — preflight could read a FIFO before the regular-file gate

The existing manifest identity preflight used a text read before the new bounded stable reader. A FIFO could therefore block before its type was checked. The repair uses the bounded regular-file reader before parsing and preserves the original identity-error priority. A portable unit regression proves the nonregular payload is never opened. A separate real POSIX FIFO CLI test refused with exit 1 within its eight-second deadline and left all regular files unchanged. [build_identity.py](../atlas_collector/build_identity.py)

Two integration adjustments are recorded separately: existing tamper tests now require the stronger constructor-time refusal, and raw-path verification diagnostics remain visible alongside finalization diagnostics. These are not additional independent defect discoveries.

## 3. Independent executable cases

The root process-injection script starts the actual public CLI in a fresh process, wraps only the finalization atomic-write function, and calls `os._exit(73)` immediately after a selected durable write returns. A second ordinary CLI invocation resumes the same directory. The script does not execute proprietary code or open a production device connection.

| Case | Injected boundary / condition | Observed result |
|---|---|---|
| Stage | Content-addressed staged report written | Ordinary terminal finalization completed with matching staged bytes. |
| Intent | Seal intent written | Missing report, manifest and completion were published. |
| Report | Public report written | Missing manifest and completion were published. |
| Manifest | Manifest written | Completion receipt was published. |
| Complete | Completion receipt written | Repeated terminal resume retained the same publication. |
| FIFO | Existing manifest replaced by a real FIFO | Exit 1, no timeout, regular bytes unchanged. |
| Conflict | Existing report conflicts with the valid intent | Exit 1 with `seal_publication_conflict`, regular bytes unchanged. |
| Legacy | Read-only explanation of a retained v0.8 sealed run without intent | Exit 0, regular bytes unchanged. |

In each of the five interruption cases, initial exit was 73; resumed and repeated runs returned the expected partial-demo exit 2; `verify` and `explain` returned 0. Each retained **31 command attempts and 31 raw captures**. No additional raw capture or device artifact appeared, and existing publication bytes remained unchanged. These count as five distinct interruption cases, not every command invocation as a new case.

The legacy case establishes read-only compatibility. It does not claim that v0.9 can collect into a v0.8 output directory: the existing package-identity resume guard still prevents that.

## 4. Qualification and limits

The final frozen local suite passed **763 methods with zero skips**, including 33 new finalization methods and the existing SSH-enabled regression suite. The focused finalization run passed all 33 methods. The eight independent CLI cases above are separate and are not added to 763. Current hosted matrix evidence belongs in [VALIDATION-0.9.0.md](VALIDATION-0.9.0.md).

Earlier failed and overlapping runs are retained as nonqualifying. One suite overlapped an implementation edit, and another overlapped the version bump; the package-continuity guard correctly rejected active source changes. Only the frozen final log supports the local complete-suite claim.

The process exits qualify authored replay at the tested publication boundaries. They do not simulate arbitrary hardware power loss, certify every Windows filesystem or establish cross-process finalization locking. The records are unsigned: coordinated replacement or removal of all local authority files cannot be authenticated. No new visual browser-layout audit, portable executable qualification, device-hardware test or complete proprietary-engine equivalence is claimed.

## 5. Hosted test-harness repair loop

The initial hosted Windows matrix exposed two additional defects in the tests: mutation connections were committed but not closed, and the path-specific nonregular-file mock did not use the collector's canonical path identity. The corrected test file uses explicit connection closure and a resolved temporary root. It also makes any attempted payload open fail immediately. All existing refusal, immutable-byte and no-session assertions remain. These are test-harness corrections; the production package did not change.

An independent reviewer executed three bounded probes: transaction context versus explicit closure, production preflight closure on a rejected projection, and an aliased-path reproduction of the mock miss followed by the corrected refusal. The Windows 3.11 malformed-event diagnostic mismatch is preserved without inventing the suppressed operational cause. Its exact assertion passed in the corrected Windows 3.11 hosted job. The prior suppressed underlying cause remains unknown. [Validation and initial run](VALIDATION-0.9.0.md); [review metadata](evidence/rea-review-v0.9.0.json)

A further single probe exercised an actual malformed event with a committed pending WAL on Linux/Python 3.12.16. The isolated copy had three descriptors before `connection.close()` and zero afterward; no live cursor or copied-file descriptor remained at temporary-directory cleanup. Cleanup succeeded, the exact projection-invalid refusal occurred, and the original run stayed unchanged with no writer or new session. This did not reproduce a cursor-retention mechanism on that runtime. It does not resolve the original Windows 3.11 underlying exception. A temporary-copy cleanup `OSError`, if one occurs, is caught as a broader unreadable-state refusal before writer construction; its diagnostic and cleanup behavior remain a bounded operational limit rather than an accepted corrupt snapshot. This separate ownership probe is not added to the eight CLI cases or the unittest total.
