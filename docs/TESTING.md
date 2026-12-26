# Test record and reproduction

[Overview](../README.md) · [Current checks](https://github.com/vh2002/HAVEN-Multicast/actions/workflows/test.yml) · [Deployment](UNIFI.md)

## Field record · 2026-12-26

This is a record of the original HAVEN prototype in a single installation. The deployment context was a UniFi® Cloud Gateway Ultra (UCG-Ultra, console firmware 6.0.19), Home Assistant on a server VLAN, and a Govee H6076 with LAN control enabled on an IoT VLAN. The published package changes the installer, validation and lifecycle options. It has not been installed on that physical gateway as part of this release.

| Check on the original project | Observation | Limit |
| --- | --- | --- |
| Temporary source/group entry | Matching route visible from the controller bridge to the IoT bridge | One source and group |
| Discovery traffic | Original source retained, UDP 4001 to 239.255.255.250, TTL 2 at ingress and 1 at egress | Single routed hop |
| Return path | Lamp replied by unicast to UDP 4002 using changing source ports | No claim about every model |
| Application | Govee lights local listed the H6076 as one device and one entity | Discovery only. No exhaustive testing of commands, scenes or effects |
| Restart of the original systemd service | Service active and matching route present | No application retest recorded for that event |
| Ordinary gateway reboot | Original service started automatically and matching route returned | No new discovery capture after reboot |

The observations describe HAVEN's use of the Linux networking interface. They provide no benchmark, evaluation of proprietary controller features, certification or vendor compatibility guarantee. No vendor software, screenshots, real device identifiers, private addresses or raw capture files are included.

## Public package

The [initial Linux integration run](https://github.com/vh2002/HAVEN-Multicast/actions/runs/51999879831) checks actual packet forwarding. The [extended run](https://github.com/vh2002/HAVEN-Multicast/actions/runs/52000005398) also exercises the systemd installer. Check the workflow associated with a specific commit for later results.

| Layer | What the test asserts |
| --- | --- |
| Python tests | Configuration validation, duplicate keys, VIF limits, route matching, interface changes, socket options, busy owners and cleanup after failures |
| C header comparison | Structure sizes, relevant offsets and socket option values against local Linux UAPI headers |
| Static validation | Shell syntax, example config, systemd unit verification and release checksums when provided |
| Isolated network | Three Linux network namespaces, two bridges and two veth pairs. Synthetic UDP datagrams exercise sender selection, rejection of TTL 1, TTL 2 to 1, source preservation, unicast return and removal. A second owner must exit 75. |
| Installer | Fresh GitHub-hosted VM with a temporary network namespace for the service. Invalid input rejected, real systemd start and enable, duplicate install refused, service restart, uninstall, config retained, restore and second uninstall. |

The VM uses synthetic addresses and a systemd namespace override for isolation. It has no physical Wi-Fi AP, smart light, vendor controller or production firewall. The installer check does not reboot the VM.

## Reproduce

Run `make test` from a checkout for Python and shell checks. `make verify` also requires a C compiler, Linux userspace headers and systemd-analyze. On a disposable Linux VM with unshare, nsenter, iproute2, sysctl, bridge/veth support and appropriate privileges, run `sudo make lab` for the separate packet test. Avoid running integration tests on a production appliance.

Pull requests run the unprivileged checks. Pushes to main and manual runs on GitHub-hosted VMs also exercise kernel forwarding and systemd. The workflow token has read-only contents permission. The installer harness is limited to disposable hosted runners.

## Open test matrix

- Exact tagged package on a physical UCG-Ultra, including a fresh discovery capture and bidirectional application check after a normal reboot.
- **UniFi OS or UCG console firmware upgrade.** Persistence, interface allocation and restore after a real update remain unknown.
- Separate Network application update, factory reset, managed reprovisioning and recovery from unexpected power loss.
- Other gateway models, Python/kernel combinations, Wi-Fi multicast filtering, long-term use, multiple controllers and multi-output routes on physical devices.

Report the specific version and test event separately. A unit start, a resolved route and an observed reply answer different questions. Never post raw logs or sensitive network information. See [Contributing](../CONTRIBUTING.md).
