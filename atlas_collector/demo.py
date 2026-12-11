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

INTERFACES = '''GigabitEthernet1/0/1 is up, line protocol is up (connected)
  Hardware is Gigabit Ethernet, address is 0200.0000.0001 (bia 0200.0000.0001)
  Description: Synthetic access port
  MTU 1500 bytes, BW 1000000 Kbit/sec, DLY 10 usec,
  Full-duplex, 1000Mb/s, media type is 10/100/1000BaseTX
  Input queue: 0/2000/0/0 (size/max/drops/flushes); Total output drops: 7
     100 packets input, 8000 bytes, 0 no buffer
     2 input errors, 1 CRC, 0 frame, 0 overrun, 1 ignored
     70 packets output, 5000 bytes, 0 underruns
     3 output errors, 0 collisions, 1 interface resets
GigabitEthernet1/0/24 is up, line protocol is up (connected)
  Description: Synthetic discovery uplink
  MTU 1500 bytes, BW 1000000 Kbit/sec, DLY 10 usec,
  Full-duplex, 1000Mb/s, media type is 10/100/1000BaseTX
Vlan10 is administratively down, line protocol is down
  Description: Explicit shutdown; counters not observed
'''

# Authored output shapes for the distinct Layer 3 command. A missing VRF
# marker stays unknown; an unnumbered borrowed reference is not an owned IP.
IP_INTERFACES = '''GigabitEthernet1/0/1 is up, line protocol is up
  Internet protocol processing disabled
GigabitEthernet1/0/24 is up, line protocol is up
  Internet address is 192.0.2.1/24
Vlan10 is administratively down, line protocol is down
  Internet address is 198.51.100.1 255.255.255.0
  Secondary address 203.0.113.1/24
  VPN Routing/Forwarding "BLUE"
Loopback0 is up, line protocol is up
  Internet address is 192.0.2.200/32
  VPN Routing/Forwarding "UNDERLAY"
Tunnel0 is up, line protocol is up
  Interface is unnumbered. Using address of Loopback0 (192.0.2.200)
  VPN Routing/Forwarding "BLUE"
  Tunnel VPN Routing/Forwarding "UNDERLAY"
'''

INVENTORY = '''NAME: "Switch 1", DESCR: "Synthetic C9300-24T chassis"
PID: C9300-24T, VID: V01, SN: SYNTHETIC-CHASSIS-01

NAME: "Switch 1 - Power Supply A", DESCR: "Synthetic power supply"
PID: PWR-C1-350WAC, VID: V02, SN: SYNTHETIC-PSU-01

NAME: "Te1/1/1", DESCR: "Synthetic optical transceiver; serial unavailable"
PID: SFP-10G-SR, VID: , SN:
'''

# Original synthetic observations. These fields do not assert configured mode
# or a complete interface-to-VLAN membership map.
SWITCHPORT = '''Name: Gi1/0/1
Operational Mode: static access
Operational Trunking Encapsulation: native
Access Mode VLAN: 10 (USERS)
Trunking Native Mode VLAN: 1 (default)
Voice VLAN: 20 (VOICE)
Trunking VLANs Enabled: ALL

Name: Gi1/0/24
Operational Mode: trunk
Operational Trunking Encapsulation: dot1q
Access Mode VLAN: 1 (default)
Trunking Native Mode VLAN: 1 (default)
Trunking VLANs Enabled: 1,10,20,30
'''

VLANS = '''VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi1/0/2
10   USERS                            active    Gi1/0/1
20   VOICE                            active
30   SERVERS                          active
'''

# Original authored routing observations; all addresses are documentation ranges.
# The default RIB and the VRF inventory are separate command observations.
ROUTES = '''Codes: L - local, C - connected, S - static, O - OSPF
Gateway of last resort is 192.0.2.1 to network 0.0.0.0

S* 0.0.0.0/0 [1/0] via 192.0.2.1
C 192.0.2.0/24 is directly connected, GigabitEthernet0/0
L 192.0.2.10/32 is directly connected, GigabitEthernet0/0
O 198.51.100.0/24 [110/20] via 192.0.2.2, 00:03:12, GigabitEthernet0/0
                     [110/20] via 192.0.2.3, 00:03:12, GigabitEthernet0/0
O E2 203.0.113.0/24
       [110/40] via 192.0.2.4, 00:01:02, GigabitEthernet0/0
'''

VRFS = '''VRF BLUE (VRF Id = 11); default RD 64512:11
  Interfaces:
    GigabitEthernet1/0/1 GigabitEthernet1/0/2.110
Address family IPV4 Unicast (Table ID = 11):
  Import VPN route-target communities
    RT:64512:110
  Export VPN route-target communities
    RT:64512:111
Address family IPV6 Unicast (Table ID = 12):
  Import VPN route-target communities
    RT:64512:610
VRF GREEN (VRF Id = 12); default RD 64512:12
  Interfaces:
    Vlan120
Address family IPV4 Unicast (Table ID = 13):
  Export VPN route-target communities
    RT:64512:120
'''

# Separate authored command responses deliberately share a prefix with each
# other and the default RIB. No route is merged across these namespaces.
ROUTES_BLUE = '''Routing Table: BLUE
Codes: C - connected, O - OSPF
Gateway of last resort is not set

C 192.0.2.0/24 is directly connected, GigabitEthernet1/0/1
O 198.51.100.0/24 [110/20] via 192.0.2.2, 00:03:12, GigabitEthernet1/0/1
                     [110/20] via 192.0.2.3, 00:03:12, GigabitEthernet1/0/1
'''

ROUTES_GREEN = '''Routing Table: GREEN
Codes: C - connected, S - static
Gateway of last resort is not set

C 192.0.2.0/24 is directly connected, Vlan120
S 198.51.100.0/24 [1/0] via 192.0.2.4, Vlan120
'''


def cdp(address, name='ATLAS-LAB-B'):
    return f'''-------------------------
Device ID: {name}
Entry address(es):
  IP address: {address}
Platform: cisco C9300-24T, Capabilities: Switch IGMP
Interface: GigabitEthernet1/0/24, Port ID (outgoing port): GigabitEthernet1/0/24
Holdtime : 130 sec

Version :
Cisco IOS XE Software, Version 17.09.04a

advertisement version: 2
Management address(es):
  IP address: {address}
Total cdp entries displayed : 1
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
        '192.0.2.1': {'show version': VERSION, 'terminal length 0': '', 'show ip arp': ARP,
                      'show mac-address': "% Invalid input detected at '^' marker.\n",
                      'show mac address-table': MAC,
                      'show lldp neighbors detail': lldp('192.0.2.2'),
                      'show interfaces': INTERFACES,
                      'show ip interface': IP_INTERFACES,
                      'show cdp neighbors detail': cdp('192.0.2.2'),
                      'show inventory': INVENTORY,
                      'show interface switchport': SWITCHPORT,
                      'show vlan brief': VLANS,
                      'show vrf detail': VRFS,
                      'show ip route': ROUTES,
                      'show ip route vrf BLUE': ROUTES_BLUE,
                      'show ip route vrf GREEN': ROUTES_GREEN},
        '192.0.2.2': {'show version': VERSION, 'terminal length 0': '', 'show ip arp': ARP.splitlines()[0] + '\n',
                      'show mac-address': "% Invalid input detected at '^' marker.\n",
                      'show mac address-table': MAC,
                      # A duplicate edge back to A demonstrates cycle control.
                      'show lldp neighbors detail': lldp('192.0.2.1', 'ATLAS-LAB-A'),
                      'show interfaces': INTERFACES,
                      'show ip interface': IP_INTERFACES.replace('192.0.2.1/24', '192.0.2.2/24'),
                      'show cdp neighbors detail': cdp('192.0.2.1', 'ATLAS-LAB-A'),
                      'show inventory': INVENTORY.replace('SYNTHETIC-CHASSIS-01', 'SYNTHETIC-CHASSIS-02').replace('SYNTHETIC-PSU-01', 'SYNTHETIC-PSU-02'),
                      'show interface switchport': SWITCHPORT,
                      'show vlan brief': VLANS,
                      'show vrf detail': VRFS,
                      'show ip route': ROUTES,
                      'show ip route vrf BLUE': ROUTES_BLUE,
                      'show ip route vrf GREEN': ROUTES_GREEN},
        '192.0.2.3': {'show version': 'ExampleOS release 3.1\nThis is a deliberately unsupported synthetic device.\n'},
    }


def demo_config(*, collect_vrf_routes=False):
    return Config(seeds=('192.0.2.1', '192.0.2.3'),
                  scope=Scope(('192.0.2.0/24',), max_devices=8, max_depth=3),
                  concurrency=2, lease_seconds=5, command_timeout=2, idle_timeout=1,
                  collect_vrf_routes=collect_vrf_routes)


def session_factory(address):
    return ReplaySession(fixtures()[address], prompt='ATLAS-LAB#', command_timeout=2, idle_timeout=1)
