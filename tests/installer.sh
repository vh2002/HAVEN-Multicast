#!/bin/sh
# SPDX-License-Identifier: MIT
# GitHub-hosted disposable VM only. The real systemd runs the service in a test netns.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_ENVIRONMENT:-}" = github-hosted ] ||
    { echo 'Only run this test in an ephemeral GitHub-hosted VM.' >&2; exit 1; }
cd "$(dirname "$0")/.."
name=haven-multicast.service
drop=/run/systemd/system/$name.d
base=/data/haven-multicast
for path in "$drop" "$base" "/etc/systemd/system/$name"; do
    if [ -e "$path" ] || [ -L "$path" ]; then echo "Unexpected $path"; exit 1; fi
done
if systemctl cat "$name" >/dev/null 2>&1; then exit 1; fi
if [ ! -d /data ]; then mkdir -m 0755 /data; fi
work=$(mktemp -d)
unshare --net sh -c 'touch "$1"; exec sleep 120' sh "$work/ready" &
pid=$!
cleanup() {
    if [ "$?" -ne 0 ]; then journalctl -u "$name" --no-pager -n 40 || :; fi
    systemctl stop "$name" 2>/dev/null || :
    kill "$pid" 2>/dev/null || :
    wait "$pid" 2>/dev/null || :
}
trap cleanup EXIT
i=0
while [ ! -f "$work/ready" ]; do
    i=$((i+1))
    [ "$i" -lt 100 ] || exit 1
    sleep 0.1
done
net() { nsenter -t "$pid" -n "$@"; }
net ip link set lo up
for dev in br100 br110; do
    net ip link add "$dev" type bridge
    net ip link set "$dev" up
done
net ip address add 192.0.2.1/24 dev br100
net ip address add 198.51.100.1/24 dev br110
mkdir "$drop"
printf '[Service]\nNetworkNamespacePath=/proc/%s/ns/net\n' "$pid" > "$drop/network.conf"
systemctl daemon-reload
expect_failure() {
    if "$@"; then echo "Unexpected success: $*"; exit 1; fi
}
route() { net ip -4 mroute show | grep -q 'br100.*br110'; }
expect_failure sh install.sh install LICENSE
[ ! -e "$base" ]
sh install.sh install routes.example.json
systemctl is-enabled "$name"
route
expect_failure sh install.sh install routes.example.json
systemctl restart "$name"
sleep 2
route
sh "$base/install.sh" uninstall
expect_failure route
cmp routes.example.json "$base/routes.json"
sh "$base/install.sh" restore
route
sh "$base/install.sh" uninstall
expect_failure route
[ ! -e "/etc/systemd/system/$name" ]
echo 'Installer guards, start, enable, restart, removal and restore passed.'
