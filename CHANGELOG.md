# Changelog

Changes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Releases use [Semantic Versioning](https://semver.org/). While the project is in 0.x, review changes to configuration and installation before upgrading.

## [0.1.0] - 2026-12-26

First public experimental release.

### Added

- Static IPv4 source/group routes across explicitly listed numbered bridges with no third-party Python packages.
- JSON validation, a temporary foreground trial, service supervision and periodic verification of multicast entries and bridge indexes.
- Guarded systemd installer for an existing protected `/data` directory, retained configuration on uninstall, and manual restore.
- Home Assistant and Govee discovery example, bilingual setup documentation, traffic policy, troubleshooting and recovery guidance.
- Offline configuration and socket tests, Linux ABI assertions, a three-namespace packet test and a hosted systemd lifecycle test.

### Known limitations

- The field observations apply to the original prototype. The public package has automated Linux coverage. Its exact build has not been retested on that physical gateway.
- No tested persistence across console firmware or Network application upgrades.
- Routes are not port filters. The default IPv4 multicast table must be available. No IPv6, dynamic group learning, firewall management or TTL rewriting.

[0.1.0]: https://github.com/vh2002/HAVEN-Multicast/releases/tag/v0.1.0
