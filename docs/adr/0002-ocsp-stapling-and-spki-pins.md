# ADR 0002: OCSP stapling, must-staple, fail-closed, and SPKI pins

## Context

The TLS stack verifies chain, name, and time. It does not check revocation, so
a revoked certificate is accepted. Live OCSP or CRL fetches would add a second
network path, new failure modes, and a privacy leak of the visited host.

The intended use is a small allowlist of medical portals. Those hosts can be
pinned. Stapling is the revocation signal a server can present without a new
client fetch.

## Decision

- Offer `status_request` on every ClientHello.
- If the server staples an OCSP response, verify it: successful status, CertID
  match, signature by the issuer or an authorized OCSP responder, and a
  thisUpdate/nextUpdate window with five minutes of clock skew.
- If the leaf has the RFC 7633 must-staple feature, refuse a missing or bad
  staple.
- `--require-ocsp` fails closed when no valid staple is present.
- `--pin-spki host=base64` requires the leaf SPKI SHA-256 to match for that
  host. Other hosts are not pinned. Repeat the flag to allow a backup key.
  The issuer used to check a staple must be the certificate that signed the
  leaf. Pin hosts are normalized the same way as allowlist hosts.
- Do not fetch OCSP or CRLs over the network.

## Rationale

Stapling is the soundest revocation check that stays inside the existing
handshake and the no-I/O TLS package. Must-staple honors the certificate's own
policy. Fail-closed is opt-in because most public sites still omit staples.
Pinning is the extra control that fits an allowlist of known portals.

## Alternatives rejected

- Live OCSP. Rejected: extra fetches, responder failures, and host leakage.
- CRLs. Rejected: large downloads and the same fetch problems.
- Soft-fail live OCSP. Rejected: an attacker can block the fetch.
- Always fail closed. Rejected as the default: it would break ordinary HTTPS
  sites that do not staple. The flag is there for the medical allowlist.

## Consequences

A stapled revoked certificate is refused. A must-staple certificate without a
staple is refused. Default browsing still accepts a missing staple. Recorded
TLS fixtures were regenerated because the ClientHello changed. There is still
no live revocation check, and the TLS stack remains unaudited.
