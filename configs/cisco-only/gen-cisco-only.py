#!/usr/bin/env python3
# Self-contained generator for the 10-node all-Cisco SR-MPLS L3VPN lab.
# Run from the lab root:  python3 gen-cisco-only.py
# Creates ./configs/cisco-only/r1..r10.cfg  and  ./topology/srv6-cisco-only.clab.yml
import os

nodes = {
 1: dict(loop="1.1.1.1", sid="0000.0000.0001.00", ifs=[(0,"10.1.2.1"),(1,"10.1.3.1")], pe=True, ce_if=2, gw="10.1.1.254"),
 2: dict(loop="2.2.2.2", sid="0000.0000.0002.00", ifs=[(0,"10.1.2.2"),(1,"10.2.4.1"),(2,"10.2.7.1"),(3,"10.2.10.1")]),
 3: dict(loop="3.3.3.3", sid="0000.0000.0003.00", ifs=[(0,"10.1.3.2"),(1,"10.3.4.1"),(2,"10.3.8.1")]),
 4: dict(loop="4.4.4.4", sid="0000.0000.0004.00", ifs=[(0,"10.2.4.2"),(1,"10.3.4.2"),(2,"10.4.5.1"),(3,"10.4.6.1")]),
 5: dict(loop="5.5.5.5", sid="0000.0000.0005.00", ifs=[(0,"10.4.5.2"),(1,"10.5.6.1"),(2,"10.5.7.1"),(3,"10.5.8.1")]),
 6: dict(loop="6.6.6.6", sid="0000.0000.0006.00", ifs=[(0,"10.4.6.2"),(1,"10.5.6.2")], pe=True, ce_if=2, gw="10.2.2.254"),
 7: dict(loop="7.7.7.7", sid="0000.0000.0007.00", ifs=[(0,"10.2.7.2"),(1,"10.5.7.2"),(2,"10.7.9.1"),(3,"10.7.10.1")]),
 8: dict(loop="8.8.8.8", sid="0000.0000.0008.00", ifs=[(0,"10.3.8.2"),(1,"10.5.8.2"),(2,"10.8.9.1")]),
 9: dict(loop="9.9.9.9", sid="0000.0000.0009.00", ifs=[(0,"10.7.9.2"),(1,"10.8.9.2")], pe=True, ce_if=2, gw="10.3.3.254"),
 10:dict(loop="10.10.10.10", sid="0000.0000.0010.00", ifs=[(0,"10.2.10.2"),(1,"10.7.10.2")], rr=True),
}

def cfg(n,d):
    L=[f"hostname R{n}",
       "username clab\n group root-lr\n group cisco-support\n secret clab@123\n!"]
    if d.get("pe"):
        L.append("vrf CUST-A\n address-family ipv4 unicast\n  import route-target\n   65000:1\n  !\n  export route-target\n   65000:1\n  !\n !\n!")
    L.append(f"interface Loopback0\n ipv4 address {d['loop']} 255.255.255.255\n!")
    for i,ip in d["ifs"]:
        L.append(f"interface GigabitEthernet0/0/0/{i}\n ipv4 address {ip} 255.255.255.252\n!")
    if d.get("pe"):
        L.append(f"interface GigabitEthernet0/0/0/{d['ce_if']}\n vrf CUST-A\n ipv4 address {d['gw']} 255.255.255.0\n!")
    L.append("segment-routing\n global-block 16000 23999\n!")
    isis=[f"router isis CORE\n is-type level-2-only\n net 49.0001.{d['sid']}\n address-family ipv4 unicast\n  metric-style wide\n  segment-routing mpls\n !",
          f" interface Loopback0\n  passive\n  address-family ipv4 unicast\n   prefix-sid index {n}\n  !\n !"]
    for i,ip in d["ifs"]:
        isis.append(f" interface GigabitEthernet0/0/0/{i}\n  point-to-point\n  address-family ipv4 unicast\n   metric 10\n  !\n !")
    isis.append("!")
    L.append("\n".join(isis))
    if d.get("pe"):
        L.append(f"router bgp 65000\n bgp router-id {d['loop']}\n address-family vpnv4 unicast\n !\n neighbor 10.10.10.10\n  remote-as 65000\n  update-source Loopback0\n  address-family vpnv4 unicast\n  !\n !\n vrf CUST-A\n  rd {d['loop']}:1\n  address-family ipv4 unicast\n   redistribute connected\n  !\n !\n!")
    if d.get("rr"):
        L.append("router bgp 65000\n bgp router-id 10.10.10.10\n address-family vpnv4 unicast\n !\n neighbor-group RRC\n  remote-as 65000\n  update-source Loopback0\n  address-family vpnv4 unicast\n   route-reflector-client\n  !\n !\n neighbor 1.1.1.1\n  use neighbor-group RRC\n !\n neighbor 6.6.6.6\n  use neighbor-group RRC\n !\n neighbor 9.9.9.9\n  use neighbor-group RRC\n !\n!")
    L.append("end")
    return "\n".join(L)+"\n"

CLAB = """name: srv6-cisco-only
mgmt:
  network: srv6co-mgmt
  ipv4-subnet: 172.20.40.0/24
topology:
  kinds:
    cisco_xrd:
      image: xrd-control-plane:25.2.1
    linux:
      image: ghcr.io/srl-labs/network-multitool:latest
  nodes:
{nodes}
    ce1: {{ kind: linux, mgmt-ipv4: 172.20.40.101, exec: ["ip addr add 10.1.1.1/24 dev eth1","ip route add 10.0.0.0/8 via 10.1.1.254"] }}
    ce2: {{ kind: linux, mgmt-ipv4: 172.20.40.102, exec: ["ip addr add 10.2.2.2/24 dev eth1","ip route add 10.0.0.0/8 via 10.2.2.254"] }}
    ce3: {{ kind: linux, mgmt-ipv4: 172.20.40.103, exec: ["ip addr add 10.3.3.3/24 dev eth1","ip route add 10.0.0.0/8 via 10.3.3.254"] }}
  links:
    - endpoints: ["r1:Gi0-0-0-0", "r2:Gi0-0-0-0"]
    - endpoints: ["r1:Gi0-0-0-1", "r3:Gi0-0-0-0"]
    - endpoints: ["r2:Gi0-0-0-1", "r4:Gi0-0-0-0"]
    - endpoints: ["r2:Gi0-0-0-2", "r7:Gi0-0-0-0"]
    - endpoints: ["r2:Gi0-0-0-3", "r10:Gi0-0-0-0"]
    - endpoints: ["r3:Gi0-0-0-1", "r4:Gi0-0-0-1"]
    - endpoints: ["r3:Gi0-0-0-2", "r8:Gi0-0-0-0"]
    - endpoints: ["r4:Gi0-0-0-2", "r5:Gi0-0-0-0"]
    - endpoints: ["r4:Gi0-0-0-3", "r6:Gi0-0-0-0"]
    - endpoints: ["r5:Gi0-0-0-1", "r6:Gi0-0-0-1"]
    - endpoints: ["r5:Gi0-0-0-2", "r7:Gi0-0-0-1"]
    - endpoints: ["r5:Gi0-0-0-3", "r8:Gi0-0-0-1"]
    - endpoints: ["r7:Gi0-0-0-2", "r9:Gi0-0-0-0"]
    - endpoints: ["r7:Gi0-0-0-3", "r10:Gi0-0-0-1"]
    - endpoints: ["r8:Gi0-0-0-2", "r9:Gi0-0-0-1"]
    - endpoints: ["ce1:eth1", "r1:Gi0-0-0-2"]
    - endpoints: ["ce2:eth1", "r6:Gi0-0-0-2"]
    - endpoints: ["ce3:eth1", "r9:Gi0-0-0-2"]
"""

def main():
    os.makedirs("configs/cisco-only", exist_ok=True)
    os.makedirs("topology", exist_ok=True)
    for n,d in nodes.items():
        open(f"configs/cisco-only/r{n}.cfg","w").write(cfg(n,d))
    nl="\n".join(f"    r{n}: {{ kind: cisco_xrd, mgmt-ipv4: 172.20.40.{10+n}, startup-config: ../configs/cisco-only/r{n}.cfg }}" for n in range(1,11))
    open("topology/srv6-cisco-only.clab.yml","w").write(CLAB.format(nodes=nl))
    print("Generated 10 configs in configs/cisco-only/ and topology/srv6-cisco-only.clab.yml")

if __name__=="__main__":
    main()
