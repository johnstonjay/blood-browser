# ADR 0009: Require an OCSP staple only for listed hosts

## Context

`--require-ocsp` refuses every verified handshake that has no staple. A
portal session may need that rule for the login hosts and still load a
pinned asset host that does not staple.

## Decision

Add `--require-ocsp-hosts LIST`, a comma-separated list of exact hostnames,
on the CLI and MCP. A missing staple fails closed for those hosts, and for
must-staple certificates as before. `--require-ocsp` keeps its current
meaning. Using both flags together exits 2.

A listed host does not resume a TLS session, so the staple check is not
skipped.

## Rationale

The staple check already runs per connection. The only new decision is
whether a missing staple is fatal for that host.

## Alternatives rejected

- Make `--require-ocsp` take an optional list. Rejected: the current flag
  is a switch, and changing it would alter existing callers.
- Match subdomains. Rejected: the request asks for exact hostnames.

## Consequences

An unlisted host can still load without a staple unless its certificate
requires one. Callers that want every host checked keep using
`--require-ocsp`.
