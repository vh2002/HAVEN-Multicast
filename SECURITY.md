# Security policy

## Reporting a vulnerability

Do not publish working exploit details, packet captures, addresses, system logs, access tokens, SSH keys, device codes, console identifiers or private configurations in issues and pull requests.

Use **Security → Report a vulnerability** on GitHub if available. If this option is unavailable, open a minimal issue asking the maintainer to establish a private reporting channel. Include no technical details until a private channel is agreed. Provide the affected version, prerequisites, impact and a minimal synthetic reproduction privately. There is no guaranteed response time.

## Scope

The latest tagged release is the focus for fixes. Older prototypes and modified forks have no guaranteed support. Report suspected problems with vendor software to the relevant vendor separately.

This tool runs with elevated network privileges. A configuration error can move traffic across an intended security boundary. A route is selected by source, group and ingress. The source IP does not authenticate a sender. A port or application cannot be specified in the route. Apply independent filtering, prevent spoofing at the network edge, and use only trusted internal interfaces.

- Read the release code, verify its integrity and secure the installation directory and parent paths. Checksums inside a downloaded archive detect accidental changes. They cannot authenticate a malicious replacement of the entire archive.
- Do not use shared writable paths. Use a private root-controlled directory for the release, local configuration and backups.
- An MFC applies to all matching IP traffic. Restrict allowed ports and verify both permitted and unwanted packet paths. Recheck after firewall rule changes.
- Avoid competing default multicast table owners. Keep a local recovery path. Stop the service and review policy if isolation is in doubt.
- No credentials are required by the service. Avoid sharing the local JSON file. Use the documentation IP ranges for reports.

See [deployment and rollback](docs/UNIFI.md) and [implementation limits](docs/DESIGN.md).
