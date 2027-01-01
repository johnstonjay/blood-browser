# ADR 0004: Host allowlist

## Context

`--allow-origin` already limits requests to exact origins. A medical portal
session also loads subdomains and related hosts. `--block-hosts` can deny
names, but it cannot say "only these hosts".

## Decision

Add `--allow-hosts`. When the list is nonempty, every HTTP, HTTPS, and
WebSocket hop must match a listed host or one of its subdomains, using the
same rules as `--block-hosts`. Local files are refused while the list is set.

## Rationale

The matcher already exists. Checking it on every hop covers redirects and
subresources, which is what "only connects to listed hosts" requires.

## Alternatives rejected

- Reuse `--allow-origin` only. Rejected: it is exact-origin, so a portal and
  its subdomains need a separate entry for each origin.
- Enforce the list only on the first navigation. Rejected: a page could then
  load any other host.

## Consequences

An allowlist that omits a CDN or login host will block that request. The
caller must list every host the session needs. `*` is refused at startup.
CDP refuses `file://` while the list is set, the same as the CLI.
