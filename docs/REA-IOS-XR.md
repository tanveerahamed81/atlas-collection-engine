# IOS XR collection reconstruction — 0.7.0

## Implemented result

Atlas now has a separate **IOS XR 7.x collection profile with four observations**: LLDP, CDP, interfaces and hardware inventory. Identity adds a fifth distinct `show` command. The profile runs through the existing scope gate, durable queue, trusted SSH/replay transport, terminal framing, evidence store and offline inspector.

This is an original bounded implementation. The evidence supports specific source observations and synthetic/emulator behavior. It does not establish full proprietary-engine parity, every XR output variant, or hardware qualification. IOS XE keeps its existing profile and parsers.

## Exact command contract

| Stage | Literal | Parser or acknowledgement | Evidence |
|---|---|---|---|
| Identity | `show version` | Positive XR family signature; Atlas 7.x admission policy | SRC-XRPROF01–03, 11 |
| Session paging | `terminal length 0` | Exactly one supported timestamp, with otherwise blank lines | SRC-XRPROF07–08 |
| LLDP | `show lldp neighbors detail` | `xr_lldp` | SRC-XRPROF10; SRC-XRN01, 03–04 |
| CDP | `show cdp neighbors detail` | `xr_cdp` | SRC-XRPROF09; SRC-XRN02, 05–06 |
| Interfaces | **`show interface`** | `xr_interfaces` | SRC-XRIF01–04 |
| Hardware inventory | **`show inventory all`** | `xr_inventory` | SRC-XRPROF04–06 |

The recovered inventory dispatcher declares `admin show inventory all` before `show inventory all`. Atlas chooses only the latter. This is a deliberate narrower policy that preserves the existing show-only observation gate. It does not claim that serials have the same Cisco Coverage Checker normalization as the administrative alternative.

The source interface dispatcher selects singular `show interface` for XR and plural `show interfaces` for IOS/IOS XE. Neighbor command names can be identical across families while their record structures differ. Consequently, each XR parser identifier is bound to its exact literal tuple before execution. A mismatched requested/returned command retains raw evidence, admits no parsed facts and invalidates further collection on that session.

## REA work actually performed

The three fresh producers used **REA 6.10.1**, operation `analyze_javascript_application`, with explicit selected paths and summary delivery. Complete parent Evidence bundles were retained separately. Follow-up views reused those parents; no vendor module or bootstrap was executed.

| Investigation | Selected source files | Bytes read | AST nodes visited | Syntax failures | Semantic unknowns |
|---|---:|---:|---:|---:|---:|
| Identity, dispatch, paging and inventory | 11 | 21,144 | 2,659 | 0 | 912 |
| XR LLDP/CDP parsers, helpers and validators | 6 | 14,247 | 1,698 | 0 | 711 |
| XR interface caller, boundary, fields and validator | 4 | 18,445 | 2,324 | 0 | 920 |

All **21 selected source files** parsed completely within their staged trees. The application coverage flag describes those selected trees only. Semantic coverage remains `unknown`; the counts above describe unresolved static relationships in each parent and must not be described as a resolved appliance graph.

The profile pass retained two module pages covering all 106 available module entries, five exact asset-item views, and an exhausted 29-row facts view for the inventory/paging paths. The neighbor pass retained six reference pages and six actual source-module item views. The interface pass retained four reference pages and six source-item views; two helper items reused the existing v0.5 parent. The reused helper analysis was not rerun merely to generate a new receipt.

The selected sources were compared against the original archive member bytes and the recovered source index. Exact path, size and SHA-256 identities, tool identity, parent/view IDs, selected coverage, independent policy and limitations are in:

- [Profile receipt](rea-0.7.0-profile-receipt.json)
- [Neighbor receipt](rea-0.7.0-neighbors-receipt.json)
- [Interface receipt](rea-0.7.0-interfaces-receipt.json)

The original executable carrier and source-map bytes were absent from the supplied recovery. Their index-declared hashes are historical provenance declarations, not independently verified carrier bytes. Full retained graphs and selected recovered sources stay outside the public repository. Public receipts contain metadata and original findings.

## Observed behavior versus Atlas policy

| Area | Source or primary-format observation | Independent implementation decision |
|---|---|---|
| Identity | Explicit XR family/version branches exist. | Admit a narrow 7.x version grammar; refuse conflicting same-family release banners in either order. Repeated identical banners do not create another identity. |
| Paging | XR uses a timestamp response branch. | Require one fully matched line, bounded text and valid numeric ranges; a timestamp mixed with a message or repeated timestamp is unconfirmed. |
| Inventory | XR dispatches to shared component framing and has a non-admin alternative. | Use only the non-admin literal; strip at most one leading timestamp from the parser view while keeping its original line and raw evidence. |
| LLDP | XR has local/chassis/remote-port fields and description handling. The validator requires a capabilities array and permits an empty array. | Require the three core identity/port fields. Initialize capabilities to an empty observed-field list when absent, without claiming a device has no capabilities. Prevent state from carrying across records. |
| CDP | XR uses separate local-interface and outgoing-port labels. | Preserve XR spelling; join only the explicitly supported type/space/path form. Do not apply IOS XE aliases. |
| Address sections | Cisco examples ground LLDP management and CDP entry headings with IPv4/IPv6 labels. | Only those section roles can supply candidates. Description text and unscoped addresses have no discovery authority. |
| Interface values | XR source supports explicit state, descriptions, MACs, MTU/bandwidth and selected numeric observations. | Full-line matching, unsigned 64-bit bounds, atomic numeric groups, conflict removal/locking and explicit row completeness. |
| Drop units | The recovered caller has a packet-unit expectation outside selected XE cases. | Keep XR input/output drop units unknown as conservative policy; the implementation does not reproduce the complete original normalization pipeline. |
| Routing | XR route selection is distinct from the current IOS XE command contract. | Generate no XR route commands. A named-VRF opt-in produces a visible platform-unsupported plan. |

The original LLDP reset and emission behavior exposed useful adversarial cases: an earlier remote port must never complete a later neighbor, and a delimiter followed by EOF must not duplicate a row. Atlas uses explicit independent record state rather than reproducing those implementation details.

## Timestamp and line attribution

One supported header has weekday, month, day, hour, minute, second, three millisecond digits and a bounded uppercase timezone label. Month/day and clock ranges are checked. There is no year, and the label is not sufficient to establish a timezone offset. The object therefore records `clock_verified: false`; it is never converted into a trusted snapshot timestamp.

For inventory, replacing the accepted leading header with a blank parser-view line preserves every component's original source-line span. The raw capture remains unchanged. A repeated or late timestamp is not removed. Controls, oversized lines and unusual line separators reach a visible barrier before shared whitespace handling.

An unconfirmed paging response keeps bounded pager continuation and a partial device outcome. Timeout, disconnection, cancellation, output/page limits, desynchronization or command-attribution failure retain the existing unsafe-session stop behavior. Successful paging setup never removes terminal limits.

## Neighbor and interface ownership

An LLDP record requires local interface, chassis ID and remote port ID. A CDP record requires device ID, local interface and remote port ID. Every accepted row keeps its command, original lines, inclusive source span and field provenance. Each admitted address also keeps its address-section provenance. These are advertisement observations; they do not establish physical adjacency, reachability or device identity.

Description handling takes priority over field-looking text. Malformed raw lines and exhausted description budgets preserve quarantine until a supported terminator. Repeated required fields or address sections invalidate a record. Missing fields, malformed sibling boundaries, repeated delimiters and EOF cannot borrow prior state. Zero-only, blank, disabled and unknown neighbor output does not become a verified empty result in this slice.

The XR interface parser requires a valid unindented header to establish ownership. Unknown boundaries detach subsequent fields until another valid header. Names and case stay as observed. Explicit administrative shutdown can set `admin_state: down`; an operationally up interface does not imply administrative-up state. Missing counters remain absent. Conflicting values are removed and locked so a later repeat cannot select a convenient winner. Duplicate names remain separate, flagged observations.

The interface and neighbor parsers have explicit text, line, record, field, numeric, retention and diagnostic budgets. Inventory has an independent bounded admission layer and at most 4,096 returned rows. Exhausted limits and partial parsing remain visible. The implementation does not infer utilization, counter deltas, media capability, SFP health, redundancy, VLAN membership or a complete network graph.

## Route isolation and resume

The XR profile has no VRF inventory observation. Its `vrf_route_plan` therefore depends on identity only and records `platform: iosxr` and `platform_supported: false`. With the global option disabled, it records a disabled plan. With `collect_vrf_routes: true`, it records `blocked / platform_not_supported`, issues zero route commands and makes the device partial while supported observations continue. An XR response can never enter the IOS XE named-route planner by masquerading as inventory.

The CLI binds `--platform iosxe` or `--platform iosxr` to a distinct synthetic replay mode. Package-file identity and configuration checks remain active. A completed identical snapshot resumes without opening a session; another scenario or changed implementation requires another output directory.

## Primary CLI-format references

Recovered source establishes the implementation branches. The following primary examples ground specific printed labels; they do not prove universal release compatibility:

- [Cisco NCS 1002, IOS XR 7.2.1 — LLDP controller example](https://www.cisco.com/c/en/us/td/docs/optical/ncs1000/ncs1002-configuration-guide-721/m-configure-controllers_new.html): XR local-interface and management-address section labels.
- [Cisco NCS 5500, IOS XR 7.11.x — CDP configuration](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/sysman/711x/configuration/guide/b-system-management-cg-ncs5500-711x/configuring-cdp.html): entry-address labels and separate type/space/path interface fields. Its example advertises an older peer release; it is a format reference, not a hardware qualification record.
- [Cisco NCS 1014, IOS XR 7.11.x — inventory checks](https://www.cisco.com/c/en/us/td/docs/optical/ncs1014/configuration/guide/b-ncs1014-system-setup-guide-711x/m_perform_preliminary_checks_ncs-1014.html): inventory alternatives and timestamp/component framing.

Public replay fixtures use original names, documentation address ranges and synthetic serials. No customer or vendor example capture is presented as a test performed by Atlas.

## Verification and remaining scope

[Validation](VALIDATION-0.7.0.md) records the executed local and hosted matrix results. [Independent review](REVIEW-0.7.0.md) records concrete defects, repaired counterexamples and limitations. The new integration suite exercises a real trusted SSH connection to an ephemeral loopback emulator, mixed XE/XR selection, cycle suppression, timestamp acceptance/rejection, denied/unsupported observations, raw-byte attribution, unsafe-session stopping and resume identity.

Hardware qualification remains the next gate. XR ARP, MAC, route/VRF, VLAN and switchport features need their own source, output and context contracts before implementation. No broad vendor coverage or complete proprietary-engine equivalence follows from this release.
