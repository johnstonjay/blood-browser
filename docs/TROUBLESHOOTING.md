# Troubleshooting

## `update the pinned installer digest for Blood X`

`workspace.blood` and `install.sh` disagree. This fork pins Blood 0.0.28.
Install that toolchain; do not build with 0.0.21.

## Build stops because memory is under 20 GB

The compiler peak is about 17 GB. Add swap, or build on a machine with more
RAM. `BUILD_ANYWAY=1` skips the check and can still be killed by the kernel.

## `undeclared_dep` for `net.percent_bytes`

The engine may call `net` and must not call `netio`. `percent_bytes` lives in
`pkg/net/percent.blood`. If a new helper is needed from a page, put the pure
code in `net`.

## `html` package name collision

Blood 0.0.28's HTTP package depends on Blood's `html` package. This browser's
parser is `html5`. A leftover `pkg/html` tree or `namespace html` in the
parser will not build.

## Smoke test fails on Node 18

The smoke and CDP tests need a Node version with the global `WebSocket` API.
Use Node 24.
