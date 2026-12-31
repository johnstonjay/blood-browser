# Change record

## Blood 0.0.28 toolchain

**Why.** Blood through 0.0.23 is covered by compiler memory-safety advisories.
This fork cannot stay on the upstream 0.0.21 pin.

**What.** Merged upstream PR 521 onto this fork's `main`, then moved
`percent_bytes` into `pkg/net` so the engine's existing call type-checks on
0.0.28 without depending on `netio`.

**Reasons for the extra move.** Commit `#686` on `main` landed after PR 521's
last merge from main. Blood 0.0.21 allowed the cross-package call because
`net` and `netio` share a namespace. Blood 0.0.28 does not.

See [ADR 0001](adr/0001-blood-0-0-28-toolchain.md).

## OCSP stapling and SPKI pins

**Why.** Revoked certificates were accepted. Live OCSP fetches were rejected
as the first design.

**What.** Staple verification, must-staple, `--require-ocsp`, and
`--pin-spki`. See [ADR 0002](adr/0002-ocsp-stapling-and-spki-pins.md).

**Verified on this branch.** Blood 0.0.28 (`#de7e0ab5`). Binary SHA-256
`5265976e4ebe89f529e81b250fc85b3b48ee3801fa36a786ecb6cbefb7b00754`.
`blood check` passed. `blood test --all-reaching --slowest 30`: 3321 passed,
0 failed. Smoke with `--js`: 54 passed, 0 failed. Font smoke passed. TLS
matrix: 177 as expected, 0 not. `tests/net/local.py`: 107 passed, 0 failed.
Installer mode test passed.

**OCSP branch.** Probe SHA is separate from the browser binary. Browser
SHA-256 after this change:
`0687f3a9a1c1a9f73777899519e96f3102f4d9302d604144c6b343a6491163b5`.
`pkg/tls12/tools/ocsp_staple.py`: 8 as expected, 0 not. TLS matrix: 177 as
expected. Smoke `--js`: 54 passed. `blood test pkg/tls12`: 34 passed. `blood test --all-reaching`: 3324 passed.

## Hosted CI shards and browser cache

**Why.** Some GitHub-hosted jobs lost the runner after about 47 minutes.

**What.** Heavy unit tests use 10 shards. One job builds the portable browser
and caches it by `package.lock`, `workspace.blood`, and the commit.
Integration reuses that binary.
