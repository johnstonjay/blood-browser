# ADR 0006: No TLS session resume when pins or staples are required

## Context

A resumed TLS session skips the leaf certificate flight. The pin and OCSP
checks run only on a full handshake. A connection that resumed could keep
using a pin or staple policy that was never rechecked.

## Decision

When any `--pin-spki` value is set, or `--require-ocsp` is set, the client
does not offer or accept session resumption. Each connection does a full
handshake, then checks the pin and the staple.

Must-staple without `--require-ocsp` still allows resumption. Portal use
should pass `--require-ocsp`.

## Rationale

Disabling resume is smaller than teaching a resumed session to recover the
leaf and the staple. The portal policy already asks for a pin and a staple.

## Alternatives rejected

- Recheck pins and staples on resume. Rejected for this change: a resumed
  session does not present the certificate flight those checks need.
- Leave resume enabled. Rejected: the second handshake would skip the checks.

## Consequences

Pinned or fail-closed connections do a full handshake every time. Other
connections can still resume.
