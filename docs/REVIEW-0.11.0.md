# Independent review — v0.11.0

The selected-source and original-engine review loops passed after corrections. **No findings remain open within those reviewed scopes.** The final completion coordinator, missing carrier/helper boundaries and hardware qualification remain explicit gaps; closing a review loop does not close those missing inputs.

The [machine-readable review receipt](evidence/rea-review-v0.11.0.json) records the separate reviewers, findings, retained report hashes, reviewed code hashes and source claim digests. The [source reconstruction entry point](REA-DEEP-RECONSTRUCTION-0.11.0.md) links the complete public claim ledgers. Complete REA records and recovered source bodies remain in the private evidence checkpoint.

## 1. Source selection challenged the initial implementation idea

The first candidate was to add local IP parsing to the already collected `show interfaces` response. Reviewing the recovered command/task chain disproved that as a reconstruction of the selected L3 path: the source uses a separate `show ip interface` command and parser.

The implementation was changed before that initial parser proposal was written. Existing `interfaces.py` remains unchanged. A new parser, command identity and model were added instead. This prevents a plausible command association from becoming an unsupported source claim. [L3 source reconstruction](reconstruction-l3-identity-v0.11.0.md)

## 2. Independent completion source review

A reviewer separate from the completion author checked all **28 claims, 42 exact byte anchors and 14 source memberships** against the original archive, source index, canonical REA nodes and ten retained item views. The reviewer independently rehashed all **16,913 indexed bodies / 35,456,999 bytes** and reproduced the twelve changed-question search resultsets.

Three precision findings were corrected and checked again:

| Finding | Correction |
|---|---|
| A barrier write could be read as guaranteed persistence. | The claim now says the method attempts insertion; a caught foreign-key violation can resolve without recording the failed row. The missing-run read fallback is also stated. |
| Extensionless imports were presented with a `.ts` extension. | Exact imported stems and searched extension candidates are now separate. A searched filename is not a recovered filename. |
| A running-job predicate omitted its SQL NULL consequence. | The explanation now preserves NULL exclusion rather than treating it as an ordinary unequal value. |

The reviewer also challenged, and confirmed the documented limits around, empty supplied action filters, read-before-insert job creation, non-atomic scheduling, priority versus worker serialization, creation time versus successful topology, presentation state versus persisted state, and Rabbit acknowledgement before the handler's catch. [Completion chapter and claims](reconstruction-completion-v0.11.0.md)

## 3. Independent L3 source review

The completion author independently reviewed the L3 study's **26 claims and 22 source memberships**. The review followed the parser, native-context defaults, validation wiring, unnumbered/ARP/FHRP mapping, device/interface/snapshot lookup, address normalization and relationship predicates.

Two wording findings were corrected:

| Finding | Correction |
|---|---|
| The lead called enriched entries a stored list, although a writer helper and unknown-mask database behavior remain unclosed. | It now describes an enriched list prepared for persistence. Successful persistence of every supplied role is not claimed. |
| A loader's fatal ambiguity branch could be read without its enclosing catch boundary. | The chapter now states the subsequent error-handler delegation and keeps its effect outside the selected closure. |

The fresh-parent canonical-source count was also separated from total fresh-plus-reused claim memberships: **18 fresh modules**, **4 reused memberships**, **22 total memberships**. [L3 chapter and claims](reconstruction-l3-identity-v0.11.0.md)

## 4. Independent original-model review found a real defect

The L3 source reviewer then reviewed the independently authored Atlas parser/model, profile binding, provenance, publication/explanation and inspector integration. An authored counterexample exposed an incomplete ambiguity denominator:

1. One valid interface observed an IP in a named VRF.
2. Two records with the same interface name were withheld as duplicate interface records.
3. One withheld record observed the same IP and VRF as the first interface.
4. Because withholding removed those candidates before collision indexing, the remaining published candidate looked unambiguous.

All candidates already had `eligible_for_correlation: false`, so this defect did not authorize discovery or topology enrichment. It did understate the known ambiguity.

The repair keeps all bounded, validated candidate observations in a private collision index before withholding output rows. Duplicate rows stay empty. Their observed addresses still cause surviving counterparts to become ambiguous or to record unknown scope overlap. Three new regressions cover a same-context competitor, an unknown-context competitor and available candidates carrying address-conflict metadata. The reviewer independently replayed the original counterexample and the repaired cases. [Original model](../atlas_collector/local_addresses.py) and [model regressions](../tests/test_local_addresses.py)

## 5. Independent byte audit

The root audit separately verified **36 source memberships, 111 anchor instances, 102 distinct byte ranges, 54 declared claims, 49 anchored claims and 16 exact item views**. It bound source bytes to the archive and source index; selected bodies to complete REA parents and canonical module IDs; and every anchor to its line range, byte range and SHA-256 slice.

The five claims without code anchors concern search/provenance/policy. They remain classified separately. Five complete analysis parents support this pass's claims: two fresh parents and three reused parents. Both fresh parents retain partial application and unknown semantic coverage. Hash agreement does not substitute for the semantic reviews above.

## 6. Delivery, bounds and actual legacy snapshots

Root integration review corrected two display issues: conflicting contexts/references now stay distinct from missing values, and nested address evidence has one feature-wide 100-address preview budget. The preview records total and omitted counts and preserves the full saved model. Address and containing-record source navigation remain separate.

An independent reviewer opened the **actual restored v0.10 XE and XR snapshots** with the current `explain_snapshot` reader. The probe used no snapshot mocks and constructed no Collector or database writer. It verified 31 XE and 13 XR capture references; all **108 files** retained their before/after hashes. Stored derivations and topology remained equal after removing preview-only metadata. No new `ip_interfaces` or `local_addresses` feature was invented.

Audit/profile guards recorded zero network activity, database connections, processes, file writes, parser calls or model derivations. `EvidenceStore` attempted `mkdir(exist_ok=True)` on each already-existing root; the probe recorded this and verified no file change. The saved manifests remain unsigned consistency evidence.

The first broad test run found three older fixtures without a response for the newly added command. Their responses and exact command-order assertions were updated; the 50-test group passed. Final test and hosted-matrix results, including the unchanged-input check, are recorded in [VALIDATION-0.11.0.md](VALIDATION-0.11.0.md). Initial logs and repair receipts remain retained.
