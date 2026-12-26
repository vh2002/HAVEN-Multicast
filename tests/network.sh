#!/bin/sh
# SPDX-License-Identifier: MIT
# Run only on a disposable Linux test VM, as root. No host interfaces are moved.
set -eu
cd "$(dirname "$0")/.."
exec unshare --net -- sh -eu <<'LAB'
work=$(mktemp -d)
tx=''
rx=''
daemon=''
listener=''
cleanup() {
    for pid in "$listener" "$daemon" "$tx" "$rx"; do
        if [ -n "$pid" ]; then
            kill "$pid" 2>/dev/null || :
            wait "$pid" 2>/dev/null || :
        fi
    done
    rm -f "$work/tx" "$work/rx" "$work/ready" "$work/busy"
    rmdir "$work"
}
trap cleanup EXIT
trap 'exit 1' INT TERM HUP
wait_for() {
    n=0
    until [ -e "$1" ]; do
        n=$((n+1))
        [ "$n" -lt 100 ] || { echo "Timeout waiting for $1"; exit 1; }
        sleep 0.1
    done
}
unshare --net sh -c 'touch "$1"; exec sleep 90' sh "$work/tx" &
tx=$!
unshare --net sh -c 'touch "$1"; exec sleep 90' sh "$work/rx" &
rx=$!
wait_for "$work/tx"
wait_for "$work/rx"
ip link set lo up
sysctl -qw net.ipv4.ip_forward=1
connect_host() {
    bridge=$1
    endpoint=$2
    network=$3
    host=$4
    ip link add "$bridge" type bridge mcast_snooping 0
    ip addr add "$network.1/24" dev "$bridge"
    ip link set "$bridge" up
    ip link add "$bridge-port" type veth peer name peer
    ip link set "$bridge-port" master "$bridge"
    ip link set "$bridge-port" up
    ip link set peer netns "$endpoint"
    nsenter -t "$endpoint" -n ip link set lo up
    nsenter -t "$endpoint" -n ip addr add "$network.$host/24" dev peer
    nsenter -t "$endpoint" -n ip link set peer up
    nsenter -t "$endpoint" -n ip route add default via "$network.1"
}
connect_host br100 "$tx" 192.0.2 42
connect_host br110 "$rx" 198.51.100 8
nsenter -t "$tx" -n ip addr add 192.0.2.43/24 dev peer

python3 -I -B -u haven_multicast.py routes.example.json --seconds 45 &
daemon=$!
i=0
until ip -4 mroute show | grep -q 'br100.*br110'; do
    kill -0 "$daemon"
    i=$((i+1))
    [ "$i" -lt 100 ] || exit 1
    sleep 0.1
done
# A second owner must fail without disturbing the live route.
rc=0
python3 -I -B haven_multicast.py routes.example.json --seconds 2 > "$work/busy" 2>&1 || rc=$?
cat "$work/busy"
[ "$rc" = 75 ]

nsenter -t "$rx" -n python3 -I -B tests/endpoint.py receive "$work/ready" &
listener=$!
wait_for "$work/ready"
nsenter -t "$tx" -n python3 -I -B tests/endpoint.py send
wait "$listener"
listener=''
kill -TERM "$daemon"
wait "$daemon"
daemon=''
if ip -4 mroute show | grep -q 'br100.*br110'; then
    echo 'Route remained after shutdown'
    exit 1
fi
python3 -I -B -u haven_multicast.py routes.example.json --seconds 2
if ip -4 mroute show | grep -q 'br100.*br110'; then
    echo 'Route remained after the trial expired'
    exit 1
fi
echo 'Kernel forwarding, source filter, TTL, return path, conflict, timeout and teardown passed.'
LAB
