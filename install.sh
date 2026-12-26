#!/bin/sh
# SPDX-License-Identifier: MIT
# Run from a trusted checkout. No network downloads or firewall changes.
set -eu
umask 077
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
BASE=/data/haven-multicast
NAME=haven-multicast.service
UNIT=/etc/systemd/system/$NAME
MARKER='HAVEN-Multicast public format 1'
SRC=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd)
STAGE=''
TEMP_UNIT=''

fail() { printf '%s\n' "$*" >&2; exit 1; }
exists() { [ -e "$1" ] || [ -L "$1" ]; }
regular() { [ -f "$1" ] && [ ! -L "$1" ]; }
cleanup() {
    if [ -n "$TEMP_UNIT" ]; then rm -f -- "$TEMP_UNIT"; fi
    if [ -n "$STAGE" ]; then
        rm -f -- "$STAGE/haven_multicast.py" "$STAGE/routes.json" "$STAGE/$NAME" \
            "$STAGE/install.sh" "$STAGE/.managed"
        rmdir -- "$STAGE" || :
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

guard_saved() {
    [ ! -L "$BASE" ] && [ -d "$BASE" ] && [ "$(stat -c '%u:%a' "$BASE")" = 0:700 ] &&
        regular "$BASE/.managed" && grep -Fxq "$MARKER" "$BASE/.managed" ||
        fail "Unrecognized directory or unsafe permissions: $BASE"
    for file in haven_multicast.py routes.json "$NAME" install.sh; do
        regular "$BASE/$file" && [ "$(stat -c '%u:%a' "$BASE/$file")" = 0:600 ] ||
            fail "Expected root-owned regular file with mode 0600: $BASE/$file"
    done
    grep -Fxq '# HAVEN-Multicast managed unit (public format 1)' "$BASE/$NAME" ||
        fail 'Managed unit marker missing.'
}
guard_free() {
    if exists "$UNIT" || systemctl cat "$NAME" >/dev/null 2>&1 ||
        systemctl is-active --quiet "$NAME"; then
        fail "Service already exists. Inspect $NAME before making changes."
    fi
    if [ -r /proc/net/ip_mr_vif ] && grep -q '^[[:space:]]*[0-9]' /proc/net/ip_mr_vif; then
        fail 'IPv4 multicast interfaces in use. Check for IPTV or a routing daemon.'
    fi
}
validate() {
    /usr/bin/python3 -I -B "$1/haven_multicast.py" "$1/routes.json" --check-config
}
activate() {
    TEMP_UNIT=$(mktemp "$UNIT.XXXXXX")
    install -m 0644 "$BASE/$NAME" "$TEMP_UNIT"
    ln -T -- "$TEMP_UNIT" "$UNIT" || fail 'Refusing to overwrite an existing unit.'
    rm -f -- "$TEMP_UNIT"
    TEMP_UNIT=''
    systemctl daemon-reload
    systemctl start "$NAME"
    sleep 3
    if ! systemctl is-active --quiet "$NAME"; then
        journalctl -u "$NAME" -n 25 --no-pager >&2 || :
        fail "Startup failed. Inspect the journal and run 'sh install.sh uninstall' to roll back."
    fi
    systemctl enable "$NAME"
    ip -4 mroute show
    echo 'Confirm the route, packet flow and application response before relying on it.'
}
usage() { echo 'Usage: sh install.sh install ./routes.json | status | uninstall | restore' >&2; exit 2; }
[ "$#" -gt 0 ] || usage
case "$1" in
    status)
        systemctl status "$NAME" --no-pager -l || :
        ip -4 mroute show
        exit 0 ;;
    install) [ "$#" -eq 2 ] || usage ;;
    uninstall|restore) [ "$#" -eq 1 ] || usage ;;
    *) usage ;;
esac
[ "$(id -u)" -eq 0 ] || fail 'Run as root.'
command -v systemctl >/dev/null || fail 'systemctl missing.'
[ -d /run/systemd/system ] || fail 'A running systemd is required.'
[ -d /data ] && [ ! -L /data ] && [ "$(stat -c '%u' /data)" = 0 ] ||
    fail 'A real root-owned /data directory is required.'
case "$(stat -c '%a' /data)" in
    *[2367]?|*[2367]) fail '/data must not be writable by group or others.' ;;
esac

if [ "$1" = uninstall ]; then
    guard_saved
    regular "$UNIT" && cmp -s "$UNIT" "$BASE/$NAME" || fail 'Unit missing or changed. Inspect manually.'
    systemctl stop "$NAME"
    systemctl disable "$NAME"
    rm -f -- "$UNIT"
    systemctl daemon-reload
    echo "Unit removed. Backup and configuration retained in $BASE."
    exit 0
fi
command -v ip >/dev/null || fail 'iproute2 missing.'
[ -x /usr/bin/python3 ] || fail 'Python 3 missing.'
guard_free
if [ "$1" = install ]; then
    if exists "$BASE"; then fail "Refusing to replace $BASE. Inspect it or use restore."; fi
    regular "$2" || fail 'Supply a regular JSON file.'
    STAGE=$(mktemp -d /data/.haven-multicast.XXXXXX)
    for file in haven_multicast.py "$NAME" install.sh; do
        regular "$SRC/$file" || fail "Missing or unsafe source: $file"
        install -m 0600 -- "$SRC/$file" "$STAGE/$file"
    done
    install -m 0600 -- "$2" "$STAGE/routes.json"
    printf '%s\n' "$MARKER" > "$STAGE/.managed"
    validate "$STAGE"
    mv -Tn -- "$STAGE" "$BASE"
    [ ! -d "$STAGE" ] || fail 'Directory already exists.'
    STAGE=''
fi
guard_saved
validate "$BASE"
activate
