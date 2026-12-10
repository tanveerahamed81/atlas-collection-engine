"""Authored synthetic fixtures, not captured customer data or vendor source."""
from __future__ import annotations
from .config import Config
from .scope import Scope
from .transport import ReplaySession

VERSION = '''Cisco IOS XE Software, Version 17.09.04a
Cisco IOS Software [Cupertino], Catalyst L3 Switch Software, Version 17.9.4a
cisco C9300-24T (X86) processor with 1332015K/6147K bytes of memory.
Model Number                       : C9300-24T
'''
ARP = '''Protocol  Address          Age (min)  Hardware Addr   Type   Interface
Internet  192.0.2.10              2   0200.0000.0010  ARPA   Vlan10
Internet  192.0.2.11              -   0200.0000.0011  ARPA   Vlan10
'''
MAC = '''          Mac Address Table
-------------------------------------------
Vlan    Mac Address       Type        Ports
----    -----------       --------    -----
  10    0200.0000.0010     DYNAMIC     Gi1/0/1
  10    0200.0000.0011     DYNAMIC     Gi1/0/2
Total Mac Addresses for this criterion: 2
'''

def lldp(address, name='ATLAS-LAB-B'):
    return f'''------------------------------------------------
Local Intf: Gi1/0/24
Chassis id: 0200.0000.00bb
Port id: Gi1/0/24
Port Description: Synthetic lab uplink
System Name: {name}
System Capabilities: B,R
Enabled Capabilities: B,R
Management Addresses:
    IP: {address}
Total entries displayed: 1
'''


def fixtures():
    # Documentation-only addresses; replay never opens a socket.
    return {
        '192.0.2.1': {'show version': VERSION, 'show ip arp': ARP,
                      'show mac-address': "% Invalid input detected at '^' marker.\n",
                      'show mac address-table': MAC,
                      'show lldp neighbors detail': lldp('192.0.2.2')},
        '192.0.2.2': {'show version': VERSION, 'show ip arp': ARP.splitlines()[0] + '\n',
                      'show mac-address': "% Invalid input detected at '^' marker.\n",
                      'show mac address-table': MAC,
                      # A duplicate edge back to A demonstrates cycle control.
                      'show lldp neighbors detail': lldp('192.0.2.1', 'ATLAS-LAB-A')},
        '192.0.2.3': {'show version': 'ExampleOS release 3.1\nThis is a deliberately unsupported synthetic device.\n'},
    }


def demo_config():
    return Config(seeds=('192.0.2.1', '192.0.2.3'),
                  scope=Scope(('192.0.2.0/24',), max_devices=8, max_depth=3),
                  concurrency=2, lease_seconds=5, command_timeout=2, idle_timeout=1)


def session_factory(address):
    return ReplaySession(fixtures()[address], prompt='ATLAS-LAB#', command_timeout=2, idle_timeout=1)
