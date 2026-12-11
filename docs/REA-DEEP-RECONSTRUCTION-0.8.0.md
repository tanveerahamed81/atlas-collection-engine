# Deeper collection-engine reconstruction — v0.8.0

## What is now substantiated

This release connects three previously separate explanations into a source-backed control-flow account: how a session obtains and refines identity; how features load command dependencies and consume cached results; and how an artifact moves through publication, acknowledgment and completion. It also implements a small, testable part of that contract in Atlas: attributed interface derivation, conservative XR model refinement, and a read-only explanation of saved execution.

The independent Atlas application remains an engineering preview. Its exact supported collection profiles are Cisco IOS XE 16.x/17.x and a bounded IOS XR 7.x subset. The recovered source contains substantially broader mechanisms. A documented mechanism in the reference engine is not automatically an implemented Atlas capability. [README](../README.md)

Read the reconstruction in this order:

| Chapter | The question it answers | Evidence |
|---|---|---|
| [Identity and refinement](reconstruction-identity-v0.8.0.md) | With an address and session, how does the engine select a candidate identity, refine it, and decide which work follows? | [Identity receipt](evidence/rea-identity-v0.8.0.json) |
| [Dependencies, cache and feature results](reconstruction-execution-v0.8.0.md) | Which dependencies are required, what can default to an empty value, when is a result reused, and how are interface observations combined? | [Execution receipt](evidence/rea-execution-v0.8.0.json) |
| [Publication and completion](reconstruction-publication-v0.8.0.md) | What happens after a worker finishes, and which success or completion signals establish which guarantees? | [Publication receipt](evidence/rea-publication-v0.8.0.json) |

Each chapter identifies exact logical source paths, one-based line ranges, SHA-256 identities, claim IDs, REA parents and retained views. Public receipts contain metadata and original summaries. Recovered source bodies and full graphs remain in the private evidence checkpoint.

## 1. Evidence strength and limits

REA 6.10.1 was run through its installed supported CLI on selected inert JavaScript/TypeScript files. Four fresh producer scopes were used. A second execution scope was added only to close newly found descriptor and validation edges. Five unchanged XR inventory/paging files reused a previously retained parent instead of repeating their producer.

| Fresh producer | Source visits | Text bytes | Explicit semantic unknowns |
|---|---:|---:|---:|
| Identity/bootstrap/refinement | 26 | 297,380 | 11,639 |
| Ordered tasks/cache/dependencies | 22 | 197,981 | 7,207 |
| Descriptor/result-schema closure | 4 | 16,943 | 966 |
| Publication/completion/restart | 22 | 291,958 | 11,412 |

The 74 source visits reconcile to **70 distinct fresh path/hash identities**, totaling 605,392 bytes. The five reused identities add 9,490 bytes with no overlap, giving **75 referenced distinct sources and 614,882 bytes**. The reused parent's full retained scope originally contained 11 files; only five support the current reuse claims. Semantic-unknown counts belong to their particular analysis graph and must not be added as distinct product defects. All selected fresh files parsed, but syntax coverage does not resolve every runtime call, imported contract, feature flag or deployment dependency. The public receipts retain those limitations.

The authoritative source index contains 16,913 recovered-source entries. Its SHA-256 is `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. The recovered archive SHA-256 is `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Selected file identities were reconciled across archive bytes, index declarations, local extraction and REA source-module nodes. Original carrier and source-map bytes were absent; their historical declarations cannot independently prove the exact shipped appliance build. This is selected-source reconstruction, with no claim of complete binary or complete 8.2.6 appliance coverage.

The publication pass also retained an analyzer counterexample. A routing literal was visible in selected source, but a literal feature trace returned no matches. Manual caller/branch examination established the documented sequence. A failed analysis query is therefore recorded as a tool limit, rather than converted into a claim that the behavior does not exist. [Publication evidence method](reconstruction-publication-v0.8.0.md#evidence-receipt)

Three labels apply throughout:

| Label | Meaning |
|---|---|
| Source observation | A selected function, caller, condition or await order is visible in the identified source bytes. |
| Static inference | The documented consequence follows from those visible branches under stated conditions. It has not been demonstrated on the appliance. |
| Atlas policy | Independently written behavior selected for this application and exercised on authored inputs. It can intentionally differ from the recovered implementation. |

## 2. Identity is a process with two stages

The recovered path does not reduce identification to a universally reliable `show version` call. It walks an ordered descriptor catalog and accepts the first validated identity. The catalog has 19 unconditional descriptors, two feature-flag-controlled insertions and two extra syslog-worker probes. Descriptor count is not command count: a descriptor can select literals or load its own dependencies, and earlier success prevents later catalog entries from running. The initial version dispatcher itself has 28 parser candidates in a fixed order. Its first validated result wins. [Identity chapter, ordered catalog and parser dispatch](reconstruction-identity-v0.8.0.md)

The next stage loads platform-specific identity dependencies. For the selected XR path, terminal paging and inventory dispatch lead to a chassis-description/PID mapping. The recovered mapper takes its first matching description and can replace the model with the observed PID. Worker initialization then continues using the refined result. The original inventory dispatcher tries an administrative form before a non-admin alternative. Atlas retains its existing non-admin `show inventory all` profile and derives only after that collection has finished. Those are separate, explicit command policies.

Failure handling changes the path. The selected worker differentiates an authentication failure, a connection-class failure and a failure after login. They do not all mean “try the next password.” Post-login failure stops credential rotation in the selected chain. A non-timeout dependency failure can also enter a shell-recovery branch containing `uname -a` and `cli`. The chapter records the exact branch and caller conditions. Atlas does not send those shell-recovery commands or implement this broader credential/probe catalog.

### Why preserve the first identity?

An admitted fingerprint authorizes a profile. A later inventory component is additional evidence. If a component PID silently replaces the identity, an ambiguous component can appear to identify the entire device. Atlas therefore records a separate result with `base_model`, `effective_model`, `basis`, candidates, reasons and source references. It never rewrites the admitted vendor/family/version, queue identity or executed plan. [identity_refinement.py](../atlas_collector/identity_refinement.py)

For example, the authored XR demo supplies an `ASR-9001` banner and a `Rack 0` inventory record with the same PID. The result is `complete` with `basis: corroborated`. If the banner has no model and all other requirements hold, the same inventory can supply an inventory-based effective model. If the description says `Chassis fan tray`, the record remains an attributed candidate and the effective model is withheld. This component counterexample was reproduced independently and repaired before release. [Review](REVIEW-0.8.0.md)

## 3. A feature and its commands have different failure boundaries

The recovered engine has an outer feature-task layer and a nested dependency layer. These layers each have their own fatal/default behavior. A required dependency can fail the feature, while the outer feature can itself be nonfatal and return its default. It is therefore incorrect to infer the whole worker outcome from one nested `fatal` field. [Execution chapter](reconstruction-execution-v0.8.0.md)

The selected IOS L2 interface feature is a concrete example:

| Input or boundary | Source-supported behavior | Consequence |
|---|---|---|
| Base interface dependency | Required/fatal within the feature | Its failure stops that feature's dependency load. |
| Switchport dependency | Optional/nonfatal with a default | A failure can become an empty default and mapping can continue. |
| Outer L2 feature | Nonfatal with an empty-array default | A nested required failure can still become an empty feature result. |
| Interface/switchport join | Exact normalized-name lookup using the first matching optional row | Duplicate optional observations can be reduced to one selected match. |
| Later interface processing | Name deduplication and conditional validation | Accepted output depends on later policy and the active validation branch. |

These source observations explain why emptiness needs a cause. An empty observed table, an excluded command, a failed optional dependency and a failed nonfatal feature can converge on similar values. Atlas keeps the cause explicit through `observed`, `partial`, `unavailable` and `invalid` dependency states. A recognized empty observation is separately recorded as `recognized_empty`.

### What the cache actually reuses

The selected cache stores completed values behind keyed locks. It does not establish an in-flight promise cache. Descriptor-derived keys govern the local path. The global API-cache path additionally uses a global key and snapshot/API-setting prefixes. Some parse, map or request failures are encoded as negative cache records with a TTL, and a later hit can reconstruct selected exception classes. Therefore a failed dependency does not automatically imply a new network command on its next request.

A selected failure-cache write occurs after the lock is released and is not awaited. The local provider mutates synchronously, while the Redis provider awaits a client operation. This supports a possible timing window. It does not prove a measured race or a production incident. The chapter records the async error-adoption caveat and unresolved external dependencies as well. Atlas currently uses an attempt-scoped observation index rather than adding a distributed cache.

## 4. The implemented interface model

The new `ObservationIndex` binds a dependency to an accepted command result, final command alternative, parser identity, snapshot, address, device attempt and lease namespace. It rejects duplicate command keys, mismatched metadata, stale facts attached to a failed command, malformed spans and excessive inputs. These are attribution checks over recorded structures. Raw byte integrity is verified by the saved manifest. [provenance.py](../atlas_collector/provenance.py)

The model then combines only declared fields from required interface rows and optional switchport rows. It joins exact normalized names and requires an unambiguous match. It preserves duplicate base observations with diagnostic status. Ambiguous optional groups retain candidate source references and withhold enrichment. It does not infer VLAN membership, administrative up, healthy forwarding, packet rates or topology. [interface_model.py](../atlas_collector/interface_model.py)

```mermaid
flowchart TD
    I["Attributed interfaces"] --> G{"Required input usable?"}
    G -->|No| B["Blocked model with reasons"]
    G -->|Yes| R["Preserve valid base rows"]
    S["Attributed switchport input"] --> J{"Exact unique name match?"}
    R --> J
    J -->|Yes| E["Add observed switchport fields"]
    J -->|Missing or ambiguous| U["Keep base row and evidence state"]
    E --> P["Store both source references"]
    U --> P
```

In the authored XE demo, `GigabitEthernet1/0/1` has cumulative interface counters and a switchport observation with access VLAN 10. Each part links to a different capture. `Vlan10` has a base interface row but no exact switchport row, so its enrichment remains unobserved. An explicit zero counter remains zero; an absent counter remains absent. A symbolic `all` VLAN state remains symbolic, while an explicit `none` remains a distinct empty set.

The output is stored before device-artifact acceptance. Applicable partial or blocked models make the device outcome partial and add a named reason. The existing facts and command records retain their fields. Derived execution occurs after transport cleanup and sends no additional command. [models.py](../atlas_collector/models.py), [engine integration](../atlas_collector/engine.py), [end-to-end tests](../tests/test_derivation_collection.py)

## 5. Collection completion has several independent meanings

The recovered publication chain contains distinct local, broker, bookkeeping and downstream boundaries. The strongest source-backed conclusion is that an artifact write, an input ACK and a run-completed event cannot substitute for one another. [Publication chapter](reconstruction-publication-v0.8.0.md)

| Event | What it can establish in the selected path |
|---|---|
| Local pool item retired | A local callback record was removed. |
| Artifact adapter returned | The selected write helper completed. Its unseen provider's crash durability remains unknown. |
| Connected Rabbit publish confirmed | The publisher awaited broker confirmation on that branch. |
| Worker input ACK attempted | The worker reached the ACK site for the original task message. |
| Tasker cache marked processed | Attempt-aware delivery bookkeeping was updated. |
| Kafka run barrier | Tracked sends settled and a completion event was attempted/sent under the documented branch. |
| Downstream artifact applied | Requires consumer/application evidence outside the selected discovery slice. |

The Rabbit helper can buffer a message and return false when disconnected. The worker does not inspect that boolean. A second publication exception can be logged and swallowed before the caller reaches ACK. These are static failure paths, with runtime channel behavior still material to the result. They are not reported as reproduced vendor incidents.

The run publisher closes topic admission and waits with `Promise.allSettled`. Settlement includes rejected sends. A local completed flag therefore cannot prove that all records were delivered or that downstream ingestion applied them. The selected source explicitly separates Discovery from Platform ingestion. Tasker's requested Kafka acknowledgment/idempotence settings improve producer semantics within their scope; they do not establish an end-to-end application transaction.

The selected startup recovery scenario marks ready/run/finishing snapshots as server-restarted. That bounded scenario does not resume them. The complete product can contain other recovery paths outside this pass. The chapter keeps that limit explicit.

### Atlas persistence boundary

Atlas writes immutable attempt evidence, then accepts the device artifact and new neighbors in one fenced SQLite transaction. It later writes the report and manifest. A crash after the first report write but before the first manifest remains an explicitly refused resume case. A seal-intent recovery design is documented as future work and is not implemented in v0.8. No Rabbit/Kafka service or downstream graph ingester was added.

## 6. Inspect the result yourself

From the repository root, run:

```bash
python -m atlas_collector demo --output runs/demo-v080
python -m atlas_collector verify --output runs/demo-v080
python -m atlas_collector explain --output runs/demo-v080 --address 192.0.2.1
python -m atlas_collector demo --platform iosxr --output runs/demo-xr-v080
python -m atlas_collector explain --output runs/demo-xr-v080 --address 192.0.2.1
```

Each demo intentionally returns exit code 2 because its unknown example device is unsupported. The saved supported devices still show their recorded outcome and evidence. Open `index.html` in the chosen output directory. In **Derived interface model**, inspect the required and optional dependency states, then select **Interfaces** or **Switchport** for a row. In **XR identity refinement**, compare banner and effective model, then select **Inventory**.

The source button checks the exact command key, alternative ordinal, command literal, raw path, hash, byte count, snapshot, address and device attempt. The excerpt uses the source's declared decoded-line convention. XR inventory uses LF boundaries even when an unsupported non-LF control appears earlier in the body. This prevents a row link from selecting the wrong physical lines. Excerpts are bounded to 20 lines and 20,000 characters. When payloads remain inline, decoded/raw/hex views retain their own preview limits. Omitted payloads remain in the referenced artifact; inline raw download is disabled for those records.

`explain` first verifies the report against its manifest entry, verifies saved artifacts, checks report capture references, and refuses changed inputs during verification. It then projects the saved decisions. It does not contact devices, re-run current parsers or create historical models that were never recorded. Legacy results say `not_recorded`. Its integrity claim remains relative to an unsigned manifest; database state, generated HTML and downstream application are outside that claim. [explain.py](../atlas_collector/explain.py)

## 7. What remains open

The reconstruction now has exact selected-source chains and exercised independent contracts. The remaining work requires new evidence or implementation, rather than a stronger adjective:

1. **Hardware qualification:** record authorized real-device transcripts for the declared XE/XR versions and output variants. Current synthetic and loopback SSH tests establish software behavior, not device coverage.
2. **Bootstrap breadth:** independently implement and qualify additional probe/family paths before enabling more vendors. Catalog presence alone cannot authorize commands.
3. **Publication recovery:** implement the proposed seal-intent contract with crash-point and conflicting-evidence tests before changing the conservative orphan-report refusal.
4. **Downstream model application:** obtain the relevant consumer/schema/transaction source closure before reconstructing graph ingestion, deduplication and apply acknowledgment.
5. **Full appliance attribution:** original carrier/map/binary bytes are required to rederive package provenance and any binary-level claim.
6. **Portable Windows packaging:** a standalone executable, runtime bundle and installer need their own build and offline installation qualification. The current `.cmd` files require Python.

Executed tests, independent repaired findings and exact GitHub validation identities are recorded separately in [VALIDATION-0.8.0.md](VALIDATION-0.8.0.md) and [REVIEW-0.8.0.md](REVIEW-0.8.0.md).
