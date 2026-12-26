# HAVEN-Multicast

[![Tests](https://github.com/vh2002/HAVEN-Multicast/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/vh2002/HAVEN-Multicast/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[Deutsch](docs/DE.md) · [UniFi deployment](docs/UNIFI.md) · [Testing](docs/TESTING.md) · [Releases](https://github.com/vh2002/HAVEN-Multicast/releases) · [Changelog](CHANGELOG.md)

**Forward a specific IPv4 multicast stream between VLANs using the Linux kernel.**
This project grew out of a home automation setup on a UniFi® Cloud Gateway Ultra (UCG-Ultra). Home Assistant and the lights were on separate VLANs. A client could send a LAN discovery request, yet the request never appeared on the IoT segment.

HAVEN-Multicast adds explicit source and group entries to the kernel multicast forwarding cache. One small Python process holds the routing socket open and checks the entries. It uses the standard library, iproute2 and optionally systemd. The kernel forwards the packets.

> [!WARNING]
> **Experimental, independent community project.** Root access and changes to multicast routing can interrupt IPTV, weaken VLAN isolation or cause loss of connectivity. Check device terms, warranty and recovery options before deployment. Have a backup and local access. Firmware and UniFi OS update persistence are **untested**. See [risk and support boundaries](#risk-and-support).

## What was observed

| Environment | Scope | Result |
| --- | --- | --- |
| Original HAVEN prototype on one UCG-Ultra, console firmware 6.0.19 | Local discovery from Home Assistant to a Govee H6076 in a different VLAN | Request seen on the IoT side, unicast response observed, light discovered |
| Same prototype | Service restart and ordinary console reboot | Service active and route present after both |
| Public package on a hosted Linux VM | Real packet flow in isolated networks, service lifecycle and configuration tests | [Reproducible tests](docs/TESTING.md) |
| Public package on that physical gateway | Exact release install and end-to-end rerun | Pending |
| Console OS or firmware upgrade, Network application update, factory reset | Persistence or automatic recovery | **Untested** |

The hardware observations concern the original HAVEN service. The published package includes additional validation, installation guards and a timed trial. [Test scope and limitations](docs/TESTING.md) distinguish those two versions.

## Example packet path

Addresses and bridge names below are fictional. Use the actual L3 interfaces and the source seen on your router.

```text
Home Assistant                  Linux gateway                      IoT light
192.0.2.42                br100               br110              198.51.100.8
     |                      |                    |                     |
     |--- UDP 4001 TTL 2 -->|-- (S,G) route ---->|--- UDP 4001 TTL 1 ->|
     |                      |                    |                     |
     |<----------------- unicast response to UDP 4002 -----------------|
     |------------------ unicast command to UDP 4003 ----------------->|
```

The discovery destination is `239.255.255.250`. A firewall allow rule alone does not install a multicast route. An mDNS proxy handles a different protocol. IGMP snooping governs delivery within a Layer 2 network. The [deployment guide](docs/UNIFI.md) explains how to check each part separately.

> [!IMPORTANT]
> Linux matches the source address **S** and multicast group **G** on the expected input interface. There is **no port filter** in an MFC entry. Other traffic, including SSDP on UDP 1900 from the same source to the same group, can cross too. Enforce least privilege separately and verify it before leaving a route enabled.

## Is this a good fit?

- You control the router between two VLANs, know the exact sender IPv4 address and group, and can restrict forwarding with a firewall.
- The request reaches the router with TTL greater than 1. No TTL rewriting, NAT, broadcast relaying or payload inspection is performed.
- Your interfaces are explicitly named `br` followed by digits. You have verified that each one faces the intended internal network.
- The default IPv4 multicast table is free. Check for IPTV, IGMP proxies, PIM and other multicast daemons first. This tool cannot share their socket.

For dynamic group membership, multiple routers or other interface layouts, evaluate an existing router feature or [SMCRoute](https://github.com/troglobit/smcroute). For mDNS, see the [gateway mDNS proxy](https://help.ui.com/hc/en-us/articles/12648701398807-UniFi-Gateway-Multicast-DNS-mDNS-Proxy). This project does not implement IPv6, Thread or Matter discovery.

## Try it safely

1. Read the [prerequisites, firewall example and recovery plan](docs/UNIFI.md). Download the source from a [tagged release](https://github.com/vh2002/HAVEN-Multicast/releases). Review it in a trusted directory.
2. Copy the example and **edit it**. Config validation works without root, raw sockets or access to the gateway.

```sh
cp routes.example.json routes.json
# Replace the source and bridge names in routes.json.
python3 -I -B haven_multicast.py routes.json --check-config
```

```json
{
  "routes": [
    {
      "source": "192.0.2.42",
      "group": "239.255.255.250",
      "in": "br100",
      "out": ["br110"]
    }
  ]
}
```

3. On the router, as root, run a **temporary** trial only after checking that no other process owns multicast routing. It ends automatically after three minutes or on Ctrl+C.

```sh
/usr/bin/python3 -I -B -u haven_multicast.py routes.json --seconds 180
```

4. In a second terminal, check `ip -4 mroute show` and capture on both bridges. Trigger fresh discovery. Confirm that the reply reaches the application and unwanted traffic stays blocked. Let the trial exit.
5. For a persistent systemd setup on a compatible gateway with `/data`, follow the [installation and rollback instructions](docs/UNIFI.md#install-the-service). Review the files first. The installer will refuse to replace an existing service or data directory.

## Project guide

| Resource | What it covers |
| --- | --- |
| [Gateway walkthrough](docs/UNIFI.md) | Interface selection, traffic policy, trial, installation, logs, updates and removal |
| [Deutsche Anleitung](docs/DE.md) | Einrichtung, Firewall, Diagnose und Wiederherstellung |
| [Configuration and internals](docs/DESIGN.md) | JSON format, packet selection, lifecycle, exit codes and limitations |
| [Test record](docs/TESTING.md) | Prototype observations, automated Linux checks and remaining gaps |
| [Security policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) | Reporting, redaction and local checks |

## Risk and support

This independent project is supplied **as is** under the [MIT License](LICENSE), without warranty or a promise of support, fitness, device compatibility or persistence. To the extent allowed by applicable law, the authors and contributors accept no liability for damage, loss of access, downtime, data loss or other consequences of using it. Mandatory legal rights remain unaffected.

Installing custom services on managed appliances may affect support or warranty and may conflict with device terms. Read the [manufacturer's terms](https://ui.com/eula/) and [SSH guidance](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH). Deploy only where authorized. This project packages its own code and configuration only.

UniFi® is a trademark of Ubiquiti Inc. in the United States and other countries. All other marks belong to their respective owners. Product names identify the example environment. This project has no affiliation with, endorsement by or support from Ubiquiti, Govee or Home Assistant.
