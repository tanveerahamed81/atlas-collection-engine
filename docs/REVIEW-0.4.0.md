# Independent review: switchport and VLAN collection

Date: 2026-12-10. Scope: the independently authored Atlas 0.4.0 Cisco IOS XE switchport/VLAN extension, its source contracts, bounded parsing, evidence retention, and diagnostic attribution.

**All 59 independent parser checks and all 17 independent replay/attribution checks passed against stable implementation bytes.** The reviewer did not edit the implementing agents' package files. Findings were returned to their owners and checked again after correction. The project's full unit/integration suite is reported separately.

## What the reviewed sources establish

The new command literals are `show interface switchport` and the ordered VLAN alternatives `show vlan brief`, `show vlan-switch brief`. The reviewed optional-pipe helper supplies no suffix when the capability is explicitly false. The IOS XE switchport branch does not require the SG-specific interface-status dependency. The higher-level recovered L2 task joins interface and switchport results by normalized interface name; Atlas exposes these command observations separately.

The supported switchport facts are operational mode, encapsulation with its administrative or operational source, and access/native/voice/allowed VLAN observations. The selected IOS parser does not establish normalized administrative mode or enabled state. Those fields are deferred. The VLAN table establishes ID, name, raw status and normalized status. Its trailing port text does not establish a normalized port-membership contract, so Atlas does not publish one.

The selected command dispatch has no numeric IOS XE version gate. Atlas's 16.x/17.x qualification gate is a narrower implementation policy. The recovered VLAN schema permits 4095 and the switchport schema permits zero; Atlas deliberately admits IDs 1..4094. Reversed ranges, malformed tokens and unfinished lists remain uncertain rather than being repaired into asserted facts.

## Findings and closures

| Finding | Correction and independent closure |
|---|---|
| A proposed Switchport declaration requirement would have rejected otherwise source-supported partial Name sections. | Framing uses a valid Name plus a supported field. A mode-only observation remains usable, with unobserved VLANs explicitly absent. No administrative/enabled state is inferred. |
| Expanding ALL for every interface could amplify a short command response into millions of IDs. | ALL is a symbolic, complete observation of the qualified 1..4094 domain. NONE is an explicit empty set; unobserved and unknown remain different states. A 4096-record ALL probe kept every set symbolic. |
| Comparing every duplicate interface observation with every earlier row introduced quadratic duplicate handling. | Per-interface, per-field history indexes one comparison value and marks preceding rows on the first conflict. Canonical short/full aliases still detect contradictions. A local 256/512/1024/2048-row probe took approximately 8/17/32/65 ms after the change. |
| Repeated explicit ranges caused redundant expansion work even when the output set did not grow. | Every endpoint is validated, then unique intervals are sorted and merged before expansion. The same authored 50-record, 177 KB input with 500 full-domain ranges per record fell from about 2.14 seconds to 0.11 seconds and retained the exact same 204,700 IDs. These are local measurements, not deployment performance guarantees. |
| Rejected overlong or control-bearing name continuations could leave the preceding VLAN name fragment looking complete. | A rejected aligned continuation invalidates that active observation. Independent probes confirmed no truncated name escaped and a fresh-header sibling still parsed. |
| Slicing status at the Ports column could shorten an unknown token into a different or known token. | Status extraction retains the full bounded nonspace token. Probes preserve a long unknown status and prevent `suspendedX` in a narrow column from becoming `suspended`. |
| A rejected parse could lose its reason because the engine admitted no facts. | The command record retains bounded parsing diagnostics even for `parse_unknown`. An invalid VLAN 4095 keeps its reason and raw hash while creating no VLAN facts and triggering no parser-driven command fallback. |
| Command-level diagnostics could appear beside a different selected fallback attempt. | Diagnostics carry a zero-based attempt index. A two-attempt replay and the original Atlas display helper verified they appear only for the matching attempt; a missing index is not guessed. |

## Bounds and partial observations

The independent checks cover malformed Name boundaries, wrapped lists, dangling commas, invalid/reversed/out-of-domain ranges, conflicting repeated fields, canonical interface aliases, distinct subinterfaces, whole status tokens, VLAN auxiliary sections, split/wrapped names, duplicate VLAN IDs, Unicode digits, controls and bounded diagnostics.

Switchport parsing limits input to 2,000,000 characters, 50,000 lines, 4096 records, 4096 characters per line, 512 characters per scalar field, 64 trunk-list lines, 16,384 trunk-list characters and 1,048,576 materialized explicit IDs across the command. Over-budget explicit sets become unknown/incomplete; they do not become complete empty lists. ALL remains symbolic. Input truncation is reported and interrupts an active list's completeness.

VLAN parsing rejects an entire input above 2,000,000 characters or 50,000 lines, and caps accepted rows at 4096 completed observations. Individual lines, assembled names and status tokens are bounded. A row cap does not cut the final admitted wrapped name. Both parsers retain at most 100 diagnostic strings of 512 characters while counting the full observed diagnostic total.

Unknown output and a header-only VLAN response do not establish a successful empty table. Supported facts with diagnostics yield a partial result. Unsupported values stay raw/unknown, and contradictory observations remain visible. The offline inspector distinguishes symbolic ALL, observed NONE, unobserved and incomplete lists, shows conflicts, and preserves administrative/operational encapsulation attribution.

## Evidence identity and coverage

The independent four-way reconciliation matched recovered archive members, archived source-index declarations, local selected bytes and retained REA asset identities for **24 source copies covering 20 distinct inventoried files**. One inventoried file was outside the selected analysis scope. The four retained static analyses cover **19 unique selected files and 205,490 unique selected source bytes**; shared helpers appear in more than one producer, so file visits must not be presented as unique coverage.

| Retained REA analysis | Selected files parsed | Syntax failures | Semantic unknowns |
|---|---:|---:|---:|
| Switchport command/parser/helpers/task mapping | 12 | 0 | 5087 |
| Switchport VLAN-schema dependency | 1 | 0 | 481 |
| VLAN command/parser/validation/helpers | 9 | 0 | 5728 |
| VLAN status constants dependency | 1 | 0 | 510 |

The switchport producer inventories 13 files, with one unselected file and one selected source whose examination is limited. The constants producer also reports limited examination. Application/semantic relationships remain partial or unknown. Exhausting an identity view proves only that view's asset identity coverage.

The original carrier and original source-map bytes are absent from the supplied recovery archive. Their hashes remain archived provenance declarations. Recovered source bodies and complete REA graphs are retained privately; the public repository uses original implementation code and sanitized metadata.

## Reviewed implementation identity

The final replay checks bind to package identity `ab4ac1ddd6821cd7909afaf83b5cc0f829953acb702dcd82d5e8fafde6e6d2b1`. Both new parser files are included in the run's implementation binding. Raw artifact hashes and the generated manifest verified in the independent replay.

| File | SHA-256 |
|---|---|
| `atlas_collector/switchport.py` | `fab3d22f652ec2457bae0f6f61278f6df8485d84190712759516f7206c2bb52f` |
| `atlas_collector/vlans.py` | `a6be3874e4077eac5660a3117e1614be357e94d5830254f8de3675e6264aec78` |
| `atlas_collector/engine.py` | `77a951f74bd1c1d28e4def6bb9ce1da297c0d0bd2d9a37998ec69f2f96822101` |
| `atlas_collector/inspector.py` | `819a72976c81a943ca682307115933d0bfd45087a3cab19cc2457b8ef183d8f5` |

No recovered vendor module, production device or live network was executed in this review. The parser and integration probes use authored synthetic inputs; the display check executes only an original Atlas pure JavaScript helper. Static REA evidence and these tests do not establish full vendor behavioral equivalence, device-lab qualification or interactive browser qualification.
