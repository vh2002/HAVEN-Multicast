# Configuration and internals

[Overview](../README.md) · [Deployment](UNIFI.md) · [Tests](TESTING.md)

## Data model

A UTF-8 JSON object has one key, `routes`, containing at least one route. Duplicate keys, missing fields and unknown fields (including `port`) are errors. See the [single-route example](../routes.example.json).

| Field | Type | Constraints |
| --- | --- | --- |
| `source` | string | A single unicast IPv4 address. No CIDR, wildcard, loopback, zero network, link-local, multicast or reserved address. Verify host vs. subnet broadcast yourself. |
| `group` | string | One administratively scoped IPv4 group in `239.0.0.0/8`. Respect the scope boundaries of your network. |
| `in` | string | One actual ingress interface, named `br` followed by digits. |
| `out` | array of strings | One or more unique output interfaces, distinct from input. Same naming rules. |

Each pair of source and group must be unique. For fan-out use a single output list. The total limit is 32 distinct interfaces across all entries. A name match cannot tell whether an interface is internal. Confirm that no WAN or untrusted segment is selected.

```json
{
  "routes": [
    {
      "source": "192.0.2.42",
      "group": "239.255.255.250",
      "in": "br100",
      "out": ["br110", "br120"]
    },
    {
      "source": "198.51.100.8",
      "group": "239.10.11.12",
      "in": "br110",
      "out": ["br100"]
    }
  ]
}
```

The second entry is an independent example for a different group. No reverse multicast entry is needed for Govee unicast replies. Use only the routes you need. Documentation networks are defined by [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737). See [RFC 2365](https://www.rfc-editor.org/rfc/rfc2365) for multicast scope.

## Runtime

1. Validate the entire configuration. Resolve all interface indexes before opening the multicast routing socket.
2. Open one raw IPv4 IGMP socket and acquire the default multicast table with `MRT_INIT`. A busy table is left alone. There is no daemon takeover, alternate table selection or automatic coordination with IPTV.
3. Add a virtual interface (VIF) for each configured bridge using `MRT_ADD_VIF` and `VIFF_USE_IFINDEX`. For each pair install one multicast forwarding cache (MFC) entry with `MRT_ADD_MFC`. Each selected output gets a TTL threshold of 1.
4. Linux handles the data path. For example, an incoming TTL of 2 becomes 1 after one routed hop. The process neither rewrites packets nor relays broadcasts. It drains kernel messages without learning new routes, advertising group membership or running PIM.
5. Check the interfaces and `ip -4 mroute show` at startup and every 15 seconds. Missing entries, changed output sets or changed interface indexes cause the process to exit so systemd can retry. Unknown entries, including unrelated `unresolved` lines, do not become routes.
6. On normal stop, SIGTERM, Ctrl+C or expiry, request `MRT_DONE` and close the owning socket. Partial programming failures trigger cleanup after successful acquisition. Check the table after stopping.

The health check parses single-line iproute2 output with `Iif:` and `Oifs:`. A different tool or output format may produce false failures. A successful check confirms the intended entry, not data delivery, Wi-Fi reachability or application health.

## Lifecycle and permissions

The program needs raw-socket and network-administration privileges. The systemd unit runs as root with `CAP_NET_RAW` and `CAP_NET_ADMIN` in the bounding set and `NoNewPrivileges=true`. These are powerful privileges. Protect the script, unit, configuration, parent directories and backups. Never run unreviewed forks or downloaded shell snippets on a gateway.

| Exit | Meaning | systemd behavior with the supplied unit |
| --- | --- | --- |
| 0 | Clean exit or successful config check | No restart |
| 1 | Runtime failure, such as a missing bridge, unsupported kernel or failed health check | Retry after 20 seconds |
| 2 | Incorrect command-line arguments | Check unit arguments |
| 75 | Default multicast table busy | Automatic retry suppressed |
| 78 | Missing, unreadable or invalid configuration | Automatic retry suppressed |

Check the current boot journal for repeated errors. If the cause is persistent, stop the unit until resolved. A running process holds its current configuration until restart. The script does not add firewall rules, send telemetry, use a controller API, download updates or modify firmware images.

## Development references

- [Linux IPv4 multicast userspace ABI](https://github.com/torvalds/linux/blob/master/include/uapi/linux/mroute.h)
- [Linux kernel licensing and syscall interface](https://docs.kernel.org/process/license-rules.html)
- [ip-mroute(8)](https://man7.org/linux/man-pages/man8/ip-mroute.8.html)
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
