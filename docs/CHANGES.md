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

## Ephemeral cookies and profile

**Why.** Cookie jars and profiles are plaintext JSON.

**What.** `--ephemeral` keeps session cookies in memory and writes neither a
jar nor a profile. See [ADR 0003](adr/0003-ephemeral-cookies-and-profile.md).

**Verified.** `blood test pkg/app/cli_tests.blood pkg/app/cdp_tests.blood`:
35 passed. Smoke `--js`: 54 passed. `--ephemeral --cookie-jar` exits 2.
Browser SHA-256 `063d3058cb6e907cf8ed2b9f4bf4b88c5d7bb33b4262ca846913e1fe2bc4e946`.

## Host allowlist

**Why.** `--allow-origin` is exact-origin. A portal session needs a host list
that includes subdomains.

**What.** `--allow-hosts`. See [ADR 0004](adr/0004-host-allowlist.md).

**Verified.** Policy and CLI tests: 27 passed. `text https://example.com
--allow-hosts example.com` succeeded. The same URL with
`--allow-hosts example.org` exited 4. Smoke `--js`: 54 passed. Browser
SHA-256 `34fdcca47f15d669cbf0ff4815e399b2ad1c40cab422ff7c7c526dc3523cdeb0`.

## Review hardening

**Why.** A look-alike issuer could sign a fake OCSP staple. MCP did not
accept the new flags. Malformed pins were dropped. CDP still allowed
`file://` under `--allow-hosts`. Pull-request jobs waited on Jog runners
this fork does not have.

**What.** See [ADR 0005](adr/0005-review-hardening.md).

**Verified.** `blood check` passed. `blood test pkg/tls12 pkg/app/cli_tests.blood pkg/app/cdp_tests.blood pkg/app/agent_tests.blood`: 84 passed. Smoke `--js`: 54 passed. TLS matrix: 177 as expected. `tests/net/local.py`: 107 passed. `pkg/tls12/tools/ocsp_staple.py`: 8 negative and 7 positive cases. `tests/net/allow_hosts.py`: 5 as expected. Browser SHA-256 `39b96b2f8608ca7b11a3b47082e8ab3bb2971420b00fb45fbd6c125200746695`. `blood test --all-reaching`: 3325 passed, 0 failed.

## MCP secret from a file descriptor

**Why.** `--secret` leaves the value in the environment.

**What.** `--secret-fd` reads the value once from an inherited descriptor.
See [ADR 0008](adr/0008-secret-fd.md).

## Per-host OCSP

**Why.** `--require-ocsp` applies to every host.

**What.** `--require-ocsp-hosts` requires a staple only for exact listed
hosts. See [ADR 0009](adr/0009-require-ocsp-hosts.md).

## Cookie jar descriptors

**Why.** A portal login has to survive a restart without a jar file.

**What.** `--cookie-jar-fd IN_FD,OUT_FD` reads and writes the jar on
descriptors. See [ADR 0011](adr/0011-cookie-jar-fd.md).

## MCP pin mismatch

**Why.** MCP reported a pin mismatch as a generic certificate error.

**What.** The MCP navigation error names the pin mismatch and the host.
See [ADR 0010](adr/0010-mcp-pin-mismatch.md).

## Hosted CI shards and browser cache

**Why.** Some GitHub-hosted jobs lost the runner after about 47 minutes.

**What.** Heavy unit tests use 10 shards. One job builds the portable browser
and caches it by `package.lock`, `workspace.blood`, and the commit.
Integration and provenance reuse that binary.
