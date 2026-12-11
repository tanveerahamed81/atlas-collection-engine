# Reconstructing identity, bootstrap and session selection

The recovered collection engine establishes device identity in two stages. An ordered probe catalog produces a provisional vendor, family and version. Vendor-specific dependencies can then collect more information and refine that identity before final validation and the worker's remaining initialization. IOS XR makes this distinction concrete: its identity task prepares paging, obtains inventory and can replace a provisional model with a chassis product ID.

Atlas v0.8.0 implements a bounded consequence of that finding: an explicit, attributable inventory-based model result. It preserves the admitted banner fingerprint and the existing command plan. A result can corroborate a banner model or supply a separately labeled model when the banner did not observe one. Ambiguous records, component descriptions, partial parsing and contradictions remain visible.

This chapter distinguishes **recovered static behavior**, **cross-source inference** and **independently chosen Atlas policy**. The [identity REA metadata receipt](evidence/rea-identity-v0.8.0.json) contains the full claim ledger, exact source hashes, inclusive line anchors, REA parent and module IDs, retained-view receipts and focused implementation-test record. The public repository contains original implementation code and metadata, not recovered vendor source bodies or vendor runtime.

## What the evidence establishes

This pass used the actual REA `analyze-javascript-application` producer on **26 selected recovered sources**, totaling **297,380 text bytes**. It parsed all 26 files, with zero skipped JavaScript files, invalid UTF-8 files or parse failures. The producer visited 32,776 AST nodes and recorded 1,081 findings; that last number is a static-analysis count, not a vulnerability count. Its full parent is:

`ev_14f4d9b43db5534c0aebc45c541775afe7ccb8c54fbf168c5390168b418272cf`

The complete retained Evidence is 43,392,055 bytes, with SHA-256 `954fcba0f1c45021c7a5df89033abd5628967f9ca5afb096ef59753d325df40e`. Focused retained views inspect the worker entry, probe catalog, show-version dispatcher, XR dependency builder and mapper, credential selector and SSH transition module. An asset-only page exhausts all 26 selected assets. The earlier broad module page returned only the first 100 of 789 retained graph nodes; it is not represented as exhaustive.

Five unchanged inventory and paging sources reuse the existing v0.7.0 profile parent:

`ev_4d34feac838a40b2243b1b67c36a0521a161934ac24a9a05042d373d6131a756`

The reused parent already covers the exact inventory dispatcher, record parser, validator and paging selectors needed to interpret the newly examined identity caller. Reuse preserves the original Evidence relationship without performing a redundant producer run. All **26 fresh and five reused source identities** agree across recovered archive bytes, the authoritative source index, extracted files and canonical retained REA source-module hashes. [Metadata receipt: `producer`, `source_identity_verified`, `sources`, `reused_parent`.]

Those checks identify the analyzed text; they do not establish full application equivalence. Fresh application coverage is **partial** and semantic coverage remains **unknown**, with **11,639 explicit unknowns**. The reused profile parent retains another 912 semantic unknowns. Complete syntax examination and complete individual retained views do not resolve arbitrary dynamic calls, imported helpers, promise flow or runtime behavior. No vendor source was executed and no vendor device session was performed for this reconstruction.

The archive's recovered-source index records original carrier and source-map provenance, but the original carrier and source-map bytes are absent. Their declared hashes have not been independently rederived. Archive naming and recovered source paths also do not identify a fully verified, runnable appliance build. Package aliases and imports preserve useful relationships, while unresolved or unselected modules remain explicit limits. [Metadata receipt: `limitations`; claims ID080-C09, C11, C13 and C34.]

## Bootstrap ordering before feature collection

The worker constructs a fresh `IpfCache` for a CLI connection and builds parameters whose version is initially null. After connection completion, it records the successful login and loads the fatal `osVersion` task. That task returns an identity only after initial probing, family dependencies, mapping and validation. The worker then emits `os_version`, stores `versionDetail` and selects the remaining initialization tasks. It requests serial before choosing the subsequent feature configuration. [ID080-C01–C05; `worker/app.js` lines 1898–1921 and 1948–2031; `tasks/_init/osVersion/index.js` lines 325–338.]

```mermaid
flowchart TD
    A["CLI shell ready"] --> B["Load next identity probe"]
    B --> C{"Identity result returned?"}
    C -->|"No; ordinary failure or false"| D{"More probes?"}
    D -->|Yes| B
    D -->|No| E["No identity: fail task"]
    C -->|Yes| F["Vendor and family dependencies"]
    F --> G["Map and validate identity"]
    G --> H["Emit os_version; initialize and select features"]
    B -->|"Unsupported device, connection error or timeout"| E
```

The diagram summarizes explicit caller sites and branches; it is a bounded static composition, not a recorded vendor execution trace. In particular, exact cache sharing and dependency execution belong to the separate cache/task reconstruction. A caller's declaration order and explanatory comment alone cannot prove runtime exactly-once behavior. [ID080-C15, C34.]

The worker's task failure policy is also conditional. A nonfatal failure can substitute a cloned default return value; a fatal task or command timeout propagates. Cleanup clears the session cache, removes the queued IP and destroys the connection. These are local worker observations, not claims about distributed publication or acknowledgement guarantees. [ID080-C04; `worker/app.js` lines 1923–1935.]

## Ordered probes are distinct from literal commands

The initial version catalog declares **19 unconditional descriptor entries** in this order. The names below are source module or descriptor identifiers; they must not be interpreted as a literal wire-command allowlist. A descriptor can have dependencies, parser dispatch or alternate behavior of its own. [ID080-C06; `tasks/_init/osVersion/index.js` lines 117–146.]

| Baseline position | Descriptor identifier |
|---|---|
| 1 | `showVersion` |
| 2 | `displayVersion` |
| 3 | `getVersion` |
| 4 | `showSysinfo` |
| 5 | `checkpointGoToCliVer` |
| 6 | `summary` |
| 7 | `enableShowVersion` |
| 8 | `showSysInfo` |
| 9 | `getSystemStatus` |
| 10 | `showSystemInfo` |
| 11 | `showSysVersion` |
| 12 | `systemResourcePrint` |
| 13 | `showSystemHardware` |
| 14 | `showController` |
| 15 | `forcepointVersion` |
| 16 | `showSystem` |
| 17 | `checkVersion` |
| 18 | `ogcliGetSystemInfo` |
| 19 | `showSwitch` |

A feature flag inserts `systemAbout` between baseline positions 15 and 16. Another inserts `systemInformation` after position 19. Syslog-worker discovery appends `showSystemDetails` and `showControlLocalProperties`. These conditions affect the actual catalog. The source specifically positions `showVersion` first and `enableShowVersion` before `showSysInfo`. The catalog length is not a fixed command or round-trip count. [ID080-C06–C07; same source, lines 117–152.]

The loop visits descriptors sequentially and stops loading them once its version value is no longer false. Known unsupported-device errors, connection errors and command timeouts abort. Other failures permit later probes. Exhaustion with no identity raises a no-configuration error. Preserving this distinction matters: a lost connection should not be disguised as a sequence of parser failures. [ID080-C08; same source, lines 153–180.]

One literal is directly substantiated: the unknown-family downloader sends **`show version`**. It combines prompt and output-clearing definitions because family is not yet known. Its wrapper can recover from a non-command-timeout dependency error by issuing `uname -a`; a Juniper marker can then cause `cli` and a retry. These are recovered source branches. Atlas does not add those shell commands or expand its probe scope. [ID080-C09–C10; `commands/_downloadCmd/showVersion/index.js` lines 62–118 and 134–144; `commands/_osVersions/showVersion/index.js` lines 46–70.]

## First-valid parser selection

The show-version dispatcher tries **28 parser functions** in priority order. IOS XE comes first, IOS second, NX third and IOS XR sixth. It keeps the first result accepted by validation. Ordinary parser errors allow the next parser; a known unsupported device propagates. When a returned object has a vendor property but lacks a version property, the dispatcher supplies a version-not-detected sentinel before validating it. [ID080-C11–C12; `commands/_osVersions/showVersion/index.js` lines 73–134.]

This is a first-valid selection rule. It does not compare every recognized banner to establish agreement. Atlas's existing contradictory-banner refusal is a separate, deliberately conservative admission policy. Similarly, the recovered XR parser captures a dotted three-component version, while Atlas's explicit XR7 restriction is an implementation boundary rather than a source-derived statement about vendor support. [ID080-C13; `commands/_osVersions/showVersion/cisco/iosxr/parse.js` lines 17–56; Atlas [profiles.py](../atlas_collector/profiles.py).]

The recovered XR parser can extract an optional processor platform and optional Chassis model, using platform as a model fallback. That provisional value can still change in the second identity stage.

## XR: from paging dependency to model PID

The vendor dispatcher routes Cisco to its family-specific dependency builder and mapper. Family `ios-xr` selects the XR refinement. The following chain connects the producer and consumer rather than relying solely on similar filenames. [ID080-C14–C21.]

| Stage | Recovered behavior | Exact anchor |
|---|---|---|
| Family dependency | Declare paging preparation before inventory. Comments explain inventory pagination and avoidance of later repeated preparation. | `tasks/_init/osVersion/cisco/ios-xr/getDependencies.js`: 1–16 |
| Paging command | Cisco XR selects `terminal length 0`. | `tasks/_init/disableTerminalPaging/cisco/getCommand.js`: 3–13 |
| Paging response | XR tests for a timestamp-shaped substring. | `tasks/_init/disableTerminalPaging/cisco/parseText.js`: 1–22 |
| Inventory command | XR selects `admin show inventory all` followed by `show inventory all`. | `commands/cisco/showInventory/index.js`: 10–35 |
| Parse and validate | XR routes into the shared Cisco inventory parser and validator. | Same dispatcher: 38–78 |
| Record production | Track NAME/DESCR and PID/VID/SN; emit description and PID through combined-line and split-serial paths. | `commands/cisco/showInventory/parsing/index.js`: 26–59, 61–113 and 123–163 |
| Model consumption | Find the first description containing case-insensitive `chassis`; a truthy PID replaces the model. | `tasks/_init/osVersion/cisco/ios-xr/mapResult.js`: 3–18 |
| Final identity | Validate the mapped object before returning it to the worker. | `tasks/_init/osVersion/index.js`: 309–338 |

All shortened paths in this table are relative to `packages/discovery-shared/src/worker/configuration/`. The receipt records their full paths, exact SHA-256 values and parent/module identities.

Two details affect reconstruction fidelity. First, the original inventory dispatcher annotates the administrative alternative as producing serials compatible with Cisco Coverage Checker. That compatibility annotation has not been independently validated. Atlas selects only the non-admin literal and makes no serial-equivalence claim. Second, the original inventory validator permits empty description, PID and serial strings despite requiring those properties. A validated record does not necessarily have a useful PID. [ID080-C17–C20; inventory validator lines 4–17.]

The mapper's first-match rule has a precise consequence: if the first chassis-description row has an empty PID, the mapper preserves the provisional identity even if a later chassis-description row has a useful PID. It also does not independently establish uniqueness or preserve a disagreement with the banner as a conflict. The shared parser can suppress certain repeated records by serial, description and interface-name prefix before the mapper sees them. Atlas instead preserves duplicate observations and applies a distinct ambiguity policy. [ID080-C19–C21.]

## Concrete normal and alternate paths

These examples use authored values to illustrate the cited branches. The reference column is a static inference from the recovered sources, not the output of executing vendor code.

| Input condition | Recovered branch | Atlas v0.8.0 result |
|---|---|---|
| Valid admitted XR identity; banner model absent; one supported `Rack 0` chassis record with PID `SYNTH-XR-48` | Early inventory can supply the model before final identity validation. | `complete`; `basis: inventory`; separate effective model and exact source reference. |
| The banner model equals that PID | Truthy inventory PID replaces the same model field. | `complete`; `basis: corroborated`; the base fingerprint remains unchanged. |
| Banner model `SYNTH-XR-24`, inventory PID `SYNTH-XR-48` | Truthy PID replaces the provisional model. | `partial`; explicit conflict; effective model withheld; both observations remain inspectable. |
| First chassis-description PID missing, later chassis-description PID present | First-match selection preserves the old identity. | Multiple eligible records remain ambiguous; no later or first-row winner. |
| Two identical supported chassis records | Parser deduplication can affect the retained rows; mapper chooses its first match. | Duplicate candidates remain explicit even when PIDs agree. |
| A fully parsed description says `Chassis fan tray` | Substring/PID selection can choose that component. | Candidate retained with component ambiguity; it cannot supply or corroborate a device model. |
| A useful candidate accompanies unconsumed inventory output | The reference has different parsing and validation rules. | `partial`; no effective model from incomplete evidence. |
| Inventory transport failed but stale facts remain in memory | Full handling depends on the separate dependency/cache contract. | The failed command cannot authorize facts; refinement is blocked. |

The fan-tray case was found by independent review using a fully parsed, authored inventory transcript. That exposed a real limit of matching the word `chassis` alone. The implementation now combines explicit positive record forms with component refusal, while retaining the rejected evidence as a candidate. The regression is in [test_identity_refinement.py](../tests/test_identity_refinement.py).

## Credential and session failure transitions

Credential selection is outcome-dependent. It preserves the supplied credential order, orders protocols with the preferred protocol first, filters to SSH when Telnet is disabled and excludes Telnet for private-key credentials. Each yielded attempt must be reported before another can be yielded. [ID080-C27–C29; `packages/discovery-shared/src/lib/cliCredentialSelection.ts`: 34–51, 116–180.]

| State and reported result | Observed transition |
|---|---|
| Before login; classified authentication error | Advance to the next credential. |
| Before login; classified connection error; another protocol available | Advance protocol for the same credential. |
| Before login; key credential, connection error and Telnet permitted | A special branch can advance credential because that key has no Telnet attempt. |
| Successful reported outcome | Stop iteration. |
| Already logged in; subsequent failure | Do not cycle credentials or protocols. |
| No permitted transition or no remaining attempt | Stop. |
| Next attempt requested before reporting the pending one | Raise an error rather than issuing another attempt. |

These branches are visible in selector lines 53–92 and 172–199. The connection classifier has explicit message/category exceptions; it is not a universal “any error means try Telnet” rule. Atlas does not implement this broader credential/protocol selection as part of identity refinement.

The SSH client separates transport connection, shell creation and interactive login. It records connection state early so later shell setup failures can disconnect the established transport. An authentication timeout disconnects and emits a connection error. After identification, the worker's `os_version` event updates the client's stored version and family-specific prompt detection. [ID080-C30–C32; `packages/ssh-telnet-clients/src/sshClient/client.ts`: 133–136 and 165–243.]

The SSH command method also has its own alternate-command rule. It requires an open shell, tries alternatives in order and returns the first successful output. Its timeout class disconnects; the explicit command-timeout class aborts; other Error objects can permit later alternatives while the first error is retained. Atlas's explicit-unsupported-only fallback remains narrower. Parser failure, connection failure and an unsupported literal therefore must not be collapsed into one generic retry decision. [ID080-C33; same client source: 267–338.]

## Other family refinement branches

NX-OS and IOS XE demonstrate why the second identity stage cannot be treated as a generic inventory lookup. NX-OS selects its first inventory row whose name is exactly `chassis`, ignoring case. XR searches description text. IOS XE chooses AP summary for platform names beginning `cat3` or `cat4`, otherwise SD-WAN local properties. [ID080-C22–C23.]

A nonempty AP summary calls a WLC-role setter. Its existing-list predicate has unusual behavior, so the reconstruction does not assert that it always appends WLC to every existing device-type list. Nonempty SD-WAN local properties can reject ordinary CLI-only discovery or produce a Viptela API identity during syslog-worker discovery. These branches substantiate family-specific refinement; they do not add NX-OS, WLC or SD-WAN collection capability to Atlas. [ID080-C23–C24; `tasks/_init/osVersion/cisco/ios-xe/mapResult.ts`: 10–59.]

## Atlas's deliberately narrower contract

The public function [derive_identity_refinement](../atlas_collector/identity_refinement.py) consumes already collected observations through [ObservationIndex](../atlas_collector/provenance.py). It does not change vendor, OS, version, confidence, admission, queue identity or the selected command plan. Its `effective_model` is an inventory-based observation under the supported grammar, not a hardware qualification claim.

Promotion requires all of the following:

1. An admitted Cisco XR identity with signature confidence and the existing XR7 version syntax.
2. A successful, same-session `show inventory all` observation attributed to `xr_inventory`, with no unconsumed output.
3. Exactly one eligible record whose description contains the whole word `chassis`, ignoring case.
4. A supported record name: ASCII case-insensitive exact `Chassis`, `Chassis <n>` or `Rack <n>`, using one ASCII space and a canonical decimal index from 0 through 4095.
5. A nonblank, type-checked product ID and valid row provenance.
6. No clear component term in the candidate name or description and no disagreement with an observed banner model.

The component refusal covers fan/fan tray, power supply, PSU, line card, route processor, module, transceiver, adapter, sensor and controller forms. Unknown valid names and component-like matches remain candidates. These are independently selected positive and negative forms; they do not assert that every real chassis uses these names or that every possible component is recognized.

| Result field or state | Meaning |
|---|---|
| `base_model` | A preserved, supported banner-model value; its presence is not a new derived conclusion. |
| `effective_model` | A separately labeled model only when the full derivation contract succeeds. |
| `basis: inventory` | The banner model was unobserved and a supported unique inventory record supplies the separate result. |
| `basis: corroborated` | Banner and inventory model strings match exactly. No alias or case normalization silently reconciles them. |
| `complete` | This declared refinement subset is supported by the accepted evidence. |
| `partial` | Inventory exists but ambiguity, incomplete parsing, unsupported record form, conflict or absence of a useful chassis model prevents promotion. |
| `blocked` | Required inventory is unavailable/invalid, or a malformed base-model value prevents refinement. A valid base model can remain while effective model is null. |
| `not_applicable` | Identity is outside this feature's admitted family/version/confidence boundary. |

The output retains dependency summaries, candidate count, omitted-candidate count, reasons and selected provenance. It displays at most **32 candidates** while examining the complete accepted input up to the **4096-row observation budget**. A late contradiction cannot hide beyond the display limit. Eligible malformed rows count against uniqueness; missing PID remains null. These limits and decisions are Atlas policy, not values copied from the reference product. [ID080-C35–C36; implementation and focused tests.]

## Provenance and saved explanations

A source reference binds the candidate to command key, attempt index, exact command, raw path, SHA-256, byte length, snapshot, address, device attempt and parsed row. Its inclusive line span is measured in the **decoded command body**, with an explicit line rule. XR inventory uses LF line framing through its wrapper; the span is not a raw-byte offset.

ObservationIndex checks command and parser attribution, including the same-session identity capture, final successful attempt and supported artifact namespace. It rejects stale facts behind a failed command. It does not reread raw files or cryptographically attest the device. Stored-byte integrity is checked separately by immutable artifact publication and manifest verification. Verification is relative to the saved unsigned manifest; it does not establish external authenticity. See [provenance.py](../atlas_collector/provenance.py), [evidence.py](../atlas_collector/evidence.py) and [explain.py](../atlas_collector/explain.py).

The current CLI can exercise the authored XR scenario and inspect the recorded decisions:

```bash
python -m atlas_collector demo --platform iosxr --output runs/xr-refinement-080
python -m atlas_collector verify --output runs/xr-refinement-080
python -m atlas_collector explain --output runs/xr-refinement-080
python -m atlas_collector inspect --output runs/xr-refinement-080 --port 8765
```

Use a new output directory for a changed package or scenario. The demo contains a deliberately unsupported device, so its expected outcome is partial with exit code 2; subsequent commands should be invoked separately. `explain` verifies saved artifacts and reports stored decisions without contacting devices or rerunning current parsers on historical captures. An older snapshot without derivations is reported as not recorded rather than receiving invented historical results. `inspect` serves the saved view at `http://127.0.0.1:8765`. These commands are defined in [cli.py](../atlas_collector/cli.py).

## Validation scope and remaining work

The focused identity implementation suite contains **32 passing tests** covering the positive path, model conflict, duplicate and missing PIDs, malformed rows, unknown names, component refusal, partial parsing, stale facts, incorrect capture attribution, source spans, candidate and row limits, admission guards and input immutability. It includes the independently found fan-tray transcript passed through the actual original Atlas XR parser before derivation. Run it without any device connection:

```bash
python -m unittest discover -s tests -p test_identity_refinement.py -v
```

Those tests establish the original Atlas contract for authored cases. They do not prove recovered-product equivalence, universal Cisco inventory semantics or hardware compatibility. Full integration and release verification are separate from this focused result. The [XR profile chapter](REA-IOS-XR.md) records the existing parser and platform boundaries; the [architecture](ARCHITECTURE.md) describes the collector's broader execution and evidence model.

The deeper reconstruction is the connected account of how a provisional identity becomes the input to family refinement, and a working original implementation that makes one supported refinement inspectable. Semantic unknowns, unselected modules, original package reconstruction, real-device qualification and broader vendor/session behavior remain explicit rather than being counted as completed work.
