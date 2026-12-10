# Independent review and repaired findings — 0.3.0

Reviewed 2026-12-10. Source reconstruction, session-preparation implementation and inventory implementation were assigned separate roles. Cross-review and root integration produced concrete corrections before publication.

| Finding | Why it matters | Repair and evidence |
|---|---|---|
| Plain inventory command depended on an unexamined pipe helper | The dispatcher alone did not prove the actual suffix when piping is disabled. | Recovered and hashed the exact helper; expanded the static REA input from three to four files. The false flag returns an empty suffix. See `SRC-INV04`. |
| Preparation allowlist lookup could equate an absent key with a null command | Malformed internal specifications were not rejected at the promised preflight boundary. | Require string key/command values and explicit allowlist membership. Tests include unknown, null, list and injection inputs. The shipped terminal did not permit string-command injection through this edge. |
| Empty replay body fragment was exposed as stream EOF | A valid framed setup response could be misclassified as disconnected. | Ignore empty synthetic body fragments while retaining their delay; only explicit EOF/close ends the channel. Three transport regressions cover empty success, intervening empty chunks and actual EOF. |
| Repeated unquoted header labels and labels absorbed into serial text were accepted | Ambiguous fields could become apparently clean inventory facts. | Reject unquoted structural-label ambiguity. Quoted header literals and opaque multiword serials remain supported. Independent post-fix reproductions pass. |
| Conflicting known PID/VID observations for the same full name and serial lacked diagnostics | A clean command result could conceal conflicting component observations. | Retain both observations and record a partial parse. Explicit unknown values do not establish a conflict. |
| Native parser false-empty guard and subinterface deduplication were unsuitable for the new contract | Unrecognized data could look empty; different component names could be collapsed. | Independent strict framing, unknown-result classification, full names and separate observations. Deliberate differences are documented, not presented as exact parity. |

## Verified invariants

- Positive qualified identity precedes preparation. Both plans validate before sending session settings.
- The only added setting command is exactly `terminal length 0`; the observation show-command gate remains unchanged.
- Framing success and preparation acceptance remain distinct. Nonempty framed output is unconfirmed setup.
- Unsupported or denied setup can continue through bounded paging with a partial outcome. Unsafe session results stop observations.
- Raw evidence is persisted before setup interpretation or inventory parsing. Source-continuity checks, stale-worker fencing and cancellation still prevent accepted false success.
- Inventory unknowns do not erase complete named components. Incomplete siblings cannot donate fields. Inventory does not replace device identity.
- The demo retains dual LLDP/CDP origins, cycle suppression and an explicit unsupported device.

## Executed evidence

The preparation owner ran 12 focused tests. The inventory owner ran 32 focused tests. A separate critic ran 12 targeted post-fix reproductions; all passed. Root then ran the complete SSH-enabled suite: 253 tests, 10.669 seconds, no failures, errors or skips on Linux/Python 3.12.16. The generated demo has two complete devices, one deliberately unsupported device, and 43 manifest-verified files. Exact hosted results are in [VALIDATION-0.3.0.md](VALIDATION-0.3.0.md).

No concrete blocking issue remains in this reviewed scope. This statement does not establish full code coverage, exhaustive source equivalence, hardware compatibility, production-scale behavior, or interactive browser qualification. New platform and output-form support still requires evidence and validation.
