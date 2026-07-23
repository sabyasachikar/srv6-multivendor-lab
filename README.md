# SRv6 Multivendor Lab

A hands-on, **traffic-verified** set of SRv6 labs built with [Containerlab](https://containerlab.dev).
Everything here was deployed on real vendor images and measured with live traffic, not
worked out on paper. The repo covers three things:

1. **SRv6 basics** on Nokia, Cisco and Juniper (IS-IS underlay, locators, End SIDs, ECMP).
2. **SRv6 L3VPN with TI-LFA** (End.DT4 / End.DT6 over an IPv6-only core, fast reroute).
3. **SR-MPLS to SRv6 zero-downtime migration** proofs of concept, done three ways:
   multivendor (Nokia + Cisco + Juniper), all-Cisco, and all-Nokia.

If you just want the findings, read the PoC documents under [`docs/`](docs). If you want to
run the labs yourself, start with [Prerequisites](#prerequisites) and
[Quick start](#quick-start).

![Topology](docs/diagrams/01-topology.svg)

---

## Contents

- [What you need](#prerequisites)
- [Quick start](#quick-start)
- [The labs](#the-labs)
- [Addressing and SID conventions](#addressing-and-sid-conventions)
- [Verifying and generating traffic](#verifying-and-generating-traffic)
- [Documentation and write-ups](#documentation-and-write-ups)
- [Repository layout](#repository-layout)
- [Important notes](#important-notes)

---

## Prerequisites

**Host.** A Linux server (tested on Rocky Linux 9). One host runs everything. The 4-node
basics labs are light; the 10-node migration labs want roughly **16 vCPU and 32 GB RAM**
to run comfortably.

**Containerlab + a container runtime.** Install both with the helper script:

```bash
bash scripts/install-containerlab.sh
```

Nokia SR-SIM runs happily under **podman**; the Cisco XRd labs run under Docker/podman but
need `fs.inotify.max_user_instances` raised to about 4000 per node, so bump it before
deploying ten of them:

```bash
sudo sysctl -w fs.inotify.max_user_instances=128000
```

**Vendor images and licenses (you supply these).** They are **not** in the repo and never
will be. Pull them from your own vendor accounts and load them into your local runtime:

| Vendor | Image used here | Notes |
|--------|-----------------|-------|
| Nokia | `nokia_srsim:25.7.R2` (type SR-1) | Needs a valid SR OS license file |
| Cisco | `xrd-control-plane:25.2.1` | Control-plane XRd |
| Juniper | `juniper_vmx:22.4R1.10` | vMX |

The Nokia labs expect a license file at the path referenced in the topology
(`/root/SRv6/license.txt` by default). **Put your own license there.** The `.gitignore`
blocks `*.lic`, `*.key`, `license.txt` and the containerlab runtime folders (`clab-*/`) so
licensed material and generated keys are never committed. Keep it that way.

---

## Quick start

Deploy a lab, then destroy it when you are done. Run these from the repo root.

```bash
# Lab 1: Nokia SRv6 basics (underlay + L3VPN + TI-LFA)
sudo containerlab deploy -t topology/srv6-basic-nokia.clab.yml

# ... work with the lab ...

# tear it down
sudo containerlab destroy -t topology/srv6-basic-nokia.clab.yml --cleanup
```

Swap the topology file for any other lab in the table below. `containerlab inspect -t <file>`
shows the running nodes and their management IPs, and you reach a device with
`ssh admin@<mgmt-ip>` (or `docker exec -it <node> ...`).

---

## The labs

Every lab is one `topology/*.clab.yml` file. They use separate management subnets so more
than one can run at a time.

| Lab | Topology file | Nodes | Mgmt subnet | What it demonstrates |
|-----|---------------|-------|-------------|----------------------|
| Nokia SRv6 basics (Lab 1) | `srv6-basic-nokia.clab.yml` | 4x Nokia + 2 CE | 172.20.21.0/24 | Underlay, locators/End SIDs, L3VPN, TI-LFA |
| Cisco SRv6 basics | `srv6-basic-cisco.clab.yml` | 4x Cisco + 2 CE | 172.20.22.0/24 | Same features on IOS-XR |
| Juniper SRv6 basics | `srv6-basic-juniper.clab.yml` | 4x Juniper + 2 CE | 172.20.23.0/24 | Same features on Junos vMX |
| Multivendor SRv6 (small) | `srv6-multivendor.clab.yml` | 1 each + CEs | 172.20.20.0/24 | Cross-vendor SRv6 interop, minimal |
| Multivendor migration (flat) | `srv6-multivendor-flat.clab.yml` | 10 mixed + 3 CE | 172.20.30.0/24 | SR-MPLS to SRv6 across 3 vendors |
| All-Cisco migration | `srv6-cisco-only.clab.yml` | 10x Cisco + 3 CE | 172.20.40.0/24 | Same migration, homogeneous IOS-XR |
| All-Nokia migration | `srv6-nokia-only.clab.yml` | 10x Nokia + 3 CE | 172.20.50.0/24 | Same migration, homogeneous SR OS |

The three migration labs share one flat 10-node layout (3 PEs, 6 P nodes, 1 route
reflector, one VPN) so the results are directly comparable. Read the PoCs for the full
step-by-step measurements.

Startup configs live under [`configs/`](configs), one folder per lab. The 10-node config
sets for the single-vendor migrations are produced by generator scripts you can re-run:

```bash
python3 configs/cisco-only/gen-cisco-only.py    # all-Cisco baseline + topology
python3 configs/nokia-only/gen-nokia.py         # all-Nokia baseline + topology
```

---

## Addressing and SID conventions

Consistent across the labs so the configs are easy to read:

- **Loopbacks:** `Rn = n.n.n.n/32`, route reflector `10.10.10.10/32` (migration labs). The
  basics labs use IPv6 loopbacks `2001::n/128`.
- **Core links:** `/30` as `10.a.b.0/30`.
- **SRv6 IPv6:** loopback `2001::n/128`, links `2001:db8:0:<ab>::/64`, per-node locator
  `2001:db8:e000:n::/64`.
- **SID structure:** block 48 | node 16 | function 20. Example End.DT4 service SID on R9:
  `2001:db8:e000:9:8000::`.
- **L3VPN:** VPRN / VRF `CUST-A`, route-target `target:65000:1`, customer sites
  `10.1.1.0/24`, `10.2.2.0/24`, `10.3.3.0/24`.

Full detail is in [`docs/02-sid-plan.md`](docs/02-sid-plan.md).

---

## Verifying and generating traffic

After a lab is up, confirm the control plane and push real traffic through it.

```bash
# data-plane validation (iperf between CE sites)
bash scripts/traffic/iperf-tests.sh

# TI-LFA failover timing on a link cut
bash scripts/traffic/tilfa-convergence.sh
```

The SR-SIM and XRd data planes are software forwarders (sub-Mbps), so treat throughput and
convergence numbers as indicative rather than hardware figures. What is real is the control
plane, the forwarding correctness, and the interop behaviour. The verification commands used
throughout are collected in [`docs/03-verification.md`](docs/03-verification.md) and
[`docs/08-packet-walk.md`](docs/08-packet-walk.md).

---

## Documentation and write-ups

The reasoning, measurements and diagrams live under [`docs/`](docs):

**Migration proofs of concept** (the main results):

- [`docs/multivendor-flat/POC-sr-mpls-to-srv6-migration.md`](docs/multivendor-flat/POC-sr-mpls-to-srv6-migration.md) - Nokia + Cisco + Juniper, the realistic case
- [`docs/cisco-only/POC-cisco-srv6-migration.md`](docs/cisco-only/POC-cisco-srv6-migration.md) - all-Cisco control, hitless end to end
- [`docs/nokia-only/POC-nokia-srv6-migration.md`](docs/nokia-only/POC-nokia-srv6-migration.md) - all-Nokia control, zero-downtime service cutover
- [`docs/migration/sr-to-srv6-migration.md`](docs/migration/sr-to-srv6-migration.md) - migration design and runbook

**Reference and setup:**

- [`docs/01-design.md`](docs/01-design.md) - lab design
- [`docs/02-sid-plan.md`](docs/02-sid-plan.md) - addressing and SID plan
- [`docs/04-requirements.md`](docs/04-requirements.md) - what you need and why
- [`docs/06-install-containerlab.md`](docs/06-install-containerlab.md) - install walkthrough
- [`docs/07-lab1-srv6-basic-nokia.md`](docs/07-lab1-srv6-basic-nokia.md) - Lab 1 step by step
- [`docs/diagrams/`](docs/diagrams) - packet-flow, TI-LFA, SID-anatomy and migration diagrams (SVG + PNG)

**Long-form:** the [`blog/`](blog) folder has narrative walkthroughs of each vendor and the
migration story.

### The migration result in one paragraph

The customer-service cutover from SR-MPLS to SRv6 is **hitless on a single vendor**: on
Cisco the ingress follows the egress SRv6 swap instantly once the underlay is dual-stacked
with multi-topology, and on Nokia a dual-RD make-before-break lets you withdraw MPLS and
fall straight onto a pre-installed SRv6 path (0 to 1 packet). The one thing that differs is
the underlay: Cisco carries SRv6 locators in IS-IS multi-topology (a free dual-stack), while
Nokia carries them in the native topology, so a real SRv6 underlay needs `ipv6-routing
native`, which re-runs the shared SPF once (near-hitless on hardware). In the multivendor
mix the cutover is gated by the least-capable node: Junos 22.4R1 lacks the RFC 8950 next-hop
encoding, and Cisco's per-VRF swap blackholes an MPLS-only peer through a shared route
reflector. None of the outages were caused by SRv6 itself.

---

## Repository layout

```
topology/    containerlab .clab.yml files, one per lab
configs/     startup configs per lab and per vendor, plus the config generators
docs/        design, SID plan, verification, the migration PoCs, and diagrams
scripts/     install helper and traffic / convergence tooling
blog/        long-form write-ups
```

Config folders map to the labs like this: `nokia-sros` / `cisco-iosxr` / `juniper-junos`
and `nokia-basic` back the basics labs, `ce-linux` holds the customer-host configs,
`mv-srmpls` / `mv-flat` / `mv-migration` back the multivendor migration, and `cisco-only` /
`nokia-only` back the single-vendor migrations.

---

## Important notes

- **These are software control-plane labs.** Absolute throughput and convergence timings are
  indicative, not representative of hardware. Control-plane behaviour, forwarding
  correctness and interop findings are real. Validate anything before applying it to a
  production network.
- **Bring your own images and licenses.** Vendor NOS images and the Nokia SR OS license are
  proprietary. Obtain them under your own license directly from the vendor and keep them out
  of git (the `.gitignore` already blocks the usual suspects).
