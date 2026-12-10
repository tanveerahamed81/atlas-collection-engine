> Historical 0.1.0 record. See [VALIDATION-0.2.0.md](VALIDATION-0.2.0.md) for the current release.

# Validation record — 10 December 2026

## Executed build

The implementation was tested on Linux with Python **3.12.16**. Optional SSH tests used AsyncSSH **2.24.2**, cryptography **51.0.1**, cffi **2.1.1**, pycparser **3.12**, and typing_extensions **4.16.0**. The exact optional dependency set is recorded in the repository.

**118 tests passed, zero failures, zero errors, no skips in the full local SSH-enabled run.** The final code and tests also passed the complete hosted matrix below. Timing is descriptive, not a performance benchmark.

| Suite | Tests | What it establishes |
|---|---:|---|
| Terminal framing and cleanup | 26 | Fragmented UTF-8/control sequences, exact prompt plus quiet interval, split paging, byte/page/time bounds, cancellation races, cleanup, invalidation and partial bytes |
| Transport | 10 | Explicit trust/credentials/configuration, literal IP addresses, no ambient SSH redirection, localhost SSH behavior |
| Independent core adversarial review | 50 | Scope, claims, leases, fences, retries, depth relaxation, parsers, DAG, immutable evidence, failure reporting and restart boundaries |
| Engine integration | 12 | Public Collector journey across replay and localhost SSH, recursion, fallbacks, denied/timeouts, cancelled attempts, manifest and inspector |
| Inspector | 15 | HTML/JSON escaping, no external dependencies, bounded display, epoch units, raw-data availability and atomic HTML replacement |
| Delivery and CLI | 5 | Actual CLI demo/verify, explicit live gate, authoritative artifact identity, per-device deadline and frozen-manifest validation |

Nine tests use a local SSH emulator or a refused localhost socket; no production or customer device is involved. Other tests use synthetic sessions or local files. The concurrency test claims 60 unique targets across six independent SQLite connections.

### Reproduction

```bash
python -m pip install -e '.[ssh]'
python -m unittest discover -s tests -v
python tools/check_repository.py
```

The core and replay tests do not need AsyncSSH. Without it, SSH-specific tests skip explicitly. The reported local 118-test result used the optional dependency and did not skip them.

## Executed GitHub Actions matrix

[Run 48577291452](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48577291452) completed successfully for code/test commit `e77ac75fcb6414c3fb24d100e8518223debe8c13` on 10 December 2026. Results below were read from the completed jobs and their actual logs.

| Platform | Python | Passed | Skipped | Test duration | Release guard |
|---|---|---:|---:|---:|---|
| Ubuntu | 3.11 | 118 | 0 | 7.502 s | Passed |
| Ubuntu | 3.12 | 118 | 0 | 7.706 s | Passed |
| Ubuntu | 3.13 | 118 | 0 | 8.021 s | Passed |
| Windows | 3.11 | 117 | 1 | 21.755 s | Passed |
| Windows | 3.12 | 117 | 1 | 25.948 s | Passed |
| Windows | 3.13 | 117 | 1 | 25.290 s | Passed |

Every job discovered 118 tests and recorded zero failures or errors. Windows deliberately skips `test_no_overwrite_race_in_non_link_atomic_fallback`, which models POSIX replacement semantics. All SSH tests ran on both platforms. The structured result is retained in [validation-results.json](validation-results.json). Documentation-only updates after the recorded commit do not change the tested collector or tests.

Earlier hosted runs exposed test timing assumptions and a genuine Python 3.11 cancellation race. The fixes retained exact outcome, retry, raw-byte, and no-later-command assertions. Normal orchestration tests now use the production 60-second lease; fake-clock expiry tests remain separate. The device-deadline test uses a 2-second device limit, with later 10-second idle and 20-second command limits and a 5-second overall bound. JavaScript correctness tests allow 30 seconds for Node startup on hosted Windows.

The runtime now uses `asyncio.timeout()` for device, terminal, SSH setup, and cleanup boundaries. This avoids the Python 3.11 `wait_for()` completed-child cancellation race documented in [CPython issue 86296](https://github.com/python/cpython/issues/86296). Four new deterministic regressions cover cancellation coinciding with banner/command reads and cancellation during process/connection cleanup. Partial command bytes are retained, and external cancellation during initial prompt acquisition or cleanup propagates.

## Public demo result

The retained release demo reports:

| State | Devices |
|---|---:|
| Complete | 2 |
| Unsupported | 1 |
| Partial device | 0 |
| Failed | 0 |
| Cancelled | 0 |
| Queued or leased at completion | 0 |

The overall snapshot is **partial**, because one device is deliberately unsupported. The command exits 2 as documented. The recursive return edge is recorded as a duplicate and does not open another session.

The release demo manifest verifies **26 files**, including the report and individual raw/metadata/device artifacts. Its integrity command returns `ok: true`. The saved HTML is produced from that actual engine report.

The project also built a Python wheel successfully. A separate installation of that wheel, outside the source directory and without third-party dependencies, completed the demo, generated the inspector and verified its evidence.

The operator `plan` command was exercised with the example configuration and returned `connections_opened: 0`.

## Defects found and repaired

The independent reviews changed the implementation. They were not just approvals of the author's tests.

| Finding | Repair and regression |
|---|---|
| A shorter rediscovered path could retain a longer depth | Minimum known depth is stored. In-flight completion uses authoritative depth. Completed accepted observations re-expand after a depth improvement. Cycles terminate. |
| Decorative MAC separators became an empty successful table | A separator alone is not a recognized table. |
| Positive MAC/LLDP row counts vanished into empty results | Declared count mismatches produce explicit incomplete/unknown parse outcomes. |
| An LLDP management fragment became an empty success | A partial neighbor lacks required local/remote port evidence and remains incomplete. |
| Multiple interfaces in one MAC entry lost later ports | The complete comma-separated interface field is retained and normalized. |
| Malformed configuration leaked raw type failures | Shapes, bounds, network policies and field names are validated before live work. |
| Invalid version text could qualify a profile | Explicit version syntax and a conservative IOS XE 16/17 gate are enforced. |
| POSIX rename fallback could replace an immutable file | Unsupported exclusive-link semantics fail closed on POSIX. Windows uses its no-clobber rename behavior. |
| Result dictionaries could override artifact identity | Snapshot/address/attempt/token fields are authoritative and placed after supplied result fields. |
| A completed run could reseal modified report/metadata | Existing frozen manifests are verified before any resumed work or resealing. |
| A worker exception could leave a lease waiting unnecessarily | Local/internal failures are recorded promptly with bounded, safe reason strings. |
| SSH configuration could redirect a scoped target | Ambient SSH config, agent and automatic key discovery are disabled explicitly. |
| UI interpreted epoch seconds as milliseconds | Timestamp helpers now preserve the queue's seconds unit. |
| Omitted raw data looked like a valid empty capture | Omitted payloads are labeled; raw download is unavailable for those records. |
| Base64 expansion could exceed the HTML budget | The report accounts for encoded bytes and the viewer applies explicit display limits. |
| Python 3.11 could lose cancellation when a waited operation completed concurrently | Production waits use same-task timeout contexts. Four deterministic read/cleanup regressions run on all three Python versions. |
| Cleanup could swallow an external cancellation | Cleanup propagates cancellation and closes the captured SSH connection in `finally`. |
| Functional tests assumed very short host scheduling and disk-write delays | Test budgets now isolate the intended contract; exact classifications, retry counts, partial bytes, and dedicated fake-clock expiry checks are retained. |

## REA execution, not equivalence proof

Three new REA 6.10.1 static analyses inspected 15 selected JS/TS files, reading 121,279 bytes of selected source text with zero syntax parse failures. Selected source identities were checked against the supplied project report. Full records are kept outside the implementation repository because they can contain recovered vendor source.

See [rea-run-receipts.json](rea-run-receipts.json), [source-id-map.json](source-id-map.json), and [REA-BEHAVIOR-CONTRACT.md](REA-BEHAVIOR-CONTRACT.md) for identities, scope, source anchors, and unknowns.

## Practical limits

- **No hardware qualification yet.** A real IOS XE lab still needs command, version, pager, privilege, noisy-output and multi-VRF coverage. Synthetic fixtures are not customer captures.
- **Windows qualification is limited to the hosted Python test matrix.** All three Windows jobs passed. A packaged executable, installer, desktop launcher interaction, and crash durability across arbitrary Windows filesystems remain unqualified.
- **No full interactive-browser rendering claim.** Generated JavaScript syntax and DOM-safety/helper behavior were checked. The cloud browser could not reach the build host's loopback inspector. User-side visual/interaction validation remains open.
- **No full vendor parity.** IOS XR/NX-OS/IOS recognition is not collection support. APIs, context escalation, credential rotation, Telnet and original parser breadth remain absent.
- **No production scale benchmark.** The local queue tests establish specific ownership/budget cases, not distributed throughput or multi-process application support. Use one collector process per output directory.
- **CLI framing is heuristic.** A device output line that exactly impersonates the learned prompt and pauses beyond the quiet interval can remain ambiguous. This is not a protocol-level message boundary.
- **Hashes are not signatures.** Verification detects changes relative to a retained manifest; authenticity needs an independent trust anchor.
- **Scope is a collection bound, not identity authentication.** LLDP addresses are untrusted candidate observations. Each admitted candidate still needs independent SSH host-key verification.
- **Dependency import warnings were observed.** AsyncSSH's cryptography integration emitted DSA deprecation warnings. The exercised SSH keys were Ed25519; the tests passed. No DSA support claim is made.

The hosted matrix verifies this implementation against the recorded synthetic and localhost tests. It does not establish hardware compatibility, full product equivalence, or production-scale performance.
