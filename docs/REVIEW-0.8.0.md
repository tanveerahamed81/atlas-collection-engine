# Independent reconstruction and implementation review — v0.8.0

## Result

The independent review found **three concrete correctness defects**, retained their before-fix reproductions, and independently checked the repairs. **63 uniquely enumerated authored cases passed** across attribution, interface derivation, XR identity refinement, saved-snapshot explanation and inspector event wiring. These are bounded contract checks, not a claim of complete appliance equivalence or hardware qualification. The [review metadata receipt](evidence/rea-review-v0.8.0.json) enumerates every case ID, the reviewed module hashes, finding evidence hashes and limitations.

This review is distinct from the reference-source investigation. Recovered source was inspected as inert text. The executed probes used original Atlas code and authored inputs. No vendor application code or network device was executed. This reviewer did not run Collector or the release-wide suite; those independent root-level results are recorded in [VALIDATION-0.8.0.md](VALIDATION-0.8.0.md).

## Repaired findings

### REVIEW-01 — the XR source link could select the wrong lines

The XR inventory wrapper first divides output at LF boundaries and replaces invalid non-LF control content with a same-line barrier before shared parsing. The original v0.8 observation index incorrectly assigned it the general `splitlines` convention. An authored control character before an otherwise valid inventory record made the resulting link select a footer plus the record header, omitting the PID line.

The repaired index records LF framing for XR inventory. An exact before/after reproduction now selects the header and PID. An independently executed inspector click also reaches those same decoded-body lines. Partial parsing still withholds an effective identity model; the repair concerns the accuracy of source attribution even for a retained candidate. [Receipt: `REVIEW-01`, `LINE-01`, `UI-10`; [provenance.py](../atlas_collector/provenance.py), [test_provenance.py](../tests/test_provenance.py)]

### REVIEW-02 — a chassis description was insufficient to establish a chassis

A fully consumed, single inventory record describing a chassis fan tray could become the effective device model when selection relied on the word `chassis`. This was a semantic inference error, not a failed transport, parser or metadata check.

The repaired policy retains such matches as attributed candidates while restricting promotion to explicit supported record names and rejecting clear component descriptions. A matching banner cannot override the component refusal. Independent positive and negative controls cover an accepted chassis, a supported-name fan component, banner agreement/conflict, ambiguous and padded names, missing PID and partial inventory. These narrow positive/negative forms are Atlas policy; they are not a universal hardware-role classifier. [Receipt: `REVIEW-02`, `FAN-01`, `XR-01`–`XR-08`; [identity_refinement.py](../atlas_collector/identity_refinement.py), [test_identity_refinement.py](../tests/test_identity_refinement.py)]

### REVIEW-03 — public model qualification needed the existing admission gate

The initial public interface-model function checked family but could return complete enrichment for an unsupported or missing version, or ambiguous signature confidence. The ordinary Collector path already performed its platform admission, so this was a public-API contract inconsistency; it was not evidence of an unauthorized live command being sent.

The repaired public function applies the existing signature/version qualification before reading dependencies. All three independently altered identities now return `not_applicable` without enrichment. The ordinary interface-model controls remain passing. [Receipt: `REVIEW-03`, `QUAL-01`–`QUAL-03`; [interface_model.py](../atlas_collector/interface_model.py), [test_interface_model.py](../tests/test_interface_model.py)]

The implementation owner also added a separate guard for an explicit conflict in the interface name on either input. Independent probes confirmed that both cases withhold the join. This guard is recorded as owner-found, rather than counted as a fourth reviewer discovery. [Receipt: `NAME-01`–`NAME-02`]

## Independent validation inventory

| Boundary | Unique cases | Receipt case IDs |
|---|---:|---|
| Attribution metadata, spans and budgets | 16 | `PROV-01`–`PROV-16` |
| Actual-parser interface model boundaries | 8 | `IFACE-01`–`IFACE-08` |
| IOS XE public API identity admission | 3 | `QUAL-01`–`QUAL-03` |
| Explicit interface-name conflict guard | 2 | `NAME-01`–`NAME-02` |
| XR wrapper source-line finding | 1 | `LINE-01` |
| XR component model finding | 1 | `FAN-01` |
| Actual-parser XR policy controls | 8 | `XR-01`–`XR-08` |
| Saved snapshot explanation and CLI | 12 | `EXPLAIN-01`–`EXPLAIN-12` |
| Full generated script and event-handler wiring | 12 | `UI-01`–`UI-12` |
| **Total** | **63** | Every listed case passed |

A case is an authored input/decision or navigation assertion at the stated boundary. Before/after repetitions and final-source reruns count once. The first interface positive control used an incorrect expected abbreviation; the expectation was corrected to Atlas's full normalized spelling and was not treated as an implementation defect. The original non-fan component-name control is counted only in the XR policy group. These counts are separate from the repository's unittest-method count.

The attribution group uses actual Atlas parsing and checks duplicate records, final-command identity, parser/ordinal/snapshot/token mismatches, stale facts after failed commands, inclusive source-span bounds, ambiguous span grammars, row/count limits and input immutability. The interface groups check real duplicate outputs, optional absence/failure, partial output, invalid source spans, nested-value copying and qualification.

The explanation group uses authored saved snapshots. It verifies the public function and CLI, report inclusion, hash/size integrity, raw/report tamper refusal, unlisted artifacts, mismatched status, duplicate address selection, symlink refusal, bounded model previews and legacy `not_recorded` results. File bytes and modification times remained unchanged during explanation. Verification remains relative to the supplied unsigned manifest; the test does not establish authenticity against coordinated replacement of report and manifest.

## Inspector wiring: executed, with a precise limit

The **12 UI cases execute the full generated JavaScript and its actual click handlers in a minimal DOM**. They check that derived panels render, duplicate candidate sources remain visible, source selection opens the correct command and record span, the second ambiguous candidate selects its own conflicting section, ordinary command/device navigation clears prior focus, XR LF excerpts survive an earlier Unicode line break, dependency capture links avoid inventing a row span, and duplicate command records disable source navigation. [Receipt: `UI-01`–`UI-12`; [inspector.py](../atlas_collector/inspector.py)]

**No visual audit or browser compatibility pass is claimed.** Playwright was available as a package, but the browser executable was absent. Its attempted launch did not execute the page. The completed minimal-DOM checks establish script/rendering/event-handler wiring, not layout, screenshot fidelity, browser accessibility or operating-system integration. The repository's focused [inspector tests](../tests/test_derivation_inspector.py) separately cover helper line rules, empty-versus-unavailable display, limits, inert text and complete-script syntax.

## Exact reviewed module identities

These SHA-256 values identify the code at review finalization. The five executed feature modules were compared against the hashes retained by their independent probe receipts. The aggregate model and Collector integration were reviewed statically by this reviewer; the root's integrated runs remain a separate validation record. A later code edit requires review of its changed behavior rather than inheriting an earlier receipt.

| Module | SHA-256 | Review method |
|---|---|---|
| [atlas_collector/provenance.py](../atlas_collector/provenance.py) | `db3273e90286da4a5adccd98c1c31977e9da530df7be9a023f87e5310869fe47` | executed public API probes |
| [atlas_collector/interface_model.py](../atlas_collector/interface_model.py) | `247b296c2c2877e3123a214b58389b2fba51c2eb65d0536646f7a61b5ec9eb34` | executed public API probes and final name-conflict recheck |
| [atlas_collector/identity_refinement.py](../atlas_collector/identity_refinement.py) | `1fcebdc1afa5d23a62621a6584e45088664c7da1adaaadcc3918d47a3b61a2fc` | executed public API probes and repaired policy controls |
| [atlas_collector/explain.py](../atlas_collector/explain.py) | `538c21be177147b55fd8f15e1da6f698f6799c18096fc894e298ae3dc06401b0` | executed saved-snapshot public API and CLI probes |
| [atlas_collector/inspector.py](../atlas_collector/inspector.py) | `a0040bbeb39aa1aaf2077b614dad35c0a8d510c85ed929e963ad208fa56ca0fc` | executed generated JavaScript in a minimal DOM |
| [atlas_collector/models.py](../atlas_collector/models.py) | `e81609fde77d05b598b4360fc0e35f2aa046aeef7f2a7d57265544e54c38f21f` | static integration review; this reviewer did not execute Collector |
| [atlas_collector/engine.py](../atlas_collector/engine.py) | `76352825022e2cb9f27339630dc62a6a4bdcef797f70410fd23556dc763579b7` | static integration review; this reviewer did not execute Collector |

## Documentary review

The [identity chapter](reconstruction-identity-v0.8.0.md) and [execution chapter](reconstruction-execution-v0.8.0.md) received a bounded independent source-fidelity review. Critical anchors were re-read: worker identity/bootstrap order, the ordered descriptor and first-valid parser catalogs, XR first-match PID selection, credential error classifiers, feature/dependency fatal-default boundaries, completed-value caching, released-lock failure-write timing and timeout propagation. No concrete contradiction was found in those inspected arguments.

The execution inference about successful feature caching is specifically supported: a feature that maps successfully after optional dependency defaulting can be stored as a completed feature value. The outer worker's fallback array occurs after producer rejection and is not that successful producer return. Source observations, bounded static consequences and independent Atlas policies remain separate.

The [publication chapter](reconstruction-publication-v0.8.0.md) records selected ACK/write/barrier/restart behavior without executing the recovered system. Its possible failure paths are static inferences, not reproduced production incidents. The existing report-before-manifest refusal and future seal-intent proposal remain explicit; this review does not implement or validate crash recovery. Real-device qualification, unselected downstream ingestion, original carrier/map reconstruction and visual/portable packaging checks remain outside this review.
