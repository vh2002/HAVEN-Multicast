# HAVEN-Multicast

Static IPv4 multicast routing across VLANs for Linux gateways using Python and systemd.
The motivating setup is a UniFi® Cloud Gateway Ultra with Home Assistant on a different VLAN from a Govee light.

**Experimental community software.** Review the [MIT license](LICENSE), appliance terms and recovery options before making changes.
The original prototype was tested through a normal reboot. Console firmware updates are untested.
A route matches every port for a source and group. Review firewall policy before any trial.

Run `make verify` for offline checks. Wait for a tagged release and its installation guide before deploying.
