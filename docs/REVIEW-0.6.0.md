# Independent review — Atlas Collection Engine 0.6.0

This review covers the bounded, opt-in IOS XE named-VRF IPv4 collection extension.
It examines the recovered command and caller contract, inventory admission,
command context, parser attribution, evidence provenance, continuation, restart,
and offline inspector behavior. All runtime inputs are independently authored
synthetic examples. No recovered vendor module was executed, and no production
device was contacted. The reviewer changed no package or public test file.

## Outcome

The review passes **191 distinct independent checks**: 74 parser adversaries,
59 planning/admission checks, 19 collection and evidence journeys, 24 offline
inspector checks, and 15 cross-platform path-model checks. The final 19-journey
replay was repeated after the Windows portability repair; it passed in
**4.461 seconds**, with the same package-file identity before and after. Repeated
runs are not counted as additional distinct checks.

The release owner's repaired full regression suite also passed **503 tests in
21.361 seconds, with zero skips**, including the optional SSH dependency and
isolated loopback SSH journeys. The reviewer checked the final result log. Those
tests do not qualify production equipment.

Four correctness issues were closed during the review:

1. **Blank-line handling bypassed the route safety guard.** In the archived 0.5.0
   parser, 4,097 spaces, a vertical tab, or a form feed before a supported route
   produced an accepted route with zero diagnostics. Raw-line admission now
   precedes stripping and blank handling for both default and named contexts.
   The uncertain line fences subsequent rows. Independent before/after evidence
   is retained.
2. **A named route command could omit its parser context.** The plan validator
   accepted a route parser paired with `show ip route vrf blue` and no explicit
   context. That combination could inherit the default parser namespace. A route
   parser without context now requires exactly `show ip route`; generated named
   specifications require a validated context and inventory source. The independent
   planning suite retained the failing case and passes after the repair.
3. **Returned-command attribution was incomplete.** Static review found that the
   initial mismatch guard covered named routes and inventory but left the default
   route path implicit. The final engine checks actual versus requested command
   at every execution stage. A mismatch preserves the actual raw bytes and command,
   records the requested command separately, rejects facts, and stops further
   execution on that session. Independent post-fix replays cover identity,
   preparation, inventory, default routes, and named routes.
4. **Windows path separators rejected valid inventory provenance.** After the
   first publication, the release owner found that the guard compared a native
   path string with a stored POSIX relative path. Windows converted the left
   side to backslashes, so valid named captures were rejected with
   `vrf_inventory_attempt_mismatch`. The repaired guard interprets the persisted
   source path as `PurePosixPath` and compares POSIX forms on both sides.
   Independent evaluation of the exact published predicate reproduced two
   failures for valid Windows drive/UNC cases. The same 15-case set now passes,
   including rejection of different lease, attempt, device, and snapshot parents.
   The final collection replay also passes on the repaired package identity.

The portability finding was not hidden by the earlier POSIX success. The first
published revision, `80d907b7ed87128e728b54c0ba0542c2f5479b0c`, and CI run
`48678178653` remain part of the evidence. Independent reading of all six retained
jobs confirms that all three Ubuntu jobs passed and all three Windows jobs failed.
Each Windows job ran 502 tests and reported five failures, ten errors, and one
intentional POSIX-only skip; Python 3.11 took 81.324 seconds, 3.12 took 94.129
seconds, and 3.13 took 79.295 seconds. The independent path-model check evaluates the exact
Atlas comparison with `PureWindowsPath` drive/UNC roots; it does not claim to run
Windows or its filesystem. Actual Windows CI is separate evidence. Earlier
review and receipt versions are retained as superseded records.

The corrected runtime matrix had not yet been run when this review was finalized.
The release's subsequent CI receipt records that result separately; the repaired
local suite and path-model checks do not stand in for a Windows runtime result.

One initial reviewer expectation used raw `Gi` spelling where the existing
normalization contract returns `GigabitEthernet`. The harness was corrected to
check canonical and raw fields separately; this was not an implementation defect.

## Recovered behavior and deliberate Atlas policy

The selected original named-command builder constructs the individual IOS/IOS XE
form `show ip route vrf <name>` when destination, protocol, and pipe additions are
absent. Its caller carries arguments with command outputs. The default route
mapping function passes those arguments into the IOS parser, which assigns
`args.vrfName` to route records. Next-hop VRF annotations are separate path data.
The original non-native helper deduplicates exact names and excludes the native
IOS/IOS XE empty-string value.

The original named loader declares additional fatal prerequisites, including
VRF inventory, per-VRF route summaries, and serial-number task data, and supports
other destination/protocol/BGP branches. Atlas implements its explicitly narrower
inventory-driven plan. It does not claim to reproduce that original scheduler.

The inspected recovered route parser and two selected neighboring parsers do
not establish a `Routing Table:` heading grammar. That negative finding is
limited to those selected files. The release's exact heading spelling is grounded
separately in primary Cisco IOS XE examples supplied and inspected by the release
owner. The strict heading admission rule is an Atlas defensive policy, not a
recovered runtime observation.

| Boundary | Reviewed contract |
|---|---|
| Opt-in | `collect_vrf_routes` defaults to false. `max_vrf_routes` defaults to 16 and accepts only integers 1..64. |
| Inventory admission | Only a successful, recognized response with zero parser diagnostics and no internal-record omissions can authorize expansion. Partial, unknown, denied, timed-out, or otherwise unavailable inventory blocks it. |
| Name admission | Preserve case. Permit only the bounded ASCII command-token grammar. Refuse wildcard/reserved `all`, shell/control characters, Unicode, overlength names, and ambiguous exact/casefold groups. |
| Budget | Accepted observations consume the budget in captured inventory order. The complete bounded candidate set is checked for collisions before budget selection. Omissions have explicit reasons. |
| Command identity | Named commands have opaque ordinal keys and exact frozen contexts. Device-provided names are not evidence path components. |
| Default compatibility | Default route facts retain their prior schema and namespace. A VRF literally named `default` remains a named table. An explicit disabled planning record is now present. |
| Parser authority | The planned command owns the namespace. Headerless named output has no observed-context confirmation. One exact, case-matching early heading may be retained as concordant output. |
| Context fencing | Conflicting, malformed, repeated, late, overlong, control-bearing, or otherwise unsupported context headings cannot recover a fenced response. Earlier supported observations remain partial evidence. |
| Other malformed data | Named, otherwise unclassified text fences later context. Recognized malformed legend, gateway, and subnet forms retain their specific diagnostic/partial behavior; they are not all unconditional context fences. Route/path errors keep bounded partial-observation behavior. |
| Failure continuation | A named command has one exact syntax. Unsupported, denied, and parser-unknown results remain visible and can be followed by the next independent name. Timeout, disconnect, truncation/limit, desynchronization, cancellation, or command mismatch stop unsafe session continuation. |
| Provenance | Named attempts and facts carry the precise successful inventory command, fallback index, raw path/hash, row/span, snapshot, address, and device attempt. Raw captures precede parsing. |
| Discovery | Only the existing qualified LLDP/CDP observation paths admit neighbors. Route next hops and VRF names, including an IPv4-looking name inside scope, create no connection targets. |

The command cap applies to each accepted device attempt. Retries can collect a
name again under a new attempt identity; the total configured bound across device
attempts is `max_attempts × max_vrf_routes` named command executions. The plan
covers the accepted inventory response and does not establish exhaustive device
inventory, forwarding state, or packet reachability.

## Independent source identity

The reviewer compared **29 extracted copies representing 23 distinct logical
path/SHA-256 identities** across original archive members, archived source-index
declarations, local inert text, and **five exhausted retained REA asset views**.
Every comparison passed. These totals include reused 0.5.0 evidence and seven
staged copies for this release; they are not 29 newly analyzed files.

Archive SHA-256 is
`ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`.
The 16,913-record source index has SHA-256
`175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`.
REA is version 6.10.1; its entry SHA-256 is
`029dbe9918c9af46f724915f255c94712b53afb8707a829fea35527a4d6a5576`.

| Fresh 0.6.0 producer | Inventoried files | Syntax-selected files | Coverage qualification |
|---|---:|---:|---|
| Dependency loader gap | 5 | 1 | Selected syntax complete; four files unexamined in this run; application/semantic coverage partial; 204 semantic unknowns |
| Neighboring route-header investigation | 2 | 2 | Selected syntax and application coverage complete within the selected two-file tree; zero parse failures; overall semantic coverage unknown; 228 semantic unknowns |

Existing command, caller, parser, helper, and native-VRF evidence was reused by
exact retained identity. The reviewer projected retained views and did not repeat
the producer analyses. Exhausting an asset view establishes the selected identity
denominator, not complete semantic understanding. Unknown counts are per run and
are not unique runtime defect counts. Carrier/source-map digests remain archive
declarations and were not independently re-derived from original executable/map
bytes. Byte agreement does not prove runtime equivalence or live qualification.

## End-to-end and inspector evidence

The authored combined replay deliberately includes case-colliding and unsafe
inventory names, a name that looks like an allowed address, the literal name
`default`, and a budget omission. It selects three individual named commands and
retains five explicit omissions. The default table and three named tables all
contain the same prefix without merging. A foreign heading later in one named
response fences the later rows while preserving the earlier supported route.

The replay checks the successful second VRF inventory attempt rather than the
unsupported first attempt, byte-for-byte raw persistence and SHA-256, immutable
command metadata, row/source spans, and namespace bindings at command, fact,
and row layers. It verifies manifest integrity and a partial aggregate outcome.
Unchanged completed work opens no further session. A changed command-budget
configuration refuses resume before output changes. Retry evidence remains in
separate attempt paths, and a stale lease cannot replace the accepted newer
namespace. The existing implementation identity checks remain active during all
independent collection journeys.

The inspector review executes the extracted new application display helpers in
Node and exercises Python report compaction and HTML generation. It verifies
separate named tables, literal-default labeling, envelope/row context mismatch
handling, exact inventory fallback links, per-path values, preview limits, and
escaped inventory strings. Both the planning fact and command planning copy are
bounded with explicit per-list omissions. Compaction leaves complete evidence
unchanged. These are offline functional/static checks, not a visual browser or
accessibility audit.

## Final identity and limitations

Final package-file identity is
`aa72e680fa54f61983f57aee00761c291cf5e421ba7b845ef9d4c9e9e62cb594`.
Final route-parser SHA-256 is
`afeca80ce899b7937b559cd8bf0f37103cc84f5690d7a43642dcf1d0f396143e`.
Final evidence-module SHA-256 is
`427815aa3d1c1d2f9a403b76fa067f0354d2ec149237c5889ea370df57ddfa48`.
The parser/planner adversaries ran before a final route docstring clarification;
the release owner recorded executable-AST equality excluding docstrings, and the
independent 19-journey replay passed again after that clarification and after the
separate executable portability repair. No executable behavior was changed by
the docstring clarification.

No unresolved correctness blocker remains within this reviewed subset. Live IOS
XE hardware qualification, all platform/output variants, named IPv6 routes,
original scheduler equivalence, complete device inventory, FIB/path computation,
and full proprietary-product parity remain outside the demonstrated scope.
