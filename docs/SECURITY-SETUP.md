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
  missing staple on every host, or `--require-ocsp-hosts` with the exact
  portal hosts. Do not pass both. The issuer used for that check must be the certificate
  that signed the leaf.
- Pin each portal host with `--pin-spki host=base64`. Repeat the flag for a
  backup key. Hosts are compared after IDNA, case, and a trailing dot. A
  malformed pin stops startup.
- Pass `--ephemeral` so cookies and profile data stay in memory. Do not use
  `--cookie-jar` or a saved profile for a logged-in session. The font index
  `fonts.idx` may still be written under the cache directory. It stores font
  paths, sizes, modification times, names, and character coverage, not cookies
  or page content.
- Pass `--allow-hosts` with every host the session needs, including login and
  asset hosts. `*` is refused. CDP and the CLI both refuse `file://` while
  the list is set.
- MCP accepts the same `--allow-hosts`, `--require-ocsp`, `--pin-spki`, and
  `--ephemeral` flags. `--secret-fd NAME=https://origin,FD` reads a stdio
  MCP secret once from an inherited descriptor and closes it.
  `--cookie-jar-fd IN_FD,OUT_FD` reads and writes a stdio MCP cookie jar on
  inherited descriptors and never writes that jar to a path. It is refused
  with `--ephemeral`. Add `--mcp-guard` to refuse search, form changes,
  script evaluation, and the cookies tool. The guard needs `--allow-hosts`.
  Screenshot, HTML, and Markdown can still return page data. Keep that
  output in the sandbox session folder and wipe the folder when the session
  ends.
- `--pin-spki` or `--require-ocsp` turns off TLS session resumption, so each
  connection rechecks the pin and the staple.
- Keep CDP, WebDriver, HTTP and MCP on loopback. Set `BLOOD_BROWSER_TOKEN`.
- CLI and CDP allow private networks by default. Pass
  `--block-private-networks`. MCP stdio already blocks private networks and
  local files by default.

## Build

See [TESTING.md](TESTING.md). Confirm `blood --version` reports `0.0.28`.

## Reporting

Follow [SECURITY.md](../SECURITY.md). Do not open a public issue for a
vulnerability.
