# REA v0.11 — L3 address meaning and completion scheduling

Version 0.11 adds two deeper source reconstructions and an executable IOS XE local IPv4 observation. The work starts from the exact published v0.10 baseline, restores its retained evidence, selects fresh questions, follows their source dependencies, and subjects the findings to independent source and implementation review.

The result is a more precise answer to two questions:

1. **What does an interface-address row actually mean before a relationship resolver compares it?**
2. **What work and state changes lie between finished collection and a finished snapshot?**

The first question now has a traced command/parser/enrichment/loader path. The second now has a concrete job plan, settings rules, queue-selection predicates and presentation logic. The final expected-topic fold, concrete topology executor and application Kafka runner remain open. The source chapters preserve that boundary instead of filling it with a plausible coordinator.

## Start here

| Read or run | Purpose |
|---|---|
| [L3 address and identity reconstruction](reconstruction-l3-identity-v0.11.0.md) | Follow the separate IPv4 command, parser roles, VRF defaults, unnumbered/ARP/FHRP enrichment and normalized address storage. |
| [Completion reconstruction](reconstruction-completion-v0.11.0.md) | Examine scheduling priorities, action filters, partial scheduling, topology history, queue selection, client state and acknowledgement boundaries. |
| [Original local IPv4 implementation](local-ipv4-observations-v0.11.0.md) | Inspect Atlas's bounded parser, attributed model, ambiguity rules and offline inspector. |
| [Independent review](REVIEW-0.11.0.md) | See the challenged claims, actual corrections, rechecks and remaining limits. |
| [Validation](VALIDATION-0.11.0.md) | See the tested code, dependency versions, original-engine tests, generated examples and hosted matrix. |

The original authored code is in [ip_interfaces.py](../atlas_collector/ip_interfaces.py) and [local_addresses.py](../atlas_collector/local_addresses.py). The public source receipts are [completion evidence](evidence/rea-completion-v0.11.0.json) and [L3 evidence](evidence/rea-l3-identity-v0.11.0.json). Recovered source bodies and complete REA bundles are excluded from the public repository.

## What changed in understanding

| Earlier open boundary | New source-supported conclusion | Consequence for Atlas |
|---|---|---|
| Local interface address producer | IOS/XE L3 uses the separate `show ip interface` path. | Add an independently attributed command; do not reinterpret the existing physical-interface parser. |
| Meaning of an address list | Later mapping can add borrowed unnumbered, selected ARP-derived and FHRP virtual entries. | Explicit primary/secondary fields and borrowed references remain separate. |
| No VRF marker | The recovered parser supplies initialized/native defaults. That is different from an explicit output marker. | Preserve unknown context in the supported Atlas subset. |
| L3 interface identity | The selected lookup is device ID + interface name + snapshot; it has no VRF predicate. | Do not assume network-wide ownership or merge contexts by address alone. |
| Work after collection | Job planning assigns topology, labels, graph-cache, historical-data and report priorities. | Treat priorities as a plan; require separate evidence for worker ownership and successful dependency completion. |
| Topology “already run” | The predicate checks creation time, not successful completion. | A created job is not proof of a completed model. |
| Client snapshot state | A presentation helper maps `finishing` to `loading` and can substitute display fields. | Distinguish stored state, helper output and client presentation. |
| Message acknowledgement | A selected base-job Rabbit callback acknowledges before calling its handler; Kafka runner policy remains unclosed. | Keep broker-specific observations and runtime bindings separate. |

Each row is expanded and anchored in the two source chapters. These are static observations about selected recovered text. They are not appliance execution traces or evidence of complete proprietary-engine equivalence.

## REA evidence scope

| Measure | Completion study | L3 study | Combined |
|---|---:|---:|---:|
| Fresh selected source bodies | 11 | 18 | 29 |
| Fresh selected bytes | 96,903 | 202,806 | 299,709 |
| Reused source memberships | 3 | 4 | 7 |
| Recorded claims | 28 | 26 | 54 |
| Claims with exact byte anchors | 26 | 23 | 49 |
| Byte-anchor instances | 42 | 69 | 111 |
| Fresh parse failures | 0 | 0 | 0 |
| Retained semantic unknowns | 3,374 | 9,103 | 12,477 |

The five unanchored claims concern bounded searches, provenance or authored policy. They are not represented as source-code observations with missing citations. The independent byte audit checks 36 source memberships, 102 distinct byte ranges and 16 exact module-item views. Seven unchanged bodies, totaling 125,471 bytes, reuse their original parents. Two fresh complete analysis parents were produced once; canonical module identities were paged before detail views were selected.

Complete syntax coverage is not complete semantic coverage. Both fresh analyses retain partial application coverage and unknown semantic coverage. One source in each study has limited examination. REA's retained unknowns and limits stay in the receipts. No recovered JavaScript or SQL was executed.

### Restoration is part of the evidence chain

The public baseline is commit `5dea282e4fdf223d240ee32de3e943f522887d50`. The saved v0.10 checkpoint was recovered using its independently retained SHA-256, then verified against that Git checkout. Verification covered its 528 outer members, the original archive's 19,031 members, 16,913 indexed source bodies, four complete REA parents, 69 selected-source occurrences, 94 earlier anchors and six CI receipts.

The restored original archive digest is `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. The source-index digest is `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. Matching body bytes verify the selected recovered text. Source-map/carrier identity remains inherited index metadata because those carrier bytes are absent; restoration does not silently upgrade that provenance.

## What the new implementation does

The admitted IOS XE plan adds the literal `show ip interface`. The parser recognizes bounded primary/secondary IPv4 prefix or dotted-netmask forms, separate ordinary/tunnel VRF markers, unnumbered references and explicit disabled-IP records. It fences unsupported boundaries so fields cannot leak into a previous interface.

The pure model binds observations to the exact command capture and device attempt. It preserves named contexts and unknown context, withholds contradictory numbered records, marks same-context overlaps ambiguous and retains partial observations as candidates. It opens no connection and changes no parsed facts. Every numbered address remains excluded from correlation and discovery.

The offline inspector displays each address and its source line, plus the containing interface record and borrowed-reference state. Saved execution explanation and finalized-snapshot reopening use the recorded result. An older snapshot does not acquire a fabricated local-address feature when read with newer code.

Run the authored scenario:

```bash
python -m atlas_collector demo --output runs/demo-v0110
python -m atlas_collector verify --output runs/demo-v0110
python -m atlas_collector explain --output runs/demo-v0110 --address 192.0.2.1
```

The intentionally unsupported third device makes the demo partial and produces exit code 2. Open `runs/demo-v0110/index.html` and select an admitted XE device. The [saved XE example](../examples/demo-inspector.html) is generated by the engine. The separate [XR example](../examples/demo-xr-inspector.html) retains its existing command slice and does not gain the XE command.

## What remains unresolved

The missing completion boundary is specific: no selected executable caller calculates the final expected-topic set, folds the barriers and runs the final topology transition. The selected priority planner, queue selectors and state helpers do not prove that connection. The historical consumer's accessor, registration and exact carrier binding also remain unclosed.

The L3 closure still depends on missing generic helper/type paths, unexecuted database behavior and unqualified runtime input. The normalized model's handling of an internal unknown-mask sentinel is not demonstrated in a deployed database. The new Atlas parser covers a declared IPv4 subset; it does not qualify complete Cisco output, IPv6, every platform or physical-device identity.

These gaps are actionable evidence requests: recover the actual coordinator and topology executor, close the missing helper contracts, and collect an authorized hardware-lab corpus with expected results. The [roadmap](ROADMAP.md) keeps those tasks separate from the functionality implemented and tested here.
