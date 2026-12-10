# Atlas Collection Engine

An independent implementation of an evidence-led network collection engine, built for the **IP-FABRIC-DECONSTRUCT** project. It discovers permitted devices, identifies a supported platform, resolves a command plan, collects over a trusted SSH session, preserves raw channel bytes, parses a small feature set, and publishes a durable snapshot with an offline browser inspector.

**Current release: 0.1.0, engineering preview.** The core pipeline runs. Initial collection support is Cisco IOS XE 16.x/17.x within the explicit version syntax and output subset described below. Tests use authored synthetic inputs and local SSH emulators. Hardware qualification and full proprietary-engine parity are not established.

## Start with the offline demo

Requires **Python 3.11 or newer**. The demo and inspector need no third-party Python package, Internet connection, device credentials, PuTTY, or SecureCRT.

```bash
python -m atlas_collector demo --output runs/demo
```

The demo intentionally exits **2**: two devices complete, and one deliberately unknown device remains unsupported. The snapshot is correctly `partial`. This is the expected result.

Open `runs/demo/index.html` directly in your browser, or run:

```bash
python -m atlas_collector inspect --output runs/demo --port 8765
```

Then open **http://127.0.0.1:8765** on the same computer. The listener serves only the saved inspector. It has no network-action endpoint. On Windows, double-click **Start-Demo.cmd** after installing Python 3.11 or newer. This is a Python application, not yet a packaged Windows executable.

A saved synthetic example is included at [examples/demo-inspector.html](examples/demo-inspector.html). It opens directly without a server. It is a result from this engine, not a mock dashboard.

### What the demo demonstrates

1. Seeds `192.0.2.1` and `192.0.2.3` enter an explicit documentation-address scope.
2. The first device returns a positive IOS XE identity.
3. Its ARP command succeeds. The first MAC command reports unsupported syntax, so the engine tries the second defined alternative.
4. LLDP reports `192.0.2.2`. The engine admits that candidate and records its origin.
5. The second device reports the first device as a neighbor. The queue suppresses that loop.
6. The unknown device stops after identification and remains unsupported.
7. Every accepted command capture is written with a byte length and SHA-256. The inspector exposes decoded text, raw stream, hex, fallback attempts, parsed facts, and queue events.

## What is implemented

| Boundary | Behavior |
|---|---|
| Scope | Explicit include networks; exclusions win; IPv4/IPv6 canonicalization; no implicit DNS resolution or subnet sweep |
| Work queue | Snapshot-scoped SQLite records, bounded device/depth budgets, concurrent workers, atomic claims, leases and attempt fencing |
| Restart | Durable task state; expired work can be reclaimed; identical completed runs open no new session; changed configuration cannot silently resume |
| Discovery | LLDP management addresses with provenance; duplicate/cycle handling; shortest-known-depth relaxation and accepted-observation re-expansion |
| Identification | Positive family signatures; unknown/conflicting identity remains explicit; recognition is separate from collection qualification |
| Command plan | Dependency validation, stable ordering, shared prerequisite identity, one active command per shell, ordered syntax fallback |
| SSH | Optional AsyncSSH; mandatory known-host verification; ambient SSH configuration, agent, and key discovery disabled |
| Terminal | Incremental UTF-8, common ANSI/backspace/carriage-return handling, exact learned prompt plus quiet period, split pager handling |
| Limits | Connect, idle, command and device deadlines; output and pager limits; bounded retries |
| Evidence | Byte-first capture; per-command durable writes, immutable attempt paths, content-derived device identity, frozen manifest and verification |
| Outcomes | `complete`, `partial`, `unsupported`, `failed`, and `cancelled` remain distinct; failure is not an empty table |
| Inspector | Fully offline HTML; search, status filters, raw/decoded/hex views, hashes, facts, neighbors and event history |

## Actual command scope

The initial unknown-address bootstrap sends `show version`. The engine does **not** claim this one command can identify every vendor. An unsupported or ambiguous result terminates collection explicitly.

After a positive Cisco IOS XE identity with a qualified 16.x/17.x version string:

| Feature | Ordered command alternatives |
|---|---|
| Identity | `show version` |
| ARP | `show ip arp` |
| MAC | `show mac-address` → `show mac address-table` |
| LLDP | `show lldp neighbors detail` |

Only an **unsupported-syntax** result permits the next command alternative. Authorization denial, timeout, disconnection, cancellation, or truncation does not. A failed or desynchronized shell stops further commands on that session.

`terminal length 0` is verified in the project evidence but is not sent by this release; the session reader handles the qualified pager patterns. Automatic enable-mode entry, context switching, and persistent configuration changes are not implemented.

IOS, IOS XR, and NX-OS have basic identity recognition only. **They do not have collection profiles.** ACI, FTD, controller APIs, Telnet, credential rotation, full VRF collection, complete topology/graph analysis, and broad vendor support are future work. `python -m atlas_collector capabilities` prints the exact boundary.

## Run a permitted live lab

Install the optional SSH dependency on the intended collector computer:

```bash
python -m pip install -e '.[ssh]'
```

The tested optional dependency set is recorded in [requirements-ssh-tested.txt](requirements-ssh-tested.txt). The engine has no cloud dependency. An offline target needs the appropriate Python and SSH wheels transferred beforehand; this repository does not bundle a Python runtime or Windows wheels.

Copy [examples/lab.json](examples/lab.json). Replace the documentation addresses with your authorized lab addresses and explicit CIDRs. Set a read-only username. Prepare a `known_hosts` file using fingerprints checked through a trusted process; the collector never accepts an unknown or changed key automatically. Paths in the JSON are relative to the configuration file.

Validate without opening a connection:

```bash
python -m atlas_collector plan --config examples/lab.json
```

Provide a password through the environment variable named by `password_env`, or use explicit `client_keys` paths. Do not place the password in the JSON. Then run:

```bash
python -m atlas_collector collect --config examples/lab.json --output runs/lab-001 --live
python -m atlas_collector verify --output runs/lab-001
python -m atlas_collector inspect --output runs/lab-001
```

On a restart, invoke the same command and output directory with the identical configuration. Expired attempts are eligible for bounded retry. A cancelled snapshot is terminal; use a new output directory for a new run. Run one collector process per output directory. The queue's claim transactions are independently tested across multiple database connections, but the entire application is not a distributed service.

**Exit codes:** `0` = complete/valid; `2` = completed with partial/unsupported/failed device coverage or cancellation; `1` = input/operational error or integrity failure; `130` = terminal interrupt outside managed collection handling.

## Evidence output

Each run writes:

- `run.json`: snapshot identity and configuration digest.
- `state.sqlite3`: queue, attempts, origins, retained neighbor observations, and event history.
- `artifacts/<snapshot>/<address-hash>/<attempt-token>/`: per-command raw `.bin` files, command metadata, and the accepted device document.
- `manifest.json`: file hashes, byte counts, snapshot outcome, and evidence mode.
- `report.json`: accepted device results and run history; hashed by the manifest.
- `index.html`: bounded offline inspection view of the report.

Raw data means **SSH application channel bytes after decryption**, including echo, pager, and prompt bytes. It is not a packet capture. The decoded view is a separate interpretation. Command errors and partial captures are retained. Interrupted/stale attempts can remain in the artifact store for inspection but do not become accepted device results.

The manifest detects changes relative to its recorded hashes. It is **not digitally signed** and cannot prove authenticity if an attacker can replace both evidence and manifest. The SQLite database and generated HTML are not themselves covered as immutable source evidence. Live captures may contain operational network data and stay under the selected output directory; they are ignored by Git.

## Validation and evidence

```bash
python -m unittest discover -s tests -v
python tools/check_repository.py
```

Without AsyncSSH, the SSH-dependent tests are explicitly skipped. Install `.[ssh]` to run them. **All six hosted CI jobs passed on Windows and Ubuntu with Python 3.11–3.13.** Each Ubuntu job passed 118 tests; each Windows job passed 117 and explicitly skipped one POSIX-only filesystem test. The release guard passed in every job. See the [verified CI run](https://github.com/tanveerahamed81/atlas-collection-engine/actions/runs/48577291452) and [docs/VALIDATION.md](docs/VALIDATION.md) for exact results, repaired findings, and the remaining hardware, packaged-app, and interactive-browser boundaries.

REA was actually executed: three new static passes over 15 selected recovered JS/TS files, with identities checked against the supplied project report. The original carrier named by that report is `ipf-discovery_8.2.0+329_amd64`; this is not a fresh audit of an 8.2.6 appliance. See [docs/REA-BEHAVIOR-CONTRACT.md](docs/REA-BEHAVIOR-CONTRACT.md), [docs/rea-run-receipts.json](docs/rea-run-receipts.json), and [docs/source-id-map.json](docs/source-id-map.json).

All implementation and fixtures in this repository are independently written. Recovered vendor source, appliance packages, full private REA records, client data, and credentials are excluded. The behavioral evidence supports the reconstruction; passing these tests does not establish proprietary-engine equivalence.

## Read next

- [Architecture and lifecycle](docs/ARCHITECTURE.md)
- [Behavior contracts and REA limitations](docs/REA-BEHAVIOR-CONTRACT.md)
- [Validation and repaired findings](docs/VALIDATION.md)
- [Qualification roadmap](docs/ROADMAP.md)
