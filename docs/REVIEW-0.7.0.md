# Independent review — 0.7.0

## Result and scope

The independent review passed **264 distinct checks** against the bounded IOS XR addition and its integration with the existing engine. All review collectors were closed before the full implementation-identity regression suite ran. The final implementation identity used for replay review is `ca3a93f15725b1510a31b3667696c6272581f0955f9b9c8f1484a8479662e9da`.

| Review pass | Checks passed | Main questions |
|---|---:|---|
| Root contracts | 143 | Version admission, conflicting banners, parser/literal binding, timestamp grammar, inventory bounds/line ownership, XR planner isolation and CLI mode binding |
| Independent parser attacks | 94 | Record ownership, control/Unicode barriers, description quarantine, address provenance, missing sibling fields, EOF, budgets, numeric atomicity and conflicts |
| Complete replay journeys | 8 | Own synthetic XR transcript, ambiguity stop, route block, injection withholding, scoped discovery, command mismatch/raw retention, unconfirmed setup and resume |
| Actual UI helpers and compaction | 19 | Counter conflicts, incomplete/duplicate rows, exact u64 values, absence/zero, unknown units, inert descriptions, preview bounds and blocked-platform explanation |

These counts identify reviewer checks and journeys, not a second unittest-method denominator. The full project suite separately passes 608 tests locally. Exact execution and hosted results are in [VALIDATION-0.7.0.md](VALIDATION-0.7.0.md).

Independent source reconciliation also compared **23 distinct source copies** with archive members, the recovered index, local selected/reused files and actual retained REA source-module identities. All agreed. The three fresh producer scopes and their remaining semantic unknowns match the public [REA report](REA-IOS-XR.md). This does not verify missing original executable carriers or prove runtime equivalence.

## Finding 1 — conflicting release banners selected a profile

The reviewer supplied a positive XR 7.x banner followed by a conflicting 6.x or 8.x banner. Identification originally used the first regex match per family and therefore still selected the XR profile. Reversing the order changed the outcome.

The repair examines every family signature, deduplicates identical family/version tuples, preserves distinct conflicting tuples and refuses ambiguous identity. The established IOS XE secondary IOSd-banner rule remains explicit. Regression cases cover both orders, conflicting supported versions, conflicting out-of-policy versions and repeated identical banners. The independent replay also confirmed collection stops after identity for a contradictory response.

## Finding 2 — counter conflict appeared conflict-free

The reviewer parsed two different input-error values for the same interface and passed the actual result to the inspector's JavaScript helper. The parser correctly removed the counter and recorded `conflicting_counters`, but the new table checked only `conflicting_fields` and displayed a reassuring no-conflict label.

The repair displays field and counter conflicts together. It also shows duplicate interface records and `complete: false`. Missing counters remain unobserved rather than zero. The reviewer reran the original reproduction against the actual helper and confirmed the repaired text. The Node regression preserves exact large integer values and makes unknown drop units explicit.

## Harness corrections retained separately

The root XR integration harness initially expected a counts dictionary without zero-valued states; the actual queue correctly reported every state. Two assertions were corrected without changing the implementation. An independent resume probe initially expected the error name to contain `mode`; the established `resume_config_mismatch` reason correctly rejected the changed scenario. Its assertion was corrected and all eight journeys rerun. These are retained as harness corrections, not reported as product defects.

## Review boundaries

Review used original synthetic transcripts, inert recovered source and local replay. No vendor source was executed, no live device was contacted and no customer capture was published. The separate root integration suite exercised a real local SSH emulator. Browser display helpers were executed in Node; no new complete browser visual audit or accessibility certification is claimed.

The review deliberately does not expand the XR contract to routes, ARP, MAC, VLANs, switchports, admin commands, enable mode or arbitrary release syntax. Hardware qualification remains open. The retained private evidence preserves scripts, source identities, before/after failures, complete results and the replay artifacts. The [public metadata receipt](rea-0.7.0-review-receipt.json) links the selected checks and hashes without embedding recovered source.
