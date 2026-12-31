# ADR 0001: Build this fork on Blood 0.0.28

## Context

Upstream v0.1.13 and this fork's `main` pin Blood 0.0.21. Blood toolchains
through 0.0.23 are covered by compiler memory-safety advisories, including
GHSA-3fm7-8g2x-5g6g. A source build therefore needs Blood 0.0.24 or later.
The latest released toolchain is 0.0.28.

Upstream pull request 521 (`context-dot-dev/blood-browser#521`, head
`077eea8`) moves the browser to Blood 0.0.28. It is open and unmerged. It
renames the browser HTML package from `html` to `html5` because Blood's HTTP
package now depends on its own `html` package. It also returns HTTP/2 HPACK
decoder credit when a stream completes, moves `cookie_site` into `net`, and
updates installer checksums.

This fork's `main` is the same commit as upstream `main` (`f0302b6`). That
commit is ten commits ahead of the base PR 521 last merged (`45f273f`). One of
those later commits, `#686`, made the engine call `net.percent_bytes`, which
still lived in `netio`. Blood 0.0.21 accepted that call because both packages
share the `net` namespace. Blood 0.0.28 rejects it as an undeclared dependency.

The compiler peak is about 17 GB. Jay's machine has 15 GB RAM, so the build
runs in this environment.

## Decision

Merge PR 521 onto this fork, pin Blood 0.0.28, and keep the `html5` rename.
Move `percent_bytes` from `netio` into `net` so the engine can keep using it
without depending on the I/O package.

Do not treat this toolchain bump as a security audit of the browser or of
Blood's TLS stack.

## Rationale

0.0.28 is the latest release and is outside the advisory range. PR 521 is the
existing, reviewed upgrade path: 161 files, mostly the required package rename,
plus a real HTTP/2 credit fix. Rebuilding that work by hand would be larger
and easier to get wrong.

`percent_bytes` is a pure decoder with no host services. Putting it in `net`
matches the architecture rule that the engine may use `net` and must not use
`netio`.

## Alternatives rejected

- Stay on Blood 0.0.21. Rejected: the compiler advisories make that toolchain
  unacceptable for this fork's logged-in use goal.
- Bump only to 0.0.24. Rejected: 0.0.28 is current, PR 521 already targets it,
  and a later bump would repeat the same migration.
- Add `Dep { name: "netio" }` to the engine. Rejected: that would give page
  code a path to the package that opens sockets and files.
- Cherry-pick PR 521 without merging current `main`. Rejected: the fork must
  keep the ten commits already on `main`.

## Consequences

Source builds need Blood 0.0.28 and about 20 GB of memory plus swap. The HTML
parser package is `html5`. Later security work in this fork sits on this
toolchain. The TLS stack remains first-party and unaudited; revocation checking
is a separate change.
