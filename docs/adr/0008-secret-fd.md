# ADR 0008: Read an MCP secret from a file descriptor

## Context

`--secret` reads a named environment variable, so the value is visible in
the process environment. `--secret-service` avoids that on Linux, but a
sandbox session may have no Secret Service. The portal password still has
to reach the browser without appearing in arguments or the environment.

## Decision

Add `--secret-fd NAME=https://exact.origin,FD` for stdio MCP only. At
startup the browser reads the secret once from that inherited descriptor,
which may be a pipe or a sealed memfd, closes the descriptor, and stores
the value only in the existing in-memory `(origin, name)` cache.

The descriptor is marked close-on-exec before the read. The same secret
rules still apply: exact origin, 1 to 4096 bytes, fail closed when the
value is unavailable, redaction, images and evaluation disabled after use,
and literal password fills refused. A bad or closed descriptor stops
startup with exit 2.

## Rationale

A descriptor keeps the value out of argv and the environment. Reading it
once at startup matches `--secret-service` and avoids a later lookup.

## Alternatives rejected

- Keep using `--secret`. Rejected: the environment is visible to other
  processes that can read `/proc`.
- Read the descriptor again on each fill. Rejected: the caller may already
  have closed its end, and a second read would not match the startup cache.

## Consequences

The caller must pass an open descriptor and close its own copy after the
browser starts. HTTP MCP does not accept `--secret-fd`.
