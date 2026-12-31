# Walkthrough

This fork starts from johnstonjay/blood-browser `main`, which matches
context-dot-dev/blood-browser `main` at `f0302b6`. The first change is the
Blood 0.0.28 toolchain.

## What a reviewer should look at

1. `workspace.blood` pins `toolchain: "0.0.28"`.
2. `install.sh` accepts only that pin and checks the Blood 0.0.28 installer
   digest from upstream PR 521.
3. `pkg/html` is now `pkg/html5`. Call sites use the `html5` namespace so the
   browser parser does not collide with Blood's own `html` package.
4. `pkg/net/percent.blood` holds `percent_bytes`. The engine already called
   that function; Blood 0.0.28 refused the old home in `netio`.
5. `pkg/netio/h2.blood` returns HPACK decoder credit when a stream completes.

## What this change does not do

The toolchain pull request does not add cookie encryption or a host allowlist.
Those are later pull requests. The OCSP change is stacked on the toolchain
branch. Review fixes are stacked after the allowlist. TLS remains unaudited.
The browser is still not a Chromium replacement.

## Review fixes

1. `pkg/tls12/ocsp.blood` accepts an OCSP issuer only when that certificate
   signed the leaf.
2. Pin hosts and allowlist hosts are normalized. A bad pin or `--allow-hosts *`
   stops startup.
3. MCP accepts the hardening flags. `--mcp-guard` refuses form-changing tools.
4. CDP with `--allow-hosts` refuses `file://`.
5. Pull-request jobs use `ubuntu-24.04`, because this fork has no Jog runners.
