# Switchport and VLAN reconstruction — 0.4.0

This release adds two original parsers and source-linked IOS XE command profiles. The observations are separate: a switchport's permitted VLAN list does not prove that those VLANs exist, are active, or forward traffic. A VLAN ID/name/status record does not establish port membership. The offline inspector displays both tables and links each table to its command evidence.

## Evidence and source identity

The input is the already recovered project archive, SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Its archived source index has SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04` and 16,913 records. Selected source files were checked against the index's byte counts and hashes before analysis. Independent review reconciled archive members, index declarations, extracted bytes and retained REA asset identities.

REA 6.10.1 performed fresh static JavaScript/TypeScript analyses. Retained module views were used for follow-up inspection. Vendor modules were never imported or executed. Exact source paths, line anchors, source hashes, analysis identities, coverage limitations and implementation differences are recorded in:

- [Switchport receipt](rea-0.4.0-switchport-receipt.json)
- [VLAN receipt](rea-0.4.0-vlan-receipt.json)
- [Independent review](REVIEW-0.4.0.md)

Recovered bodies and full graphs remain outside Git. The original carrier and source-map bytes are absent from this recovery archive. Their index declarations cannot independently establish the original appliance build, complete source provenance, or a full 8.2.6 audit. Syntax analysis also does not prove dynamic behavior or hardware compatibility. Partial application coverage and semantic unknowns remain explicit in the receipts.

Four fresh analyses examined **19 distinct selected files** (23 file visits because helpers recur). The builders retained 21 follow-up views; the reviewer separately reconciled retained asset identities. One additional inventoried task file was not selected for analysis and is excluded from those 19 files.

| Analysis | Selected files parsed | Syntax failures | Recorded semantic unknowns |
|---|---:|---:|---:|
| Switchport command/parser/helpers/task mapping | 12 | 0 | 5087 |
| Switchport VLAN-schema dependency | 1 | 0 | 481 |
| VLAN command/parser/validation/helpers | 9 | 0 | 5728 |
| VLAN status-constants dependency | 1 | 0 | 510 |

The two dependency follow-ups closed specific gaps: the switchport schema's referenced VLAN bounds and the VLAN normalizer's referenced status constants. These counts describe scoped static analysis, not a whole-application audit. Semantic unknown counts can overlap across runs and are not added into a unique total.

## 1. Resolve the exact commands

| Observation | Selected recovered evidence | Atlas command choice |
|---|---|---|
| IOS/IOS XE switchport | `SRC-SWP01` command dispatch, `SRC-SWP02` IOS wrapper, `SRC-SWP05` pipe helper | `show interface switchport` |
| IOS/IOS XE VLAN brief | `SRC-VLAN01` command dispatch, `SRC-VLAN04` pipe helper | `show vlan brief`, then `show vlan-switch brief` |
| Optional pipe | Explicit false-flag branch returns an empty suffix | Select that branch; send bare commands |
| Release selection | These selected command paths do not impose the Atlas major-version policy | Keep the existing positive IOS XE identity and accepted 16.x/17.x version syntax as an Atlas restriction |

The second VLAN command runs only after an explicit unsupported-syntax result. Denial, timeout, disconnection, truncation, unknown parse and partial parse do not trigger it. This is the existing Atlas fallback policy; a declared candidate list alone does not prove all proprietary transport behavior.

The selected IOS XE switchport command has no SG-only interface-status dependency. At a higher level, the original Layer 2 task requires interface observations and optionally uses switchport observations before joining by normalized interface name. Atlas keeps the two command outputs separate. This release does not reproduce the entire task or declare a complete interface/VLAN relationship. Both new commands require qualified identity and create no discovery candidates.

## 2. Parse switchport sections

The independently written [switchport.py](../atlas_collector/switchport.py) recognizes bounded `Name` sections and source-supported observation labels. The main row fields are:

| Field | Meaning and unknown behavior |
|---|---|
| `interface` | Canonical interface identity for this section; raw output remains available |
| `operational_mode`, `operational_mode_raw` | Standardized operational mode and the observed token; absent stays null, unsupported stays unknown with diagnostics |
| `administrative_encapsulation_raw`, `operational_encapsulation_raw` | Separate observed encapsulation labels; neither is configured port mode |
| `encapsulation`, `encapsulation_source` | Operational value when present; otherwise administrative fallback, with its source recorded |
| `access_vlan`, `native_vlan`, `voice_vlan` and raw partners | Separate accepted numeric VLAN IDs; absent or unsupported observations remain null with their raw evidence |
| `trunk_allowed_vlans` | State, materialized IDs when applicable, observed fragments and completeness |
| `source_span` | Inclusive one-based lines in the decoded command body |
| `conflicting_fields` | Contradictions within a section or among observations of the same canonical interface |

An explicit unknown operational encapsulation cannot be replaced by a known administrative value. Configured `Administrative Mode` and `Switchport` enabled/routed normalization are deferred because the selected IOS parser does not establish those outputs. Unknown labels remain diagnostics; they are not silently consumed as supported facts. A name without any supported observation does not become a successful empty record.

### Allowed VLAN lists

| State | `ids` | `complete` | Interpretation |
|---|---|---|---|
| `explicit` | Sorted bounded list | true | Every accepted token was consumed |
| `all` | null | true | Symbolic domain 1..4094 |
| `none` | empty list | true | Explicit observed empty set |
| `unobserved` | null | false | Field absent |
| `unknown` | null | false | Invalid, unfinished, contradictory or resource-limited observation |

Read state and completeness together. Null alone is insufficient to interpret the list. `all` stays symbolic to avoid expanding 4,094 integers for every interface. Explicit ranges are validated before materialization. Negative, reversed, out-of-range, unfinished and unsupported forms cannot become an accepted subset. Numeric continuations are allowed only while the list is active and adjacent. A new section or field closes the old list.

Duplicate interface observations are retained. Known disagreements produce conflict diagnostics rather than a silently selected winner. A partial row does not erase independently accepted sibling rows.

The recovered shared switchport schema admits 0..4095. Atlas's accepted numeric values remain 1..4094; this differs from the separate recovered VLAN-table schema, whose lower bound is 1. Both differences are explicit in the receipts.

## 3. Parse VLAN brief records

The independently written [vlans.py](../atlas_collector/vlans.py) derives column positions from the observed header. It accepts the bounded fixed-column form, supported adjacent name continuations, and a constrained name/status split. Unrelated text and auxiliary tables fence parsing until a new valid header. A malformed numeric record cannot borrow the next record's fields.

Each row contains `vlan_id`, `name`, `status`, `status_normalized` and `source_span`. An explicitly blank name is null. Original status spelling is retained. The standardized status is `active` for `active`; `inactive` for the observed suspended/shutdown/unsupported spellings listed in the receipt; otherwise `unknown` with a diagnostic. Duplicate IDs and conflicting names/status remain separate observations and make the parse partial.

Atlas accepts IDs 1..4094. The recovered schema's upper bound is 4095; the narrower accepted range is a deliberate reconstruction choice. The original parser does not emit the trailing port column. Atlas therefore makes no VLAN-to-port membership claim from this command. Wrapped trailing port text remains in the raw evidence.

Blank and header-only responses are `parse_unknown`. No selected evidence establishes a verified empty-database grammar. Unknown does not mean the device has no VLANs.

## 4. Preserve the collection contract

Both parsers return `rows`, `recognized`, `unparsed_lines` and `unparsed_count`. Detailed diagnostics are capped at 100 entries of 512 characters; total diagnostic counts remain visible. Input, record and expansion limits are documented in the receipts and enforced in code. Exceeded bounds produce diagnostics; they never silently certify complete input.

The existing engine writes each command capture before parsing, checks implementation continuity, retains command-level source IDs, and accepts a device artifact only under its current lease. Parser success cannot repair a failed transport. Each parsed command now also retains bounded `parse_diagnostics`, including rejected `parse_unknown` outcomes. Its zero-based `attempt_index` binds the explanation to the attempt that supplied it; the inspector does not show final-attempt diagnostics beside an earlier fallback response. Rejected parses still create no accepted facts or satisfied dependencies. The CLI exposes partial and unknown results distinctly, and the offline inspector keeps decoded/raw/hex evidence alongside the new tables.

## 5. What this establishes

| Question | Result |
|---|---|
| Exact IOS XE command literals and optional-pipe branch? | Answered within the selected recovered command/helper files |
| Selected switchport/VLAN parser fields, schemas and helper relationships? | Answered within the selected static source scope; dynamic resolution remains partial |
| Original independent Python implementation and synthetic end-to-end evidence? | Executed results recorded in [VALIDATION-0.4.0.md](VALIDATION-0.4.0.md) |
| Full interface/VLAN membership or forwarding model? | Not implemented by these observations |
| Every Cisco release/output variant? | Unresolved; requires a captured hardware qualification matrix |
| Full proprietary collection-engine equivalence or complete appliance audit? | Not established |

See the review and validation records for repaired findings, independent probes, exact test results and remaining limits.
