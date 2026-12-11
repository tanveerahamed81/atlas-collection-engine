"""Original synthetic IOS XR fixtures. No appliance or customer captures.

These responses exercise the bounded XR grammar through the real collector.
They establish replay behavior, not hardware or release-family qualification.
"""
from __future__ import annotations

from .config import Config
from .scope import Scope
from .transport import ReplaySession

TIMESTAMP = 'Fri Dec 11 03:00:00.000 UTC'
PROMPT = 'RP/0/RP0/CPU0:ATLAS-XR#'
VERSION = f'''{TIMESTAMP}
Cisco IOS XR Software, Version 7.8.2
cisco ASR-9001 processor with synthetic memory description
'''

INTERFACES = f'''{TIMESTAMP}
TenGigE0/0/0/0 is up, line protocol is up
  Description: Synthetic XR discovery uplink
  Hardware is TenGigE, address is 0200.0000.0101
  MTU 1500 bytes, BW 10000000 Kbit
  Full-duplex, 10000Mb/s
  120 packets input, 9600 bytes, 2 total input drops
  100 packets output, 8000 bytes, 3 total output drops
  1 input errors
  0 output errors
  Received 1 broadcast packets, 2 multicast packets
  Output 3 broadcast packets, 4 multicast packets
Bundle-Ether10 is up, line protocol is up
  Description: Synthetic bundle; counters not observed
  MTU 1500 bytes, BW 20000000 Kbit
MgmtEth0/RSP0/CPU0/0 is administratively down, line protocol is down
  Description: Explicit shutdown; media and counters not observed
'''

INVENTORY = f'''{TIMESTAMP}
NAME: "Rack 0", DESCR: "Synthetic XR chassis"
PID: ASR-9001, VID: V01, SN: SYNTHETIC-XR-CHASSIS-01

NAME: "0/RP0/CPU0", DESCR: "Synthetic route processor"
PID: SYNTHETIC-RP, VID: V01, SN: SYNTHETIC-XR-RP-01

NAME: "TenGigE0/0/0/0", DESCR: "Synthetic transceiver; serial not observed"
PID: SFP-10G-SR, VID: , SN:
'''


def lldp(address, name='ATLAS-XR-B'):
    return f'''{TIMESTAMP}
Local Interface: TenGigE0/0/0/0
Chassis id: 0200.0000.01bb
Port id: TenGigE0/0/0/0
System Name: {name}
Management Addresses:
  IPv4 address: {address}
Total entries displayed: 1
'''


def cdp(address, name='ATLAS-XR-B'):
    return f'''{TIMESTAMP}
Device ID: {name}
Entry address(es):
  IPv4 address: {address}
Platform: cisco synthetic, Capabilities: Router
Interface: TenGigE 0/0/0/0
Port ID (outgoing port): TenGigE 0/0/0/0
'''


def fixtures():
    result = {}
    for address, peer, peer_name, serial_suffix in (
        ('192.0.2.1', '192.0.2.2', 'ATLAS-XR-B', '01'),
        ('192.0.2.2', '192.0.2.1', 'ATLAS-XR-A', '02'),
    ):
        result[address] = {
            'show version': VERSION,
            'terminal length 0': TIMESTAMP + '\n',
            'show lldp neighbors detail': lldp(peer, peer_name),
            'show cdp neighbors detail': cdp(peer, peer_name),
            'show interface': INTERFACES,
            'show inventory all': INVENTORY.replace('-01', '-' + serial_suffix),
        }
    result['192.0.2.3'] = {
        'show version': 'ExampleOS release 3.1\nDeliberately unsupported synthetic device.\n'
    }
    return result


def demo_config(*, collect_vrf_routes=False):
    return Config(seeds=('192.0.2.1', '192.0.2.3'),
                  scope=Scope(('192.0.2.0/24',), max_devices=8, max_depth=3),
                  concurrency=2, lease_seconds=5, command_timeout=2, idle_timeout=1,
                  collect_vrf_routes=collect_vrf_routes)


def session_factory(address):
    return ReplaySession(fixtures()[address], prompt=PROMPT,
                         command_timeout=2, idle_timeout=1)
