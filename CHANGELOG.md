# Changelog

All notable changes to Blood Browser are documented in this file.

## Unreleased

### Changed

- Built with Blood 0.0.28 instead of 0.0.21. The browser HTML parser package is
  now `html5`, so it does not collide with Blood's own `html` package. HTTP/2
  answers return HPACK decoder credit when a stream completes.
- Moved `percent_bytes` from `netio` to `net` so the engine can decode legacy
  form bytes on Blood 0.0.28 without depending on the I/O package.

### Security

- Source builds now require Blood 0.0.28. Toolchains through 0.0.23 are covered
  by compiler memory-safety advisories, including GHSA-3fm7-8g2x-5g6g.
- TLS now requests and checks OCSP staples, honors must-staple, and can fail
  closed with `--require-ocsp`. `--pin-spki` pins a host to a certificate
  public key. Live OCSP and CRL fetches are still not done.
- `--ephemeral` keeps cookies in memory, refuses `--cookie-jar`, and skips
  loading or saving a profile.
- `--allow-hosts` limits requests to listed hosts and their subdomains.
- OCSP staples are checked against the certificate that signed the leaf.
  Malformed `--pin-spki` values and `--allow-hosts *` stop startup. MCP
  accepts the hardening flags, and `--mcp-guard` refuses form-changing tools.
- `--secret-fd` reads a stdio MCP secret once from an inherited descriptor.
- `--require-ocsp-hosts` requires a staple only for the listed hosts.
- MCP navigation names an SPKI pin mismatch and the host.
- `--cookie-jar-fd` reads and writes a stdio MCP cookie jar on inherited
  descriptors.

- Sped up case-insensitive attribute selector matching by comparing without
  allocating lower-case copies of the element and selector values.
- Reduced script memory use by allocating property-key and top-level name
  caches only when needed. Module key tables remain available during linking.
- Made reading and iterating `classList` faster by reusing the element's class tokens.
- Avoided copying every inline `style` value just to look for the
  `sibling-` function prefix during style sharing.
- Updated the website header and Context.dev links, including a GitHub link and
  a link-preview image.
- Sped up `querySelectorAll('#id')` when an ID is unique or missing.
- Moved the install and `npx` commands earlier in the website command-line
  sample.
- Made `Array.prototype.copyWithin` faster on ordinary arrays, including ones with holes.
- Added Databuddy visit counting to the published site.
- Reduced memory use when `TypedArray.set` copies between views of the same type and buffer.
- Improved the pull request template's proof prompt.
- Sped up `indexOf`, `lastIndexOf` and `includes` on byte arrays.
- Made depth-tested WebGL draws faster: large triangles are shaded in parallel and
  hidden samples are not shaded, so more of a scene fits the unchanged draw limits.
- Made WebGL draws of small triangles faster on machines with four or more cores: they no longer
  move to a worker thread that has nothing to split.

### Added

- `--disable-frame-rate-limit` for the DevTools server: pages run up to 1000 frames a
  second instead of 60, so tests that wait for frames wait less.
- `--urls-file` for page commands reads URLs from a text file, one per line, or
  from standard input with `-`.
- GitHub community files: issue forms for bugs, features, and site
  compatibility; a Contributor Covenant Code of Conduct; CODEOWNERS;
  Dependabot configuration; and CI checks for repository metadata and the web
  app.

### Fixed

- PowerShell tab completion lists the commands again. It reads the sections of the new
  command-line help.
- `Page.addScriptToEvaluateOnNewDocument` with `runImmediately` and a `worldName`
  makes that isolated world at once even when `source` is empty, as Chrome does.
- The `fill` tool sets date, time, month, week, range and color inputs, and fails
  without touching the field when a control can't hold the value.
- MCP and agent tools find controls by role and name on a freshly opened page,
  before anything else has laid it out.

The repository's earlier history does not provide a maintained changelog. See
[GitHub releases](https://github.com/context-dot-dev/blood-browser/releases)
and the commit history for published changes.
