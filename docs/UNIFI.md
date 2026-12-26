# Inter-VLAN discovery on a UniFi gateway

[Overview](../README.md) · [Deutsch](DE.md) · [Test record](TESTING.md) · [Configuration](DESIGN.md)

This guide uses the UCG-Ultra as a deployment example for an independent Linux service. It assumes an experienced administrator and a recoverable, non-critical network. Appliance layouts and policies can change between versions. Check for an appropriate native feature first. If installing a custom service is outside your authorization, choose a supported alternative.

## Before changing anything

- Read the [device terms](https://ui.com/eula/) and [vendor guidance](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH). SSH and third-party system modifications can affect support, warranty and remote access.
- Take a current console backup. Save custom files separately and securely off the appliance. Arrange local recovery access and a maintenance window. Keep an existing management session open.
- Confirm that the gateway actually routes both VLANs. If a separate Layer 3 switch routes them, a service on the gateway may never see the request.
- Require Linux IPv4 multicast routing, raw IGMP sockets, iproute2 and Python 3 (target 3.9+). Installation additionally needs a running systemd, GNU core utilities, a real root-owned `/data` directory without group/world write access and a writable `/etc/systemd/system`. No packages are installed.
- Check that the normal IPv4 paths and firewall policy permit the intended unicast exchanges. Reserve the controller IP. A DHCP change breaks the source match.

Run these read-only checks on the router as administrator.

```sh
ip -br -4 addr
ip -4 route get 192.0.2.42
ip -4 route get 198.51.100.8
ip -4 mroute show
cat /proc/net/ip_mr_vif
command -v ip
/usr/bin/python3 --version
systemctl --version
systemctl cat haven-multicast.service
ls -ld /data /etc/systemd/system
```

Replace both example addresses first. A missing HAVEN unit is expected on a new install. If the multicast table already has an owner, **stop here**. Check any active IPTV, IGMP proxy, multicast routing or vendor services. Empty output alone does not prove that the routing socket is free. Do not disable other services to force this tool to start.

When available, `zcat /proc/config.gz | grep -E 'CONFIG_IP_(MULTICAST|MROUTE|PIMSM)'` shows kernel features. Static entries use `CONFIG_IP_MULTICAST` and `CONFIG_IP_MROUTE`. No PIM daemon, PIM rendezvous point or manual `mc_forwarding` sysctl change is required. A missing config archive is inconclusive.

## Isolate the failure

Enable LAN control in the Govee app on a compatible device. Start [Govee lights local](https://www.home-assistant.io/integrations/govee_light_local/) in Home Assistant. Look for an actual discovery packet, even if an existing light is already listed in the UI.

```sh
tcpdump -nvi br100 'udp and dst host 239.255.255.250 and dst port 4001'
tcpdump -nvi br110 'udp and (port 4001 or port 4002 or port 4003)'
```

Run each capture in a separate session, substituting your actual interfaces. Stop with Ctrl+C. Prefer narrow, header-only output. Do not publish raw captures.

| What you see | Next check |
| --- | --- |
| No request at the source bridge | Controller network selection, container address, LAN control and correct VLAN |
| Request arrives with TTL 1 | It cannot cross another routed hop. Use a supported local integration or put the controller on the receiving segment. |
| TTL at least 2, no packet at the destination bridge | Check the multicast route, ingress name, real source and forwarding policy |
| Request at destination bridge, no device reply | Verify device LAN support, VLAN assignment, Wi-Fi isolation, IGMP membership, snooping and multicast filtering |
| Reply on IoT side only | Check unicast routing, return-policy counters and host firewall |
| Reply reaches the server, no light | Inspect application logs and UDP 4002 socket ownership. Retry discovery rather than trusting cached state. |

A packet appearing on a physical interface, a VLAN subinterface and its bridge can be one request seen at several layers. Compare the L3 bridges. A multicast route can be present without proving delivery to a Wi-Fi client.

## Firewall policy for the example

Use your own zone mappings. Source and destination zones can both be Internal. Scope each rule to the relevant networks and addresses. A multicast destination is the group address, not the IoT subnet. Verify which rule actually matches on your gateway using counters and captures. Do not assume a zone label alone is sufficient.

| Purpose | From | Destination | Protocol and destination port |
| --- | --- | --- | --- |
| Discovery forwarded from br100 to br110 | Controller 192.0.2.42 | 239.255.255.250 | UDP 4001 |
| Discovery and status response | Light 198.51.100.8 | Controller 192.0.2.42 | UDP 4002 |
| Device commands and requests | Controller 192.0.2.42 | Light 198.51.100.8 | UDP 4003 |

The light can use varying source ports. A unicast response to a multicast query may require an explicit rule even with a stateful firewall. Allow only known lights, ideally using reservations. Place specific exceptions ahead of the relevant deny rules. Ensure other forwarded traffic to the same group, including UDP 1900, stays blocked unless intentionally permitted. Confirm that existing broad rules do not supersede this policy. No WAN port forwarding is required.

**Do not install an unrestricted multicast allow rule.** If the platform cannot enforce the boundary you need, do not deploy this route. The software makes no firewall, switch or access point changes. Review [Govee LAN control](https://app-h5.govee.com/user-manual/wlan-guide) for the application protocol.

## Trial without installation

Download a [release](https://github.com/vh2002/HAVEN-Multicast/releases) to a trusted workstation. Inspect the source and verify the release checksums. Transfer the reviewed directory to a private, root-controlled location on the router through your normal secure administration channel. Avoid shared writable directories or executing downloaded input through a shell pipeline.

Check the files from the extracted directory with `sha256sum -c SHA256SUMS` on Linux or `shasum -a 256 -c SHA256SUMS` on macOS before executing them. Verify the digest of `SHA256SUMS` against the release notes using `sha256sum SHA256SUMS` or `shasum -a 256 SHA256SUMS`. These checks detect unintended file changes. They do not replace source review or authenticate a compromised release.

From the extracted directory, prepare a local config. The example uses documentation-only addresses.

```sh
umask 077
cp routes.example.json routes.json
# Edit routes.json with a trusted editor before proceeding.
/usr/bin/python3 -I -B haven_multicast.py routes.json --check-config
/usr/bin/python3 -I -B -u haven_multicast.py routes.json --seconds 180
```

The last command needs root and runs in the foreground. In another session, check `ip -4 mroute show`. With the illustrative addresses the relevant line should resemble this synthetic example.

```text
(192.0.2.42,239.255.255.250) Iif: br100 Oifs: br110 State: resolved
```

Repeat discovery and compare both captures. A request arriving with TTL 2 should leave with TTL 1 and the original source address. Confirm the application sees the response. Verify that other senders and unauthorized ports remain isolated. End the trial with Ctrl+C or let it time out. Confirm the entry disappears before installing.

## Install the service

Use a root shell in the reviewed release directory. Confirm `routes.json` is your edited configuration. These commands create files and start routing immediately.

```sh
sh install.sh install ./routes.json
sh install.sh status
journalctl -u haven-multicast.service -b -n 40 --no-pager
systemctl is-enabled haven-multicast.service
```

The installer stages the program, installer, unit template and configuration under `/data/haven-multicast`. It writes the active unit under `/etc/systemd/system`. It checks startup before enabling the unit. A successful command is a starting point. Verify the journal, route and discovery again. If interrupted after staging, inspect both locations before retrying. It never silently replaces an existing directory or unit.

**Earlier prototype users:** leave a working installation in place until you have a backup and a migration window. The public installer deliberately rejects the old marker. Do not mix the install scripts. Use the original uninstaller for that installation and move its retained directory to a private backup before a fresh install. Only carry over a reviewed configuration.

### Change a route

Back up the active configuration off-device. Edit a separate private copy with root ownership. Validate it first. To replace the active file, use a temporary name in the same directory and restart only this unit.

```sh
base=/data/haven-multicast
/usr/bin/python3 -I -B "$base/haven_multicast.py" ./routes.json --check-config &&
  install -m 0600 ./routes.json "$base/routes.json.new" &&
  mv -f "$base/routes.json.new" "$base/routes.json" &&
  systemctl restart haven-multicast.service
sh "$base/install.sh" status
```

If a change fails, repeat with the known-good copy. Verify a fresh request and response. The daemon reads configuration at startup only.

## Reboot and update plan

An ordinary reboot and a console firmware upgrade are separate events. **No console firmware upgrade or Network application update was tested.** Do not assume a controller backup includes your custom files. A firmware change can replace the unit, dependencies, storage layout, interface names or feature set.

1. Before maintenance, save the release, configuration and checksum file off-device. Record bridge names, route, unit status and firewall policy privately. Verify console recovery access.
2. Consider uninstalling the unit before a firmware upgrade to avoid an unexpected conflict during boot. The uninstall command retains its data. This temporarily interrupts discovery.
3. After the upgrade, inspect the new system and vendor multicast capabilities. Recheck Python, iproute2, kernel support, ownership, file integrity, interfaces, firewall and any competing service. Do not restore an incompatible service.
4. If the unit is intact, inspect it and the current boot log. If only the unit is missing and the public package under `/data` is intact and trusted, use the restore command below. If the data is missing, perform a fresh reviewed installation with your backup.
5. Check packet delivery and isolation again. A new native feature may make the custom service unnecessary.

```sh
systemctl status haven-multicast.service --no-pager -l
journalctl -u haven-multicast.service -b --no-pager -n 40
ip -4 mroute show
```

Only for a missing unit and a verified retained installation, run `sh /data/haven-multicast/install.sh restore`. This starts and enables it. There is no automatic update hook or self-reinstallation.

## Stop, roll back or upgrade HAVEN

To pause forwarding immediately, run `systemctl stop haven-multicast.service`. This leaves the current enablement unchanged. For removal, run the matching installed script.

```sh
sh /data/haven-multicast/install.sh uninstall
ip -4 mroute show
```

Verify that the matching entry is gone. Revert any manual firewall exceptions you added if no longer needed. Uninstall retains the data directory for recovery. It refuses to delete a changed unit. If anything differs, inspect the actual paths and contents before taking manual action.

For a new HAVEN version, save the previous version and config, uninstall it, and move its retained directory to a **new, unused, private** backup path. Start with a fresh checkout, review the changelog and repeat the timed trial. To revert, uninstall the new version, move its retained data aside and restore the previous trusted directory with its matching installer. Never run old scripts blindly after a firmware change.
