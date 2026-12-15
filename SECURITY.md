# Security

English | [Deutsch](SECURITY.de.md)

## Reporting a vulnerability

Please do **not** open a public issue. On GitHub, use *Security → Report a
vulnerability* (Private Vulnerability Reporting) in this repository. Include
which version is affected and how the problem can be reproduced. DR-37 Lite is a
hobby project without any warranty.

## Supported versions

Only the latest release receives fixes.

## What DR-37 Lite protects

* Requests only to public `https://` addresses, also after redirects (protection against access to your home network).
* No credentials in addresses, no sign-in to shops, no stored secrets.
* Limited page size and waiting time when fetching.
* Bot checks are never bypassed.

## Residual risk

There is a short time window between name resolution and connection
(DNS rebinding).
