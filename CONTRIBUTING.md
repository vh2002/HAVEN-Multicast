# Contributing

Issues and focused pull requests are welcome in English or German. Start with the [test matrix](docs/TESTING.md). Please separate questions about discovery, unicast control, service startup and firmware updates.

## Before opening an issue

1. Check the [gateway guide](docs/UNIFI.md) or [German guide](docs/DE.md). Record the release, hardware class, Python version and the event that preceded the issue.
2. Replace all real addresses with [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) examples and use invented interface names. Include only the minimum relevant lines you are entitled to share.
3. Omit configuration exports, credentials, site names, public and private IPs, MAC addresses, serial numbers, QR codes, raw logs, screenshots and packet captures. Use [private reporting](SECURITY.md) for security issues.

## Development

- Use standard-library Python for the daemon and POSIX shell syntax for the installer. Preserve conservative validation and the distinction between routing and filtering.
- Validate a checkout with `make verify`. See [testing](docs/TESTING.md) for dependencies and the optional disposable-VM test. Never test a pull request on your gateway.
- Keep changes small, document operational side effects and add regression tests. Include rollback notes if files, permissions or systemd behavior change.
- Run `git diff --check` and review the staged diff for private files. Never commit your own `routes.json`.
- Only submit work you have permission to contribute under the [MIT License](LICENSE). Do not include vendor firmware, third-party screenshots or proprietary source.

## Release checklist

Review the changelog and supported environments. Run `make checksums` after any change to the runtime files, then `make verify`. Confirm CI on the exact commit before tagging a release. Publish the release with its test scope, known limitations and the SHA-256 digest of `SHA256SUMS`. Keep hardware observations distinct from synthetic CI results.
