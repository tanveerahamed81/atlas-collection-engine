# Independent parser review for Atlas 0.2.0

## Review scope

This review checked the new IOS XE interface and CDP parsers against the retained-source behavior contract and independent synthetic edge cases. It focused on false success, malformed record boundaries, cross-record field leakage, incorrect discovery candidates and numeric conversion failures. It did not execute vendor code or connect to production devices.

The selected source identities and fresh REA analysis receipts are recorded in `source-ledger-0.2.0.json` and `rea-0.2.0-receipts.json`. Observed upstream behavior and independent Atlas design choices are separated in `REA-INTERFACES-CDP.md`.

## Interface findings and closure

| Finding reproduced independently | Correction and observed result |
|---|---|
| Arbitrary state text beginning with `up ` became normalized `up` with no diagnostic. | Exact state recognition now keeps unrecognized suffixes unknown and reports partial parsing. The state whitelist was also aligned to the observed `up (spoofing)` form. |
| An indented description containing the words `line protocol` was mistaken for a damaged header, discarding that description and later MTU fields. | Header detection now respects record structure. The same description and its following MTU remain in the correct record without a parse issue. |
| After a valid record, a damaged header such as `Gi1/0/2 up` or a bare interface name allowed subsequent description, counters or MAC facts to attach to the previous interface. | Unindented or interface-shaped malformed boundaries close the preceding record. The reproductions retain its original facts and report later orphan fields, with no cross-record attachment. |
| A 5,000-digit counter raised Python's integer conversion exception and could fail collection instead of returning partial data. | Bounded numeric conversion reports a diagnostic. The oversized field stays absent; valid sibling fields survive. The maximum unsigned 64-bit counter remains exact, while a value one greater is rejected as partial. |

The independent review reran the interface suite at the first correction point: **23 tests passed**. It also exercised eight focused cases covering these defects, bare-name boundaries, unsigned 64-bit edges and a valid counter followed by malformed text. The subsequent exact spoofing-form regression is part of the implementation author's expanded suite; this review count is not the total release test count.

Retaining an earlier valid observation after a later malformed field is acceptable under the declared policy because the parser reports partial parsing and retains the raw evidence. Two conflicting valid values do not silently select a winner. Missing counters remain unknown rather than zero. Output-drop units remain explicitly unknown without the platform dependency.

## CDP findings and closure

The independent audit found three damaged-label cases that the author's initial tests did not cover. After an otherwise complete first neighbor, each could attach a new management address to the preceding identity or ports:

- A truncated `Device` header.
- A damaged `Device IDx:` label.
- A malformed `InterfaceGi...` label lacking the expected separator.

The parser now treats damaged Device prefixes as record barriers and damaged Interface prefixes as invalid required fields, outside descriptive Version text. Independent reruns confirmed **zero discovery candidates in all three reproductions**. The Device cases preserve the earlier complete neighbor without attaching the later address; the malformed Interface case rejects the affected record.

A fourth independent check confirmed that damaged-label lookalikes inside Version text remain descriptive and produce no address candidates. Earlier independent checks also confirmed that ordinary IPv4/IPv6 lines inside Version text and a malformed address-section heading do not become discovery candidates. The author reports **31 focused CDP tests passing** after adding the three regressions; those are separate from the independent direct reproductions described here.

These changes preserve valid records beside malformed siblings while making incomplete or conflicting parsing visible. Address candidates still require a complete neighbor record and a recognized Entry/Management address section. The engine remains responsible for address scope, exclusions, recursion, leases and work budgets.

## Evidence and qualification limits

Fresh REA passes parsed ten selected original-source files, totaling 56,500 bytes, with zero syntax parse failures. Application and semantic graph coverage remain partial. Interface source files match the retained identity/interfaces manifest; most do not carry a verified original carrier/map identity in that manifest. CDP files match a richer retained manifest containing historical carrier/map identities, but this continuation did not rehash the original carrier or source map.

The review establishes the observed behavior of these implementation revisions on the stated synthetic cases. It is not a whole-product certification, a proof of complete upstream parity, a physical IOS XE qualification, or an assurance that every CLI variant has been handled. Inventory, complete XR/NXOS collection and wider upstream parser/dependency behavior remain outside this review.

## Reviewed implementation identities

The following hashes identify the parser files after the reported corrections. Later edits require their own review assessment; these hashes do not claim repository-wide coverage.

| Repository file | SHA-256 |
|---|---|
| `atlas_collector/interfaces.py` | `a584b784a9c3aca72097b27f205a01012fc7ec11ef9b0c0dcba49e9217b7debd` |
| `atlas_collector/cdp.py` | `c5a7ea925b5f1433ed3e272d7c30314b675a07fafd5db307db2e16cb28975c5f` |

---

# Independent build identity closure review

## Result

Both original active-run identity failures are closed in the independently replayed cases. Reviewed engine SHA-256: `2472fb5389838b31a2c8eb4973860745165ae7b17a185f81bf2a20cf61ee53f4`.

The reviewed guard checks source continuity before sessions, after received bytes are persisted and before parsing, around device artifact acceptance, and before publication. Metadata and SQLite binding are checked at session, acceptance, and publication boundaries. A detected failure remains sticky and cancels the snapshot.

## Replayed original cases

| Independent scenario | Observed result |
|---|---|
| Replace the actual temporary package's `interfaces.py` during synthetic `show version`, before its lazy import | Raised `implementation_changed_during_collection_use_new_directory`. The changed module was never imported. |
| Replace `run.json` configuration hash during synthetic `show version` | Raised `run_metadata_changed_during_collection_use_new_directory`. The metadata substitution was confirmed to have occurred. |

Both scenarios executed only `show version`, closed the session, cancelled the snapshot and its task, and retained the received raw response. Each retained one raw file. Neither scenario accepted a device artifact, emitted a `device_finished` event, wrote a device artifact file, or published `report.json` or `manifest.json`.

## Method and limits

The original failure stimuli were rerun against separate temporary copies of the current implementation. The source replacement was an actual on-disk Python module replacement, not a mocked digest; the metadata case actually rewrote the temporary run's metadata file. Every reported outcome was checked with explicit assertions. Only the new independent collector and synthetic responses were executed. No vendor code or production device was used, and no repository implementation file was changed by these closure replays.

This closes the two reported reproduction cases. It does not attest arbitrary in-memory code changes, Python, dependencies, or all possible concurrent filesystem mutations. The separately reported first-report/first-manifest crash limitation was not changed or re-audited in this focused closure.
