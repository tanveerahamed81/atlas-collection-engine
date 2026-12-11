# Source and implementation review — 0.10.0

The review used separate source investigators, a provenance reviewer, direct root source checks, independently authored implementation probes and a final byte/parent/anchor audit. Review questions were tied to concrete claims and expected outcomes. No numerical quality score or full-product certification is inferred from those checks.

## Source-review loops

| Loop | Challenge | Result incorporated |
|---|---|---|
| Historical provenance | Does the source index identify the newly found consumer? Is its carrier present? | Three excerpts are classified as historical, nonindexed evidence. Their retained bytes verify; their original carrier and source-map binding do not. |
| Alias closure | Does the type table prove the scenario calls the on-prem handler? | The accessor is missing. The call-chain interpretation remains conditional. A known 90-byte interval does not establish its contents. |
| Control flow | Does a validation error skip the application map? Does stop fence every later operation? | The second map is still invoked after the validation-error branch. Handler entry checks may return. Staging rejection exits earlier. Stop is not visibly rechecked after awaiting context. |
| Confirmation | Does a resolved handler mean every writer succeeded? | Handler resolution is the visible confirmation precondition. The retained on-prem handler can log and resolve after a writer rejection; its dispatch connection remains unclosed. |
| SQL matching | Does one distinct serial guarantee one endpoint? | No such guarantee follows. Null serials are not counted, same-serial candidates can remain, and first-element/tie behavior is qualified. |
| Graph projection | Do direction aggregates count unique advertisements? Can unresolved endpoints survive? | Counts concern selected joined rows. Composite-type/custom-function definitions remain unavailable. Left-join nulls are distinguished from final custom-hash evaluation. |
| Mutation meaning | Is a hostname mismatch preserved as a flag? | The method replaces the value, including possible replacement with null; the method does not record a mismatch history. |
| Receipt identity | Does the search receipt's byte field identify the JSON file? | A corpus-byte total had overwritten file length. The fields were separated, then independently rechecked. |

Detailed findings and qualifications remain in the [consumer chapter](reconstruction-consumer-v0.10.0.md), [relationship chapter](reconstruction-relationships-v0.10.0.md) and their metadata receipts. All recovered code stayed inert. SQL interpretation is a separately reviewed reading of query strings, not an observed database run.

## Independent source identity audit

Root checked **22 claim-source memberships** against complete retained REA parents, exact canonical module nodes, local selected bytes and archive members. The **19 indexed source bodies** also match their original-source index identities; the **three historical excerpts** have their distinct nonindexed class. The audit checked **46 claims, 94 byte-range anchor instances and 71 distinct ranges**, including every published slice hash and byte-to-line mapping. It found no remaining identity or range mismatch at the frozen source metadata. [Audit metadata](evidence/rea-review-v0.10.0.json)

Two fresh producers cover 18 files / 125,163 bytes. Four unchanged sources / 98,632 bytes reuse their existing v0.9 or v0.8 parents. No unchanged producer was rerun to manufacture a new evidence identity. Original carrier/map attribution remains metadata rather than a new extraction from absent artifacts.

The 46-claim total includes 42 claims with source byte anchors and four consumer provenance/search/policy claims without a source slice. The separate restart-verifier review found that an initial helper incorrectly equated total claims with anchored claims and rejected the valid audit. The correction preserves both counts, verifies all 94 anchor instances, and checks all public claims when a checkout is supplied. The initial rejection and targeted independent repair checks remain retained. This is an evidence-verifier correction; it does not change source findings or collector behavior.

## Implementation contract and repairs

Root wrote the original relationship contract and ten expected-outcome groups before implementation. The implementer used the existing command/parser/capture schemas and added focused tests. A separate reviewer authored probes with fresh parser-generated fixtures, repeated each derivation for deterministic output and input nonmutation, and patched file, network, subprocess and parser entry points to reject use during the projection call. The [published policy guide](relationship-projection-v0.10.0.md) states the executable boundary.

| Finding | Repair and resulting boundary |
|---|---|
| The first integration added topology only in publication. Read-only finalization reconstruction omitted it and refused the saved run with `seal_state_projection_mismatch`. | Moved derivation into the shared `EvidenceStore.build_report` path. Exact report comparison remains required. The repaired public XE resume opens no session and preserves report bytes. |
| Outgoing-only conflict indexing could retain A:a → B:b and C:c → B:b when B had no outgoing observation. | Added counterpart sets for both endpoints. All incident pairs are withheld when either endpoint has multiple counterparts. The policy amendment is explicit and may conservatively withhold shared-medium observations. |
| A partial projection caused by an invalid interface row could show only a generic reason in HTML. | Added a bounded Decision details table with reason, address, dependency, row and detail. Full totals and the saved report remain separate from the preview. |
| The SSH-enabled suite exposed an XR timeout test that placed its short target-command deadlines on every command, including setup. | A bounded probe demonstrates how delayed setup can lead to the observed `lldp=skipped` assertion result. The original run's exact failed stage was not retained and is not claimed proved. The test repair scopes those deadlines to the intended LLDP command and preserves real terminal execution and all failure/stop assertions. |

The saved test outcomes and exact qualified identities are in [VALIDATION-0.10.0.md](VALIDATION-0.10.0.md). Failed and dependency-limited runs remain retained with their own identities; they are not relabelled as the final qualification.

## Independent behavioral probes

The separate reviewer passed **24 focused projection probes** against the unchanged candidate model. These cover malformed address suffixes, multiple and failed duplicate peer records, equal duplicate interfaces, field conflicts, global and row budgets, foreign attempts and snapshots, capture-hash/path changes, partial parses, omitted bodies, split-line attribution, exact XR names, mixed-name refusal, self neighbors, one/two directions, converging conflicts and repeated protocols.

A separate legacy-snapshot probe sealed an authored report without a topology field and invoked saved explanation with derivation, parser, network and subprocess operations patched to reject. The explanation reported `not_recorded`; preview generation added no topology field; every saved file hash remained unchanged. These probes are separate from the counted unittest methods. [Review receipts and hashes](evidence/rea-review-v0.10.0.json)

The public integration tests exercise real collection and publication for XE and XR. Both require the expected 31 and 13 captured attempts, respectively, four resolved protocol observations and one reciprocal pair. The XE method additionally checks separate collection outcome, exact saved projection, saved explanation and a no-connection restart that preserves report bytes; the XR method checks the recorded platform family. Separately, both generated demos pass the public verification and explanation commands. The HTML helper tests require exact peer/capture context, refuse ambiguous device records, preserve inert embedded text and keep directions distinct from observation counts. JavaScript syntax checks are included. These checks do not certify rendered browser geometry or device hardware.

## Remaining limits

The reviewed model is a conservative projection of selected, accepted observations. It does not merge chassis identities, infer aliases for another platform, resolve opaque LLDP port IDs, establish physical links or rerun historical parsers. Hash validation is relative to an unsigned local manifest. The source reconstruction still has explicit registration, alias, transaction, broker, database-definition and orchestration gaps. Those limits remain part of the result after the review loops.
