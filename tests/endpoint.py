"""Synthetic datagrams for the disposable network lab. No device API calls."""
import socket
import struct
import sys
from pathlib import Path

GROUP = "239.255.255.250"
TX = "192.0.2.42"
RX = "198.51.100.8"
IP_RECVTTL = 12  # Linux


def receive(sock):
    sock.bind(("", 4001))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                    socket.inet_aton(GROUP) + socket.inet_aton(RX))
    sock.setsockopt(socket.IPPROTO_IP, IP_RECVTTL, 1)
    Path(sys.argv[2]).touch()
    data, control, _, addr = sock.recvmsg(1024, 1024)
    ttl = next(struct.unpack("=i", value)[0] for level, kind, value in control
               if level == socket.IPPROTO_IP and kind == socket.IP_TTL)
    assert (data, addr, ttl) == (b"expected", (TX, 4002), 1), (data, addr, ttl)
    sock.sendto(b"response", addr)
    sock.settimeout(0.6)
    try:
        extra = sock.recvfrom(1024)
    except socket.timeout:
        return
    raise AssertionError(extra)


def send(sock):
    sock.bind((TX, 4002))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind(("192.0.2.43", 4002))
        other.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        other.sendto(b"other source", (GROUP, 4001))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    sock.sendto(b"expired", (GROUP, 4001))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    sock.sendto(b"expected", (GROUP, 4001))
    data, addr = sock.recvfrom(1024)
    assert (data, addr[0]) == (b"response", RX), (data, addr)


with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as endpoint:
    endpoint.settimeout(6)
    {"send": send, "receive": receive}[sys.argv[1]](endpoint)
