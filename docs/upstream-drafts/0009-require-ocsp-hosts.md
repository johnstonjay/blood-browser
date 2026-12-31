# Draft upstream PR: per-host OCSP requirement (not posted)

Not opened on context-dot-dev/blood-browser.

## Title

Require an OCSP staple only for listed hosts

## Body

`--require-ocsp-hosts` fails closed on a missing staple only for the named
hosts. `--require-ocsp` is unchanged. Using both flags exits 2.
