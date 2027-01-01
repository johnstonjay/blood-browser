# ADR 0005: Review fixes for staples, pins, MCP, and CI

## Context

Review of the stacked hardening pull requests found gaps that the earlier
flags did not close. The OCSP issuer was chosen by subject name from the
certificate list the server sent. A look-alike certificate with the same
subject and a different key could sign a fake "good" staple. Pin hosts were
not normalized. MCP rejected the new flags. CDP still allowed `file://`
when `--allow-hosts` was set. Pull-request jobs waited on Jog runner labels
that this fork does not have.

## Decision

- Accept an OCSP issuer only when its subject matches the leaf issuer and
  its key verifies the leaf signature.
- Normalize pin hosts and allowlist hosts: trim, IDNA, lowercase, strip a
  trailing dot. Reject a malformed `--pin-spki` and an allowlist entry of
  `*` at startup.
- Repeat `--pin-spki` for the same host to allow a backup key.
- MCP accepts `--allow-hosts`, `--require-ocsp`, `--pin-spki`, and
  `--ephemeral`.
- `--mcp-guard` requires `--allow-hosts`. It refuses search, click, fill,
  select, check, press, evaluate, and upload. `goto` must name an allowed
  host. Page content cannot turn the flag off.
- CDP with `--allow-hosts` or `--allow-origin` refuses local files.
- `--ephemeral` still writes `fonts.idx` under the cache directory. That
  file stores font paths, sizes, modification times, names, and character
  coverage. It does not hold cookies or page
  content.
- Pull-request CI on this fork uses `ubuntu-24.04`. The provenance workflow
  records the commit, toolchain, and binary SHA-256.

## Rationale

The leaf signature is the check that ties an issuer to the validated
certificate. Subject names alone are not unique. Startup rejection keeps a
typo from looking like a pin that was applied. The MCP guard is a startup
choice, because a tool call that arrives after a prompt injection is still
a caller request.

## Alternatives rejected

- Trust any certificate whose subject matches the leaf issuer. Rejected:
  the look-alike staple was accepted in a loopback handshake.
- Fetch live OCSP to replace staples. Rejected earlier, and still out of
  scope.
- Stop writing the font index in ephemeral mode. Rejected for this change:
  the index is local font metadata, and skipping it needs a wider cache
  change.

## Consequences

A portal pin must use the host the browser connects to, after IDNA. A
backup pin is a second `--pin-spki` for that same host. MCP sessions that
should not follow page instructions need `--mcp-guard` and `--allow-hosts`.
