# Validation — Atlas Collection Engine 0.4.0

Date: 2026-12-10. This record separates executed validation from unqualified hardware or product claims.

## Executed local result

**336 tests passed, with zero failures, errors or skips**, on Linux with Python 3.12.16 and the installed optional SSH dependency set. Runtime: **12.244 seconds**. Package-file hashes were identical before and after the run. The detailed machine-readable record is [validation-0.4.0-results.json](validation-0.4.0-results.json).

| Suite | Tests |
|---|---:|
| CDP | 31 |
| Core adversarial behavior | 50 |
| Delivery | 5 |
| End-to-end engine, replay and real loopback SSH | 25 |
| Offline inspector and JavaScript helpers | 18 |
| Interfaces | 24 |
| Hardware inventory | 32 |
| Session preparation | 12 |
| Resume and implementation identity | 25 |
| Switchport parsing | 42 |
| Terminal framing | 26 |
| Transport | 13 |
| VLAN parsing | 33 |
| **Total** | **336** |

The real SSH integration binds to loopback and uses an isolated synthetic SSH server. It exercises host verification, authentication, ordered command execution, the new parsed rows, durable raw files, hashes, manifest sealing and inspector data. It does not contact a production device or establish Cisco hardware qualification.

## Independent review

An independent reviewer executed **59 parser probes and 17 replay/diagnostic-attribution checks**, all passing against stable package bytes. These are separate authored probes, not additional tests counted in the 336-test suite. [REVIEW-0.4.0.md](REVIEW-0.4.0.md) records findings, repairs, local measurements, source reconciliation and the final implementation identity.

Closed issues include compact symbolic ALL sets, duplicate-history scaling, redundant-range expansion, rejected name continuations, whole status tokens, retained rejection reasons and correct diagnostic-to-attempt attribution. The reviewer also checked explicit scope and field boundaries: operational mode does not establish configured mode, and VLAN brief does not establish port membership.

## Generated demo and artifact checks

The final offline demo completed with the expected CLI exit code **2**: two supported synthetic devices completed and one unknown device remained unsupported. The resulting snapshot is intentionally partial.

- 21 command records and 23 recorded attempts.
- 51 manifest entries verified with no integrity failures.
- Each supported device contains 2 switchport rows and 4 VLAN rows.
- Each supported device also retains interface, hardware inventory, ARP, MAC, LLDP and CDP observations.
- The generated inspector's complete JavaScript passed Node syntax verification. Display-helper tests cover incomplete/unknown lists and diagnostic attribution.
- The inspector uses embedded synthetic data and no external network requests. Interactive browser operation is not claimed as a completed qualification step.

The saved example is [examples/demo-inspector.html](../examples/demo-inspector.html). Its 98,091-byte artifact has SHA-256 `a76fe81c3387e433b47c30c2098c259d1c1aa5be8f0e4975d75615f44f161603`.

## Hosted CI

The existing workflow runs Python 3.11, 3.12 and 3.13 on Ubuntu and Windows with the optional SSH dependency installed. Hosted results for this release are pending publication and must be recorded before claiming they passed. The previous release's results do not qualify this code.

## Reproduce the checks

```bash
python -m pip install -e '.[ssh]'
python -m unittest discover -s tests -v
python tools/check_repository.py
python -m atlas_collector demo --output runs/demo-v040
python -m atlas_collector verify --output runs/demo-v040
```

The demo's exit code 2 is expected. On an operating system without POSIX rename replacement semantics, one filesystem fallback race test is intentionally skipped. Missing AsyncSSH causes SSH-dependent tests to skip, so install the optional dependency before comparing full results. Node is optional for running the collector but required for the JavaScript helper checks.

## Limits

This is an engineering preview of the declared Cisco IOS XE subset. No live hardware matrix, complete proprietary-engine parity, full interface/VLAN relationship model, configured switchport-mode reconstruction, complete topology/packet-path engine, production-scale capacity result or packaged Windows executable is established. Manifest hashes are unsigned integrity checks. REA evidence remains scoped, static and partly unknown; see [REA-SWITCHPORT-VLANS.md](REA-SWITCHPORT-VLANS.md).
