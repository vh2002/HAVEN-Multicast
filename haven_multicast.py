#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""HAVEN: source-specific IPv4 multicast forwarding via Linux mroute sockets."""
import argparse
import errno
import ipaddress
import json
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

MRT_INIT, MRT_DONE, MRT_ADD_VIF, MRT_ADD_MFC = 200, 201, 202, 204
PERMITTED_GROUPS = ipaddress.IPv4Network("239.0.0.0/8")
BRIDGE = re.compile(r"br[0-9]+\Z")
VIFF_USE_IFINDEX = 8
MAXVIFS = 32
# Fixed-width UAPI fields, native endian except network-order IPv4 addresses.
VIF = struct.Struct("=HBBIi4s")
MFC = struct.Struct("=4s4sH32s2xIIIi")
STOP = False
CHECK_INTERVAL = 15


def stop(signum, frame):
    global STOP
    STOP = True


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Repeated JSON key {key!r}")
        result[key] = value
    return result


def bridge_name(value):
    return isinstance(value, str) and len(value) <= 15 and BRIDGE.fullmatch(value)


def load_config(path):
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle, object_pairs_hook=unique_keys)
    if not isinstance(raw, dict) or set(raw) != {"routes"}:
        raise ValueError("Expected one top-level key: routes")
    routes = raw["routes"]
    if not isinstance(routes, list) or not routes:
        raise ValueError("routes must be a non-empty list")
    result, known_groups, ifaces = [], set(), set()
    for number, item in enumerate(routes, 1):
        if not isinstance(item, dict) or set(item) != {"source", "group", "in", "out"}:
            raise ValueError(f"Route {number} requires exactly source, group, in and out")
        if not all(isinstance(item[k], str) for k in ("source", "group")):
            raise ValueError(f"Route {number} requires IPv4 strings")
        source = str(ipaddress.IPv4Address(item["source"]))
        group = ipaddress.IPv4Address(item["group"])
        iif, oifs = item["in"], item["out"]
        if not bridge_name(iif):
            raise ValueError("Only br<number> bridge names are supported")
        if not isinstance(oifs, list) or not oifs or any(
            not bridge_name(i) for i in oifs
        ):
            raise ValueError("out must contain br<number> bridge names")
        if iif in oifs or len(set(oifs)) != len(oifs):
            raise ValueError("A route must have unique output bridges different from input")
        if group not in PERMITTED_GROUPS:
            raise ValueError("Only administratively scoped IPv4 groups (239/8) are supported")
        src = ipaddress.IPv4Address(source)
        if (src.packed[0] == 0 or src.is_multicast or src.is_reserved
                or src.is_loopback or src.is_link_local):
            raise ValueError("source must be an ordinary IPv4 unicast host")
        key = (source, str(group))
        if key in known_groups:
            raise ValueError("Each (source, group) must occur only once; combine out lists")
        known_groups.add(key)
        ifaces.update([iif, *oifs])
        result.append((source, str(group), iif, list(oifs)))
    if len(ifaces) > MAXVIFS:
        raise ValueError("Linux IPv4 mroute table can support at most 32 VIFs")
    return result, sorted(ifaces)


def route_present(text, route):
    source, group, iif, oifs = route
    for line in text.splitlines():
        match = re.match(r"\s*\(\s*([^,]+),\s*([^)]+)\)", line)
        if not match or tuple(x.strip() for x in match.groups()) != (source, group):
            continue
        incoming = re.search(r"\bIif:\s*(\S+)", line)
        outgoing = re.search(r"\bOifs:\s*(.*?)(?:\s+State:|$)", line)
        if not incoming or incoming.group(1) != iif or not outgoing:
            continue
        if re.search(r"\bState:\s*unresolved\b", line):
            continue
        actual = set(outgoing.group(1).split())
        return actual == set(oifs)
    return False


def check(routes, indexes):
    if any(socket.if_nametoindex(iface) != idx for iface, idx in indexes.items()):
        raise RuntimeError("Bridge ifindex changed; restarting")
    output = subprocess.check_output(
        ["ip", "-4", "mroute", "show"], encoding="utf-8", timeout=5
    )
    for route in routes:
        if not route_present(output, route):
            raise RuntimeError(f"Static route missing or changed: {route}; restarting")


def run(routes, ifaces):
    # Require current interfaces before touching the kernel multicast table.
    indexes = {iface: socket.if_nametoindex(iface) for iface in ifaces}
    vifs = {iface: n for n, iface in enumerate(ifaces)}
    with socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IGMP) as sock:
        try:
            sock.setsockopt(socket.IPPROTO_IP, MRT_INIT, 1)
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, errno.EBUSY):
                print("Default multicast table busy. Leaving it alone.", file=sys.stderr)
                return 75
            raise
        try:
            for iface, n in vifs.items():
                data = VIF.pack(n, VIFF_USE_IFINDEX, 1, 0, indexes[iface], b"\0" * 4)
                sock.setsockopt(socket.IPPROTO_IP, MRT_ADD_VIF, data)
            for source, group, iif, oifs in routes:
                ttls = bytearray(MAXVIFS)
                for out in oifs:
                    ttls[vifs[out]] = 1
                data = MFC.pack(
                    socket.inet_aton(source), socket.inet_aton(group), vifs[iif],
                    bytes(ttls), 0, 0, 0, 0,
                )
                sock.setsockopt(socket.IPPROTO_IP, MRT_ADD_MFC, data)
                print(f"{source} -> {group}: {iif} -> {', '.join(oifs)}", flush=True)
            check(routes, indexes)
            print("HAVEN Multicast active.", flush=True)
            sock.setblocking(False)
            next_check = time.monotonic() + CHECK_INTERVAL
            while not STOP:
                readable, _, _ = select.select([sock], [], [], 1.0)
                if readable:
                    # Drain kernel upcalls/IGMP, but never install unknown routes.
                    try:
                        sock.recv(65536)
                    except BlockingIOError:
                        pass
                if time.monotonic() >= next_check:
                    check(routes, indexes)
                    next_check = time.monotonic() + CHECK_INTERVAL
            return 0
        finally:
            try:
                sock.setsockopt(socket.IPPROTO_IP, MRT_DONE, 1)
            except OSError as exc:
                print(f"MRT_DONE: {exc}; closing owning socket.", file=sys.stderr)
            print("HAVEN Multicast stopped.", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("config", help="path to the routes JSON file")
    parser.add_argument("--check-config", action="store_true",
                        help="validate only, without opening any sockets")
    parser.add_argument("--seconds", type=int, metavar="N",
                        help="stop a foreground trial after N seconds")
    args = parser.parse_args(argv)
    if args.seconds is not None and not 1 <= args.seconds <= 86400:
        parser.error("--seconds must be between 1 and 86400")
    try:
        routes, ifaces = load_config(args.config)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid configuration: {exc}", file=sys.stderr)
        return 78
    if args.check_config:
        print(f"Configuration valid: {len(routes)} route(s), {len(ifaces)} bridge(s).")
        return 0
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    if args.seconds is not None:
        signal.signal(signal.SIGALRM, stop)
        signal.alarm(args.seconds)
    try:
        return run(routes, ifaces)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"HAVEN Multicast: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
