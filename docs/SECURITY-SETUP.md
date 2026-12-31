# Security setup

This document is for running a build of this fork. It is not a claim that the
browser is safe as a Chromium replacement.

## Current standing

- Build with Blood 0.0.28. Toolchains through 0.0.23 are covered by compiler
  memory-safety advisories.
- Run the browser inside the bubblewrap wrapper used for this work. Worker
  processes are not a sandbox.
- Until later changes land, use public pages only. Do not log in. Cookies and
  profiles are stored as plaintext JSON.
- TLS checks a staple when one is sent. Pass `--require-ocsp` to refuse a
  missing staple, and `--pin-spki host=base64` for allowlisted hosts.
- Pass `--ephemeral` so cookies and profile data stay in memory. Do not use
  `--cookie-jar` or a saved profile for a logged-in session.
- Pass `--allow-hosts` with every host the session needs, including login and
  asset hosts.
- Keep CDP, WebDriver, HTTP and MCP on loopback. Set `BLOOD_BROWSER_TOKEN`.
- CLI and CDP allow `file://` and private networks by default. Pass
  `--block-private-networks`. MCP stdio already blocks those by default.

## Build

See [TESTING.md](TESTING.md). Confirm `blood --version` reports `0.0.28`.

## Reporting

Follow [SECURITY.md](../SECURITY.md). Do not open a public issue for a
vulnerability.
