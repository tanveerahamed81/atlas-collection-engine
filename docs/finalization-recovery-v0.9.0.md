# Finalization and recovery protocol

Version 0.9.0 · 11 December 2026

Atlas can resume an interrupted final publication by validating its retained intent, rebuilding the report from accepted local state, and publishing only the missing files. A completed seal can contain a `complete`, `partial` or `cancelled` collection outcome: **publication completion does not mean that every device was collected successfully**. This protocol is an independently authored Atlas policy. It is not a reconstruction claim about the recovered vendor's storage, consumer or transaction behavior. Sources: [finalization implementation](../atlas_collector/finalization.py), [queue finalization](../atlas_collector/state.py), [reconstruction boundaries](reconstruction-ingestion-v0.9.0.md).

The governing rule is exact agreement. Existing publication bytes are accepted only when they match the intended bytes. A disagreement is refused without replacing the conflicting evidence. Read-only preflight for a run with a seal intent happens before the collector opens its SQLite writer. This is local recovery using unsigned records; it is not a distributed transaction or external authenticity proof. Sources: [publication and inspection](../atlas_collector/finalization.py), [resume preflight](../atlas_collector/build_identity.py), [collector construction](../atlas_collector/engine.py).

## Files and their binding relationships

All paths below are relative to one run's output directory. SHA-256 means the digest of the exact file bytes. Atlas JSON serialization sorts keys, uses two-space indentation and ASCII escaping, and appends one newline; semantically equivalent JSON with different bytes is not automatically an identical incumbent. Source: [JSON serialization and file publication](../atlas_collector/evidence.py).

| File | Role and identity |
|---|---|
| `run.json` | Snapshot ID, mode, configuration digest, package-file identity and combined snapshot binding. Its exact hash and byte count are included in the intended manifest when present. Normal collector runs create this file. |
| `state.sqlite3` and an existing WAL | Authority for accepted task-to-artifact mappings, task state, origins, counts and events. These are checked separately during resume; the database is not a manifest file with a frozen digest. |
| `artifacts/...` | Retained command captures, command records and device documents. Every regular artifact file is inventoried, including evidence from incomplete or stale attempts. The report uses the queue's accepted device mappings. |
| `finalization/report-<report SHA-256>.json` | Immutable staged report. The intent requires this exact path, digest and byte length. It remains present after successful publication. |
| `seal-intent.json` | Schema `atlas-seal-intent-v1`; binds snapshot, outcome, mode, staged path, report digest/length and the entire intended manifest object. |
| `report.json` | Must equal the staged report bytes exactly. Its digest and length are included in the manifest. |
| `manifest.json` | Canonically serialized intended manifest. Records snapshot, outcome, mode, file paths/hashes/lengths, the integrity notice and, when supplied by the report, implementation digest. |
| `seal-complete.json` | Schema `atlas-seal-complete-v1`; binds the exact intent bytes, exact manifest bytes and report digest. It is retained evidence that publication completed. |
| `index.html` | Regenerable inspector. It is written after sealing and is outside the frozen manifest. |

Sources: [manifest, intent and completion construction](../atlas_collector/finalization.py), [accepted report construction](../atlas_collector/evidence.py), [run binding](../atlas_collector/build_identity.py), [inspector publication caller](../atlas_collector/engine.py).

The intent and completion record are not self-referential manifest entries. Their separate hash relationships bind the staged report and intended manifest. Removing or replacing every local authority together is outside the authenticity this scheme can provide. Source: [finalization protocol](../atlas_collector/finalization.py).

## Publication sequence

The caller supplies a terminal report reconstructed from accepted state. Publication performs these steps in order:

1. Validate report identity and serialize the exact report bytes. Inventory artifacts and any `run.json`, construct the intended manifest, and check size and entry budgets.
2. Exclusively publish the content-named staged report.
3. Exclusively publish the seal intent, then inspect the durable intent and its dependencies.
4. Publish `report.json`, accepting an identical existing file.
5. Publish `manifest.json`, accepting an identical existing file.
6. Reinspect immutable dependencies, then exclusively publish the completion record. The inspector is generated afterward by the collector.

Each publication uses `_publish_exact`. An existing identical file is a successful no-op; an existing different file is `seal_publication_conflict`. If another publisher creates a file between the presence check and exclusive creation, the function reads the incumbent and applies the same exact-byte rule. This resolves individual-file publication races; it does not establish ownership of the entire run across processes. Sources: [`publish_report` and `_publish_exact`](../atlas_collector/finalization.py), [collector terminal path](../atlas_collector/engine.py).

The shared atomic helper writes a temporary file in the destination directory, flushes and fsyncs its contents, then creates the final name exclusively. The primary path uses a hard link; the Windows fallback uses no-clobber rename. POSIX refuses if exclusive publication is unavailable instead of falling back to an overwriting rename. POSIX also requests directory fsync. The finalization caller does not request the helper's replacement mode. These are implemented operations, not certification of every filesystem's power-loss behavior. Source: [`atomic_write`](../atlas_collector/evidence.py).

## State model

| Durable state | Meaning | Permitted continuation |
|---|---|---|
| No intent, completion, report or manifest | Ordinary collection state | Continue the existing collector rules. A running snapshot may still require collection work. |
| Staged report only | Report bytes exist, but no recovery intent has been committed | Rebuild from accepted state under ordinary rules. The stage alone cannot authorize recovery. An identical expected stage can be reused; unexpected staging content is refused. |
| Valid intent, no completion | Publication has a declared target | Verify every dependency and the accepted terminal SQLite projection, then create only missing publication files. |
| Valid manifest/report/intent/completion | Frozen publication | Verify and rebuild the same accepted report; the seal path preserves publication bytes. The inspector may be regenerated. |
| Legacy manifest/report without intent | Earlier frozen publication | Retain verification/read behavior and exact implementation/configuration resume guards. Do not silently add an intent or migrate the evidence. |
| Contradictory or malformed state | Recovery lacks a consistent authority | Refuse and preserve existing evidence. |

Sources: [inspection and publication branches](../atlas_collector/finalization.py), [resume authority](../atlas_collector/build_identity.py), [recovery regression cases](../tests/test_finalization.py).

On a completed or recoverable terminal run, `Collector.run` does not merely deserialize and return the old report. It rebuilds the report from the accepted task mappings and retained device records, restores the saved configuration/package binding fields, and requires exact agreement with the staged publication. It does not rerun parsers, recalculate collection derivations or open a device session on this terminal path. Source: [collector run flow](../atlas_collector/engine.py), [report projection](../atlas_collector/evidence.py), [terminal projection validation](../atlas_collector/finalization.py).

## Exact resume preflight order

The following ordering matters because successful validation, rather than a filename's presence alone, authorizes the writable collector to open:

1. **Capture the current package-file identity.** Read exact regular-file bytes under `atlas_collector`, excluding Python bytecode/cache entries. Read existing `run.json` before creating output files.
2. **Check compatibility and run identity.** Validate the saved package identity and compare it with the current digest. Check metadata version, snapshot ID, requested snapshot where supplied, configuration digest, mode and the combined snapshot binding.
3. **Check the database path and any incumbent manifest identity.** Require the expected SQLite file. If a manifest exists, read it through the bounded regular-file reader and check its snapshot and implementation identity.
4. **Inspect the seal intent, when present.** Validate exact intent fields, schema, snapshot/outcome/mode, content-named stage, report hash/length, report identity and manifest structure. Require the actual artifact set and `run.json` presence to match the manifest. Verify every referenced file hash and length, compare saved run bindings, and compare any incumbent report/manifest bytes. A completion record additionally requires both published files and exact completion bytes.
5. **Reject an unsupported orphan report.** Without an intent or manifest, an existing report supplies no recovery authority. Completion without intent is also refused.
6. **Read SQLite without opening the original writer.** Check the saved snapshot binding and mode. A checkpointed database is opened read-only with the immutable option. A nonempty existing WAL is inspected using an isolated copy of the database and WAL; signatures of the original files are compared before and after the read/copy operation.
7. **For intent-bearing runs, verify the accepted projection.** The snapshot must be terminal and have zero queued and leased tasks. Rebuild through the same `StateStore.snapshot/tasks/events` read methods and `EvidenceStore.build_report`, restore binding fields, and require exact staged-report bytes.
8. **Only then open the collector's normal evidence and SQLite writer objects.** At the start of `run`, recheck implementation and resume compatibility, and verify an existing manifest. A terminal snapshot skips worker creation. Rebuild the report, complete missing publication, and generate the inspector.

Sources: [`Collector.__init__` and `Collector.run`](../atlas_collector/engine.py), [`validate_resume` and `_validate_state_binding`](../atlas_collector/build_identity.py), [`inspect_finalization` and `validate_state_projection`](../atlas_collector/finalization.py).

The full intent-based file and database-projection checks precede writer construction. The legacy path is narrower: without an intent, constructor preflight checks manifest identity and database binding; full manifest-content verification occurs at the beginning of `run`, after the normal writer object has opened. Saved-snapshot `explain` is a separate read operation. Successful explanation of v0.8 evidence does not imply that a v0.9 collector may resume it under a changed package identity. Sources: [resume branches](../atlas_collector/build_identity.py), [run verification](../atlas_collector/engine.py), [saved explanation](../atlas_collector/explain.py).

## Failure and recovery matrix

| Condition | Result |
|---|---|
| Process exits after publishing the stage, before intent | The terminal report can be rebuilt and the identical stage reused; no new device session is needed for that terminal run. |
| Process exits after intent | Validate intent, files and accepted state, then publish report, manifest and completion. |
| Process exits after report | Preserve report bytes; publish missing manifest and completion after validation. |
| Process exits after manifest | Preserve report and manifest; publish missing completion after validation. |
| Process exits after completion, before inspector | Verify the frozen seal; regenerate the inspector. |
| Completion exists but report or manifest was deleted | Refuse with `resume_manifest_missing_use_new_directory`; do not silently reconstruct a deleted completed publication. |
| Completion exists without intent | Refuse with `seal_completion_without_intent`. |
| Stage is missing, changed, or has an unexpected path | Refuse. Hash mismatch is `seal_staged_report_mismatch`; a noncanonical report reference is `seal_invalid_report_reference`. |
| Existing report differs, or an incumbent manifest passes identity preflight but differs from intended bytes | Refuse with `seal_publication_conflict`; never overwrite the conflict. |
| Incumbent manifest is malformed or has a different snapshot/implementation identity | Refuse earlier with `resume_manifest_identity_invalid_use_new_directory`; preserve the incumbent. |
| Artifact bytes changed, an artifact is missing, or an extra artifact appears | Refuse the identity or set check. New artifact bytes cannot be silently incorporated into an existing intent. |
| Accepted task mapping, task depth/state/origins, snapshot values or events no longer produce the staged report | Refuse with `seal_state_projection_mismatch` or a projection/terminal-state diagnostic. |
| Snapshot still runs, or terminal state contains queued/leased tasks | Intent-based recovery is refused with `seal_state_not_terminal`. |
| Manifest is a FIFO or another nonregular file | Refuse its read/type boundary; the independently exercised FIFO case exits without waiting for a writer on the FIFO. |
| Duplicate JSON keys, duplicate manifest paths, invalid types or exceeded budgets | Refuse with the corresponding seal validation diagnostic. Boolean values are not accepted as integer byte lengths. |
| An artifact or staging directory cannot be traversed | Refuse; traversal failure is not interpreted as an empty directory. |
| A legacy report exists without its manifest and without intent | Preserve the prior orphan-report refusal. |

Sources: [validation and publication conditions](../atlas_collector/finalization.py), [constructor preflight](../atlas_collector/build_identity.py), [fault/refusal tests](../tests/test_finalization.py), [independent process and CLI review](evidence/rea-review-v0.9.0.json).

The protocol retains the stage and intent even after completion. Their later deletion is evidence loss, not a cleanup action the collector automatically repairs. It also does not automatically remove unexpected files from the staging directory. Source: [`_staging` and `inspect_finalization`](../atlas_collector/finalization.py).

## Input budgets and identity limits

| Boundary | Current limit or rule |
|---|---|
| Report, general control document and each included artifact input | 64 MiB per file |
| Completion record read | 4 KiB |
| Manifest records | At most 100,000; artifact inventory reserves two positions for report/run |
| Artifact tree traversal | At most 200,000 directory/file entries and 16 directory levels below `artifacts` |
| Relative protocol paths | Canonical relative POSIX spelling, at most 1,024 characters; no traversal, backslashes, colon or whitespace/control characters |
| Snapshot ID | 32 lowercase hexadecimal characters |
| Outcome | `complete`, `partial` or `cancelled` |
| Mode | Exact, nonblank printable-ASCII label, at most 128 characters; it is not restricted to a new replay/live enumeration |
| Saved run metadata | 2 MiB read limit |
| Package identity | At most 4,096 included files and 64 MiB total included bytes |

Sources: [finalization bounds](../atlas_collector/finalization.py), [run and implementation bounds](../atlas_collector/build_identity.py).

The finalization reader rejects observed symlinks and nonregular files, bounds the read, and compares device/inode/size/mtime identity around the read. The WAL check compares existing database/WAL signatures and uses an isolated copy when necessary. These checks detect the changes they observe; they are not a transactionally frozen filesystem snapshot or a cross-process lock. Sources: [`_read`](../atlas_collector/finalization.py), [`_validate_state_binding`](../atlas_collector/build_identity.py).

## Operator use

For an existing authored IOS XE demo run created with this exact implementation and configuration, rerun the same command and output directory:

```bash
python -m atlas_collector demo --platform iosxe --output runs/demo
python -m atlas_collector verify --output runs/demo
python -m atlas_collector explain --output runs/demo
```

There is no separate force-repair or overwrite command. Resume uses the existing run metadata. Use the matching platform/mode and configuration; a changed package or configuration is refused and requires a new output directory for a new collection. For a running collection, reissuing the collector can perform its remaining work. The no-new-session recovery property here applies to validated **terminal** publication recovery. Sources: [CLI commands and mode binding](../atlas_collector/cli.py), [collector run branch](../atlas_collector/engine.py).

The demo intentionally returns exit code **2** for its partial collection outcome. That code is compatible with successful recovery and successful integrity verification. `verify` returns 0 when its checks succeed and 1 when they fail; `explain` returns 0 for a successful saved explanation. Source: [CLI exit handling](../atlas_collector/cli.py).

`verify` checks frozen file evidence against the unsigned manifest and, when present, the seal protocol. It does not attest the current SQLite accepted state. The additional accepted-state comparison belongs to collector resume with an intent. `explain` reports saved decisions and does not rerun current parsers on old captures. Sources: [`EvidenceStore.verify`](../atlas_collector/evidence.py), [resume projection](../atlas_collector/finalization.py), [saved explanation](../atlas_collector/explain.py).

## What the independent reviews actually exercised

The process review interrupted five separate authored IOS XE replay runs with `os._exit(73)` immediately after the actual atomic publication returned for the stage, intent, report, manifest or completion record. Each was resumed in a fresh CLI process, then resumed again. All five cases preserved existing publication bytes and produced no new capture or device artifact. Every case retained 31 command attempts, 31 raw capture files and three device artifacts; verification and explanation exited 0. Both resumes exited 2 for the expected partial outcome. [Independent review receipt](evidence/rea-review-v0.9.0.json)

Separate CLI boundary checks exercised a real FIFO manifest, a conflicting incumbent report and explanation of a saved v0.8 snapshot. The first two exited 1 with their expected diagnostics, preserved regular-file bytes and completed within the eight-second timeout. The legacy explanation exited 0 and preserved regular-file bytes. Source-level regression tests additionally assert no new session and no writer/store construction for the intent-based refusals. [Independent review receipt](evidence/rea-review-v0.9.0.json), [regression tests](../tests/test_finalization.py), [release validation](VALIDATION-0.9.0.md).

The retained root review inputs have these exact identities:

| Review input | SHA-256 |
|---|---|
| `process-crash-review-results.json` | `396f3e8b25b5da091e8f47af30168dc6c395e585332553fd2f34ec74717f6397` |
| `independent-cli-boundaries.json` | `787d9d4426e4907ce6c131599aea54276a2486e5715badd63b103e62231fdf3d` |

Their results are reproduced in the public [v0.9 review receipt](evidence/rea-review-v0.9.0.json). These are process-termination observations on authored replay, with no vendor code or live network targets. They do not qualify a power interruption or every possible instruction boundary inside the atomic helper.

## Deliberate limits

- **Unsigned local authority.** A party able to replace all evidence, metadata and database state can replace the authorities together. Hash agreement detects disagreement with retained records; it does not authenticate their author.
- **No process-wide or cross-host ownership lock.** Exclusive file creation handles individual publication conflicts, but preflight and later writes do not form one locked transaction over the whole run.
- **No universal power-loss certification.** File fsync, exclusive name creation and POSIX directory fsync are explicit operations. Windows has no corresponding directory-fsync claim here; filesystem, storage hardware and ancestor-directory persistence are not comprehensively qualified.
- **Crash points are bounded.** The process probes stop after an atomic publication returns. Abrupt death inside that helper can bypass temporary-file cleanup. Unexpected content left in `finalization/` is refused by staging validation; the implementation does not silently delete it to force recovery.
- **A frozen report is not a frozen live database.** Accepted-state equality is checked during resume. Ordinary manifest verification alone cannot establish it, and no transactionally immutable SQLite snapshot is created by the seal.
- **Resource bounds are refusal policies, not disk quotas.** Oversized or overdeep inputs fail validation. No cross-host storage management, automatic evidence migration or comprehensive disk-full recovery is claimed.

Sources: [protocol trust boundary and staging checks](../atlas_collector/finalization.py), [atomic helper](../atlas_collector/evidence.py), [read-only SQLite binding checks](../atlas_collector/build_identity.py), [independent review scope](evidence/rea-review-v0.9.0.json).

## Reviewed source identities

These hashes identify the source bytes used for this guide. They are documentation evidence, separate from the package-wide identity persisted in each run.

| Public source | SHA-256 |
|---|---|
| [finalization.py](../atlas_collector/finalization.py) | `15bac02a176b74e3b4cec099dc01d32dabd2e3ddcd86b87313d8b93b5bce4494` |
| [evidence.py](../atlas_collector/evidence.py) | `db0e31ed614a97d87a90dae2727ffb2b557e32bb8c5da51ddb1f3c1fc30ee474` |
| [build_identity.py](../atlas_collector/build_identity.py) | `4feb4568968cf6594da042a1f0694e57fd2c79bdbf3170502c055bed71bb3fd3` |
| [engine.py](../atlas_collector/engine.py) | `76352825022e2cb9f27339630dc62a6a4bdcef797f70410fd23556dc763579b7` |
| [state.py](../atlas_collector/state.py) | `6fecfc5d68b78ab10b0c023568157f5319e36a63ab780e7effafc7856838a0ec` |
| [cli.py](../atlas_collector/cli.py) | `50e8680595178825a57a7e37d4c56b6d27b83b2931811590d6578b36e414b071` |
| [test_finalization.py](../tests/test_finalization.py) | `16b85f20e3a008066132ef718739882c28b2d02b01609408e792954e1dc4f2fe` |
