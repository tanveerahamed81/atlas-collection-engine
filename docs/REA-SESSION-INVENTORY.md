# REA reconstruction: session preparation and hardware inventory

Release 0.3.0 · reviewed 2026-12-10 · IP-FABRIC-DECONSTRUCT

This release adds a source-grounded session-preparation stage and an independently written IOS XE hardware-inventory parser. This document separates recovered-source observations, Atlas implementation choices, executed validation, and remaining uncertainty. It does not claim full proprietary-engine parity.

## 1. What was actually analyzed

The recovered input was `IP_Fabric_Appliance_Recovery_v20.zip`: 35,406,091 bytes, 19,031 entries, SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Selected source bytes were matched against the archive's `baseline_v9/v9/recovered/source-index.json`, SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`.

REA 6.10.1 ran three fresh static analyses. The inventory scope was expanded when review identified an exact command dependency that also needed inspection. The earlier narrower result was retained, rather than represented as additional unique source coverage.

| Analysis | Selected files | Text bytes | AST nodes | Syntax failures | Semantic unknown observations |
|---|---:|---:|---:|---:|---:|
| Session setup, width exclusion, initialization order and CLI error propagation | 9 | 106,138 | 11,490 | 0 | 4,160 |
| Inventory dispatch, parser and schema | 3 | 8,104 | 1,038 | 0 | 399 |
| Inventory expanded with the pipe helper | 4 | 23,643 | 2,580 | 0 | 990 |

The second inventory selection contains the first three files. The current extension therefore examines **13 distinct source files totaling 129,781 bytes**, not 16 unique files. Counts from previous releases are not added to this number. Focused retained-evidence views and direct source reading checked the modules and relevant branches. Exact evidence IDs, input digests, source hashes, line anchors, coverage, and bundle hashes are in:

- [Session receipt](rea-0.3.0-session-receipt.json).
- [Inventory and pipe-dependency receipt](rea-0.3.0-inventory-receipt.json).

Syntax/examination coverage is complete only for the selected inputs. REA semantic status remains unknown; imports and the full application were not executed. The original carrier and source-map bytes were absent from the recovered archive, so index-declared carrier hashes were not independently rederived. This is not proof of a fresh full 8.2.6 appliance audit.

## 2. Session preparation: source contract to implementation

| Source claim | Observed behavior | Atlas behavior |
|---|---|---|
| `SRC-PREP01` | Cisco paging dispatch chooses `terminal length 0` for IOS XE, with no release-number condition in that branch. | Send only this exact literal after the existing IOS XE 16.x/17.x qualification. The version restriction is Atlas policy. |
| `SRC-PREP02` | The IOS XE paging parser accepts a response whose trimmed body is empty. | Separate terminal framing success from setup acceptance. Nonempty framed output becomes `preparation_unexpected_output`. |
| `SRC-PREP03` | The paging task is nonfatal with a false default, but the CLI loader propagates command timeouts and stops initialization when disconnected. Initialization is serial and follows identification. | Unsupported, denied, or unconfirmed setup remains visible as partial and uses bounded paging. Timeout or invalid framing stops observations. |
| `SRC-PREP04` | The reviewed Cisco terminal-width task enables ENCS and NX-OS; IOS XE is absent from both applicability and command selection. | No width command is added to the IOS XE plan. |

The implementation is in [preparation.py](../atlas_collector/preparation.py), [contracts.py](../atlas_collector/contracts.py), and [engine.py](../atlas_collector/engine.py).

The preparation specification is separate from the observation DAG. Validation requires the exact known key and command, rejects invalid types and duplicate keys, and leaves the existing show-command restrictions intact. Both stages validate before setup is sent. This adds no enable escalation, credential rotation, monitor command, pipe probe, width setting, or context change.

### Follow the decision

```mermaid
flowchart TD
    A["Qualified IOS XE identity"] --> B["Validate preparation and observation plans"]
    B --> C["Capture terminal length 0 response"]
    C --> D{"Framing outcome"}
    D -->|"Unsafe or incomplete"| E["Stop session; skip observations"]
    D -->|"Complete"| F{"Empty accepted body?"}
    F -->|"Yes"| G["Record applied setup"]
    F -->|"No or refused"| H["Record partial setup"]
    G --> I["Collect with pager and byte limits"]
    H --> I
```

A preparation record is in the normal command-evidence stream. It has `phase: session_preparation`, an `applied` flag, and an explicit continuation decision. Each attempt retains its raw bytes and hash. It creates no parsed fact table. Bytes are persisted before interpreting the response; package continuity is checked before the result contributes to accepted state. The pager, byte limits and deadlines remain active after a successful setup.

| Result | Applied | Continuation | Device outcome contribution |
|---|---:|---|---|
| Successfully framed, empty/whitespace response | Yes | Observations | Successful setup |
| Unsupported syntax | No | Bounded pager | Partial |
| Authorization denied | No | Bounded pager | Partial |
| Nonempty framed response | No | Bounded pager | Partial |
| Timeout, disconnect, output/page limit, cancellation, or desynchronization | No | Session invalid | Further observations stop |

## 3. Hardware inventory: source contract to implementation

| Source ID | Relevant source | What it establishes |
|---|---|---|
| `SRC-INV01` | `commands/cisco/showInventory/index.js` | Shared Cisco command and parser dispatch. IOS XE uses the base command plus an optional helper suffix. |
| `SRC-INV02` | `commands/cisco/showInventory/parsing/index.js` | NAME/DESCR and PID/VID/SN structures, split serial line, optional chassis index, duplicate behavior and false-empty weakness. |
| `SRC-INV03` | `commands/cisco/showInventory/validateParsing.js` | Native schema fields and permitted empty values. |
| `SRC-INV04` | `commands/cisco/helpers.js` | The false pipe-enable flag returns an empty suffix, establishing the plain `show inventory` command. Unrelated helper exports do not become Atlas capabilities. |

Paths above are under `packages/discovery-shared/src/worker/configuration/`. The receipt gives complete logical paths, hashes and index records.

Atlas sends `show inventory` after the existing IOS XE observations. The command has no alternative and no pipe suffix. The same source routes other Cisco families, but this does not qualify additional Atlas profiles.

### Input to normalized observation

This is an authored synthetic example, not a recovered customer capture:

```text
NAME: "Switch 1", DESCR: "Synthetic chassis"
PID: SYNTH-48, VID: V01, SN: SYNTH0001

NAME: "Te1/1/1", DESCR: "Synthetic optic"
PID: SYNTH-OPTIC, VID: , SN:
```

The second complete component observation becomes:

```json
{
  "name": "Te1/1/1",
  "description": "Synthetic optic",
  "product_id": "SYNTH-OPTIC",
  "version_id": null,
  "serial_number": null,
  "chassis_id": null,
  "source_span": {"start_line": 4, "end_line": 5}
}
```

The parser in [inventory.py](../atlas_collector/inventory.py) retains a nonblank name and requires every record label. It accepts combined PID/VID/SN or PID/VID followed by a separate SN line. Explicit blank optional values become `null`. A missing label is incomplete, which is different from a present label with an unknown value.

Unknown text and malformed headers fence records so a later serial cannot complete an earlier component. Repeated or malformed part fields invalidate the active record. Valid sibling records remain available. Diagnostics are bounded to 100 strings of 512 characters, while the total diagnostic count remains visible. Source spans are inclusive and one-based.

Quoted header values can contain literal field labels. Repeated structural labels in unquoted fields and structural labels absorbed into serial text are rejected as ambiguous. Multiword serial strings remain opaque observed strings. Field and line-length bounds are explicit Atlas policies.

### Deliberate differences from the recovered parser

The recovered relevance counter is assigned positive one rather than incremented; its later greater-than-one guard cannot detect unparsed relevant output. Atlas does not reproduce this weakness. Blank, arbitrary, or unrecognized inventory output is `parse_unknown`. No verified empty-success grammar was established for this command.

The recovered deduplication can compare names only before their first dot. Atlas preserves complete component names and separate observations. If the same exact name and known serial has conflicting known product/version values, it retains the observations with diagnostics. It does not select an arbitrary winner. An unknown value does not establish a conflict.

An optional chassis index is derived only from the explicit supported name/description labels. Conflicting labels leave the index unknown with a diagnostic. This index is not a device identity. Inventory does not replace the fingerprint, merge addresses by serial, establish power redundancy, infer health, or create neighbor candidates.

## 4. Review and executed checks

Three parallel reviewers/builders separated source reconstruction, preparation implementation, and inventory implementation. Each implementation received a peer review from another role. Root integrated the stages and ran the full suite. The independent critic also replayed 12 targeted post-fix cases. [REVIEW-0.3.0.md](REVIEW-0.3.0.md) records the concrete findings and closures.

Local execution passed all **253 tests with no failures or skips**, including isolated real SSH server journeys. The tests include 32 inventory contracts, 12 preparation contracts/journeys, three empty-fragment replay regressions, and three additional inventory integration journeys. The existing scope, terminal, cancellation, fencing, evidence integrity, resume identity and offline inspector checks also ran. See [VALIDATION-0.3.0.md](VALIDATION-0.3.0.md) for exact results and the hosted matrix.

## 5. Remaining uncertainty

- These sources support a declared behavioral subset, not an exhaustive reconstruction of the original engine.
- No recovered vendor module or appliance was executed. No production device was contacted.
- Authored fixtures and loopback SSH tests do not establish compatibility for every IOS XE device or release.
- Inventory schema, conflict diagnostics, field limits and strict framing are independent Atlas decisions.
- Initial discovery still uses one bootstrap command; broad multi-vendor identification, XR/NXOS collection profiles, API adapters, virtual contexts, full VRF modeling, chassis correlation and production scale remain open.
- The source index provides retained provenance. Original bundle/source-map bytes would be required to rederive carrier provenance independently.

Recovered code, carrier packages, full source-bearing REA graphs, credentials and customer captures are excluded from the public repository. Public artifacts contain original implementation, synthetic fixtures, and bounded source metadata/contracts.
