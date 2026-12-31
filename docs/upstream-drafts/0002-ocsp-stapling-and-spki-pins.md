# Draft upstream PR: OCSP stapling and SPKI pins (not posted)

This text is a draft for Jay. It has not been opened on
context-dot-dev/blood-browser.

## Title

Check OCSP staples and optional SPKI pins

## Body

### Why

The TLS client accepts revoked certificates because it never looks at
revocation. Live OCSP fetches are a poor first step: they leak the host and
fail open or closed in messy ways.

### What changed

- Request and verify OCSP staples on TLS 1.2 and TLS 1.3.
- Honor must-staple.
- Add `--require-ocsp` to fail closed when a staple is missing.
- Add `--pin-spki host=base64` for a per-host SPKI pin.

### Proof

Loopback tests in `pkg/tls12/tools/ocsp_staple.py`. TLS matrix still matches
OpenSSL on the existing cases.
