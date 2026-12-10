> Initial 0.1.0 evidence pass. The current release adds the [interface and CDP contracts](REA-INTERFACES-CDP.md) and [0.2.0 validation](VALIDATION-0.2.0.md).

# Collection engine behavior contract from REA

## Evidence boundary

The supplied `IPFabric-Pipeline-Reconstruction.html` has SHA-256 `ac6b89d1050598d6bf12defaf3c7389d5eb3e6aeabdbd408a1d2373ac2b42c26`. It contains retained source excerpts with logical paths, file digests, line ranges, and source-map carrier metadata. The supplied masterclass ZIP has SHA-256 `83741bdfdc50f78937aab3719181208efc22c808c77b09bb88ff0d34b3ea0685`; it contains teaching media and text, not collector source.

This pass extracted a ledger of 55 report claims. For 43 claims, at least one retained full source file in the existing project audit workspace has exactly the same SHA-256 as the report. A matching hash establishes source identity within this project evidence; it does not independently authenticate a vendor release. Additional download-command, IOS XE parser, and pagination-source descendants have recorded source-map provenance matching the same worker carrier. The original worker carrier is no longer present at the previous extraction path, so its entire bundle was not rehashed in this pass.

The report names the carrier `ipf-discovery_8.2.0+329_amd64`. Do not relabel these retained observations as a fresh audit of IP Fabric 8.2.6. The product version the user previously named and a package build identifier are separate facts.

Three new REA 6.10.1 static runs parsed 15 selected JavaScript/TypeScript files (121,279 bytes), with zero syntax parse failures. Full application and semantic coverage remain partial. No target source was executed; no device was contacted. REA Evidence IDs and file hashes are in `rea-run-receipts.json`. Full records remain private because they can contain recovered proprietary source. The independent implementation may use the behavioral contracts and independently written code, but must not copy these recovered bodies into the new repository.

## Functional contracts

| Area | Observed behavior | Evidence | Independent implementation rule |
|---|---|---|---|
| Scope | Generated tasks receive included/excluded status; scheduler checks scope again before publication. | C04, C06 | Require explicit include scope; exclusions win; enforce on enqueue and immediately before opening transport. |
| Queue | Scheduler limits a round, avoids IPs already running, and selects one task per IP. Its initial limit precedes subnet interleaving. | C05, C06 | Bounded queue and worker concurrency; durable atomic claims and deterministic selection are deliberate improvements. Do not claim inherited global fairness or exactly-once behavior. |
| Credentials | Credential iterator requires each result before another attempt. Authentication failures may advance credentials, connection errors may advance protocol, and post-login failures stop. | C08 | Distinguish authentication, trust, connection, and command errors. Never retry every credential after a command failure. A first version may intentionally support one credential reference per target. |
| Fingerprinting | OS discovery tries ordered descriptors and stops at the first parsed identity. Connection loss and command timeout stop probing. The first downloader really sends `show version`. | C16; retained `_downloadCmd/showVersion/index.js` | Unknown address -> SSH -> supported bootstrap probe -> positive identity -> profile. Unidentified/ambiguous stays explicit; do not guess a platform from hostname or prompt. |
| IOS XE identity | The family parser requires a Cisco IOS XE marker and interprets software version/model data. | retained `_osVersions/showVersion/cisco/ios-xe/parse.js` | Use independent, strict positive markers and retain observed text/version. Model absence remains unknown. Synthetic fixtures are labeled synthetic. |
| Initialization | Ordered session operations include monitor handling, enable mode, pagination, context switch, pipe capability, width, and version enrichment. | C17 | Keep session preparation explicit and platform-scoped; do not add unverified enable/configuration sequences. Session terminal settings are distinct from persistent device configuration. |
| Sequential execution | Device initialization and collection tasks run serially; CLI dependencies run serially. API concurrency is explicitly opt-in. | C18, C19 | One command at a time on an interactive channel. Validate missing dependencies/cycles before any execution. |
| Shared dependencies | Dependency descriptors include key, callable, fatal flag and default; a cache avoids redundant work. | C19, C20 | Share results by snapshot/device/context/feature identity. Keep failure explicit, never equate a failed collection with an empty table. |
| Fallback | Command arrays run in order until success. A transport timeout disconnects; command timeout propagates. | C12 | Fall back only on an explicit unsupported-command result in the first independent version; do not fall back after timeout, cancellation, truncation, or lost session. This is intentionally stricter than the inspected source. |
| Framing | Output processing recognizes prompt and paging states, replies to pagination, strips echo/final prompt and cleans control characters. | C13, C14 | Preserve received bytes separately from normalized text. Use an incremental decoder across chunks. Require prompt stabilization and bounded time/output/paging. |
| Raw evidence | The inspected original accumulates `Buffer.toString()` text; it is not lossless wire-byte capture. | C13, C15 | Byte-preserving channel capture is an independent improvement. Label it application channel bytes, not encrypted packet capture. |
| Recursion | Expansion filters sources and excludes own addresses; xDP candidates have network-device and OUI conditions. | C30, C31 | Neighbor management addresses are candidates, not trusted device identities. Apply allowed scope, depth/device limits, deduplication, provenance and explicit source policy. Do not scan every ARP entry. |
| Retry ownership | Attempt counts affect redelivery decisions, but absent attempt values take an equal/uncomparable branch. | C32 | Require a monotonically increasing attempt/fence token and compare it at result publication. Immutable attempt output must not replace another attempt. |
| Completion | Original local barrier closes new sends and waits for in-flight settlement, including rejected sends. A barrier failure is not retried by that instance. | C38 | Collection complete, all commands succeeded, artifact durable, and downstream ingestion complete are separate conditions. Publish a final manifest only after durable local output; expose partial/error explicitly. |
| API extension | Separate HTTP clients, retry categories, rate limiter and session refresh exist. | C24-C27, C48-C55 | Provide an explicit adapter boundary and read-only method policy; do not claim vendor API coverage until exact contracts and fixtures are available. |

## Evidence-backed initial Cisco IOS XE commands

| Purpose | Exact retained definition | Evidence and qualification |
|---|---|---|
| Bootstrap identification | `show version` | Download-command literal, lines 157-163. It is sent before the family is known and supplies multiple supported pager patterns. |
| Disable session pagination | `terminal length 0` | Cisco pagination dispatcher, lines 3-15; includes IOS, IOS XE, IOS XR and NX-OS. The task-level support predicate excludes some other Cisco families. |
| ARP | `show ip arp ${getPipeForCmd(ver, !!isPipeEnabled)}` | CMD02/C47; optional helper returns empty or ` | e #^$`. Original builder leaves a trailing space without pipe; the independent profile may normalize its own command. |
| MAC fallback | `show mac-address${getPipeForCmd(ver, !!isPipeEnabled)}`, then `show mac address-table${getPipeForCmd(ver, !!isPipeEnabled)}` | CMD07/C12, ordered fallback. |
| LLDP | `show lldp neighbors detail${getPipeForCmd(ver, !!isPipeEnabled)}` | CMD10/C47. Do not treat every IPv4-looking token as a management address. |

This is four observation features plus one session setting; it is not five independent network-table collectors. No claim is made that these commands ran against real hardware in this implementation pass. Full platform and version qualification remains open.

## Required adversarial checks

1. Scope: IPv4/IPv6 include, exclude precedence, neighbor out of scope, canonical address deduplication.
2. Ownership: two claimants, expired lease, stale worker result, restart and bounded attempt count.
3. Identity: valid IOS XE marker/version, unknown banner, mixed conflicting family markers, truncated version output.
4. Dependency planning: cycles, missing dependency, shared dependency runs once, failed required dependency blocks consumer.
5. Fallback: unsupported first command succeeds on second; timeout/cancel/byte limit never tries another.
6. Stream framing: UTF-8 split across chunks, ANSI/backspace, split paging token, echoed/no-echo command, prompt-like data followed by more output.
7. Resource limits: per-command deadline, per-device deadline, byte ceiling, page ceiling, cancellation closes the channel.
8. Evidence: exact bytes/hash/length, unique attempt identity, atomic manifest, error with partial capture, tamper detection.
9. Recursion: duplicate LLDP addresses, self address, depth limit, device budget, no implicit ARP sweep, management address provenance.
10. Publication: partial failure remains partial; final manifest references only durable captures; cancelled/unfinished work cannot become success.
11. Secrets/trust: known-host verification, no passwords in tracebacks/manifests/config examples, no recovered source or customer material in git.
12. User inspection: status names and badges match actual run; selected device/command exposes capture, result reason and origin; synthetic replay label is always visible.

## Remaining unknowns

- Complete vendor/platform/version support and exact behavior of unselected commands.
- Live SSH prompt, paging and privilege behavior across actual devices.
- Runtime concurrency, original queue locking, original timeout behavior, and production scale.
- Exact command transcripts from an IP Fabric run tied to the user's current appliance/snapshot.
- Semantic equivalence between this independent implementation and proprietary collectors.
- API vendor payloads, controller families, Telnet and full context/credential selection parity.

## Independent queue review of the new implementation

A separate review ran executable tests against the new `atlas_collector/state.py` (no vendor code executed). Six checks passed: 60 unique claims across six separate database connections; stale lease rejection after replacement; expired lease rejection before replacement; cancellation fencing; atomic result/neighbor queue publication with scope/device budgets; and configuration identity checks after reopen.

A seventh case identified a policy gap: if a candidate is first recorded at depth 3 and later found at depth 1, the original queue implementation retains depth 3. It can reject descendants that are within the shorter discovered path. This must either be repaired or documented as a first-discovered-path traversal policy; it is not evidence of complete shortest-path exploration. See the retained review results for the exact reproduction. The first concurrency test invocation contained a reviewer test-harness name-shadowing error; that harness was corrected, and the concurrency check then passed. This was not an implementation failure.

### Review closure

The independent regression suite in `tests/test_core_adversarial.py` now contains 50 executable tests and passes in full. The minimum-depth gap was repaired and rechecked for queued tasks, in-flight completion, re-expansion of completed observations, and cycles. Further review exposed and verified repairs for malformed configuration error handling, malformed release strings, unknown-versus-empty parser cases, declared row-count inconsistencies, a POSIX no-clobber fallback race, and prompt handling of an unexpected worker failure. The suite uses synthetic data and runs only original implementation code. These tests qualify the tested slice; they do not establish live device or full product parity.
