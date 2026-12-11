# Recovered-source census and REA coverage — v0.12.0

The pinned recovered-source index contains **16,913 JavaScript/TypeScript files**, and every indexed body now has a verified archive identity and a retained syntax inventory. The inventory contains **58,922 function or method nodes with bodies**. Semantic review remains tied to named claims and exact source ranges; complete appliance behavior, every function’s meaning, and a package denominator of 757 remain unestablished. The machine-readable record is [rea-census-v0.12.0.json](evidence/rea-census-v0.12.0.json). [CEN120-C01–C10]

## 1. Coverage has five separate meanings

| Evidence layer | Established scope | Boundary |
|---|---|---|
| Available original source | All 16,913 paths in the pinned index; 35,456,999 exact bytes | The available index does not establish all appliance code or dependencies. |
| Inventory | 15 logical package directories, 13 service directories, seven carrier package labels | These groupings do not identify 757 installed or shipped packages. |
| Syntax | All 16,913 files parsed; 58,922 body-bearing function/method nodes | No function semantics, reachability, runtime function objects or supported-device count follows from syntax alone. |
| Selected claim review | The carried-forward v0.11 snapshot has 54 scoped claims, 49 with anchors, across 36 selected bodies | A selected body or anchor does not make the entire file or every function reviewed. New route application and replay boundary claims have their own companion review ledgers. |
| Runtime | This census ran trusted analyst/parser tooling only | No recovered vendor module, broker, SQL statement, transport or appliance bootstrap was executed in this pass. |

The last three JSON flags deliberately remain false: `every_original_function_semantically_audited`, `all_757_packages_audited`, and `all_appliance_code_paths_executed`. They state the current evidence boundary. [CEN120-C07–C10]

## 2. Exact corpus identity and inventories

The authoritative input is `IP_Fabric_Appliance_Recovery_v20.zip`, **35,406,091 bytes**, SHA-256 `ed668874d5463ee158de4c19c810e14faff6ef7a4e1c8ce583ef02d20bbf1763`. Its recovered-source index is **19,699,075 bytes**, SHA-256 `175473dd40cadb219e683459bed3abcd9e085e6e1df5b511d70e60ec6f7b9a04`. The census matched each indexed path to its member beneath `baseline_v9/original-sources/`, verified its byte length and digest, and checked that the member set and index close exactly. [CEN120-C01]

There are **9,943 `.js` files** and **6,970 `.ts` files**, with **15,314 distinct raw body hashes**. There are **15,318 distinct body-plus-grammar inputs** because four body hashes occur in both JavaScript and TypeScript modes. The parser cache keeps those modes separate. Logical paths retain their own identities even where contents repeat. [CEN120-C02]

The logical package directory breakdown is:

| Directory beneath `packages/` | Source paths | Function/method nodes |
|---|---:|---:|
| `api-schemas` | 7 | 15 |
| `backend-shared` | 1,006 | 2,662 |
| `backend-utils` | 254 | 1,125 |
| `cache` | 3 | 42 |
| `credential-broker` | 6 | 22 |
| `discovery-shared` | 13,412 | 47,009 |
| `event-log` | 7 | 41 |
| `locks` | 6 | 21 |
| `logger` | 25 | 110 |
| `object-storage` | 4 | 37 |
| `postgres` | 836 | 4,507 |
| `rabbitmq` | 5 | 80 |
| `ssh-telnet-clients` | 17 | 246 |
| `update-device` | 130 | 726 |
| `utils` | 444 | 1,027 |
| All 13 `services/` directories | 751 | 1,252 |
| **Total** | **16,913** | **58,922** |

These are path groups in recovered source. The full private ledger preserves each path, source hash, byte size, origin metadata, parser mode and function ranges. The public aggregate does not publish recovered source bodies. [CEN120-C03, CEN120-C07]

### Carrier and source-map limits

The index’s provenance fields declare **seven carrier package labels**, **14 primary carrier paths and hashes**, **917 primary map hashes**, and **47,599 source occurrences**. **2,039** source rows name more than one carrier package label. These are retained index declarations; they do not identify one complete original build. [CEN120-C04]

All **19,030** members listed in the archive’s global member manifest were checked against their actual bytes; the manifest itself is the remaining member of the **19,031-member** ZIP. None of the direct member hashes matches the 14 primary carrier hashes or 917 primary map hashes. A separate **15,329-byte source map** is present for third-party `node_modules/ip/lib/ip.js`; its map hash and source body are outside the indexed primary-map and original-body sets. Original carrier/map reconstruction therefore remains open despite complete verification of the available indexed bodies. This comparison covers direct member bytes and does not reconstruct a carrier embedded inside another object. [CEN120-C05]

## 3. What can be said about “757 packages”

**The meaning of 757 cannot be established from the bounded available material.** It cannot be relabeled as the observed 15 logical package directories, 13 service directories or seven carrier package labels. No authoritative 757-package inventory was recovered. [CEN120-C06]

The search inspected the archive directory and **404 text/JSONL metadata members**, including the nested reader draft, plus **ten project text files**. The JSONL subset has **18,603 records**. JSON and JSONL parsing had no failures, and no JSON list or JSONL file had exactly 757 rows. All **174 structured numeric 757 occurrences** were location or size fields: **129 byte offsets**, **27 byte lengths**, and **18 source-line locations**. The only four `package.json` members are copies of the historical **Joi 17.3.0** dependency. No `.deb` or `dpkg` status filename candidate was found. [CEN120-C06]

This search does not query an installed appliance’s package manager, inspect unprovided disk images, or establish the absence of another earlier external inventory. A future 757-package claim needs the actual inventory, its package identity/version definition, extraction scope and artifact hashes before a coverage numerator is meaningful.

## 4. Precisely what the function census counts

The analyst-owned census uses the installed **Babel parser 8.0.4** with **Node v24.24.0**. It parses source as inert text. It uses `sourceType: unambiguous`, syntax recovery disabled, explicit JS/TS plugin sets, and stable option digests retained in the JSON record. No module imports or dependency bootstrap from the recovered code are evaluated. This census is a new syntax inventory alongside retained REA evidence; it is not a whole-corpus REA semantic producer run. [CEN120-C07]

A counted node is one of the following forms with an actual syntactic body. Nested and anonymous functions, async functions, generators, constructors, getters and setters count individually.

| Babel node kind | Logical-path count |
|---|---:|
| `ArrowFunctionExpression` | 36,059 |
| `ClassMethod` | 3,603 |
| `ClassPrivateMethod` | 17 |
| `FunctionDeclaration` | 19,205 |
| `FunctionExpression` | 24 |
| `ObjectMethod` | 14 |
| **Total** | **58,922** |

Type-only and declaration-only signatures are excluded: **1,279** such AST nodes are recorded separately. Top-level statements and class static blocks are outside this function definition. Dynamically generated functions without a recovered source body are not inferred. Deduplicating only identical content under identical parser options yields **58,314 nodes across 15,318 parse inputs**. There were **zero syntax failures** and **zero UTF-8 decoding failures** in the accepted run. [CEN120-C07]

For every counted node, the private ledger stores both its complete-node and body ranges: half-open UTF-8 byte offsets, exact slice SHA-256, one-based lines and zero-based UTF-16 columns. A failed partial helper attempt was retained after an analyst counter inherited the JavaScript `constructor` property. Null-prototype counters and a constructor-specific fixture corrected that helper; the accepted full pass supersedes the incomplete attempt. Six owned syntax fixtures cover counting, declaration exclusion, a deliberate syntax failure, Unicode/BOM ranges and grammar-sensitive deduplication.

An independent review reopened all **16,913 source bodies**, verified all **58,922 node records** and **117,844 function/body ranges**, checked exact positions and hashes, and reconciled the aggregates. It passed with no open findings. Its scope is record integrity and range/aggregate verification; it did **not** independently reparse the AST or prove that the parser found every executable function. Review receipt SHA-256: `3a9e831e964535f98495c3292d437cc96ec7785d57baca0aaa3f2a6e9aa545f5`.

## 5. The retained semantic review scope

The named baseline snapshot consists of [completion](reconstruction-completion-v0.11.0.md) and [L3 identity](reconstruction-l3-identity-v0.11.0.md). Their two claim ledgers contain **54 scoped claims**, **49 with byte anchors**, and **111 anchor instances** across **36 selected indexed bodies**. Those instances reduce to **102 distinct byte intervals**; merging overlaps within each logical path/hash yields **79 intervals covering 60,266 bytes**. The full selected bodies total **425,180 bytes**. The difference between selected bytes and anchored spans is preserved explicitly. [CEN120-C08]

These byte totals describe evidence geometry. They include comments, whitespace and surrounding code and are not a percentage of semantic understanding. The census does not derive a number of completely reviewed functions from them. Earlier independent source-review corrections remain closed in their original ledgers; this pass rechecks their byte identities and ranges without rerunning unchanged producers or claiming a new semantic re-review.

The five retained REA parents supporting that snapshot contain the following source selections and unresolved semantic records:

| Retained parent | Selected source modules | Semantic unknown records | Evidence parent ID |
|---|---:|---:|---|
| Completion (v0.11) | 11 | 3,374 | `ev_20e0a1087e517642ff085513d5342004967d715a039f763ebc87b12488dc6f51` |
| L3 identity (v0.11) | 18 | 9,103 | `ev_07215da662508e063056b7a6bcf313ec1a97f631a2a50ecf750a742e608fa981` |
| Ingestion (v0.9) | 29 | 5,340 | `ev_d5818ee90928fbfcdf16fc746ef9ed8ea5b2501e1de7f9ae6bab05540faa3652` |
| Publication (v0.8) | 22 | 11,412 | `ev_4a871adb9c46c0c66aa90d1b4cb97880d7e9b4d0268ee394025a9fcfe4168a75` |
| Relationships (v0.10) | 15 | 630 | `ev_b569c7c39f4a5d44a0c4b431a74cc02d2e32f7655a39c2a45a8d23957dd16f75` |

The selected paths in these parents are **95 distinct indexed paths**, while the two named claim ledgers use 36 of them. All five parents retain semantic graph coverage status **`unknown`**. A producer’s selected-module count and the successful full syntax census do not resolve those unknowns or turn all selected code into reviewed claims. The new v0.12 [route application](reconstruction-route-application-v0.12.0.md) and [replay boundary](reconstruction-replay-boundaries-v0.12.0.md) reconstructions have separate source/claim ledgers and review loops; their claims are not silently added to this v0.11 snapshot. [CEN120-C09]

## 6. Runtime and reconstruction boundaries

This census did not execute recovered vendor JavaScript, transport, discovery, brokers, SQL or appliance services. The supplied archive contains earlier reports of selected pure-function replay under analyst wiring. Those reports remain historical imported evidence; this census does not rerun them or extend them into appliance-wide coverage. [CEN120-C10]

Atlas tests exercise the original Atlas implementation and its explicitly described reconstruction choices. Their results belong to the release validation record. They cannot establish that every original appliance function, package or execution path behaved equivalently. Further source-review loops should continue from precise unresolved claims, select the necessary exact bodies, retain their parent/module identities and byte anchors, and close review findings against those bodies before promoting a claim.
