# ADR 0011: Cookie jars on inherited descriptors

## Context

A portal login has to survive a browser restart. `--cookie-jar` writes the
jar to a path, and `--ephemeral` refuses that file. The wrapper can hand
the browser two descriptors instead.

## Decision

`--cookie-jar-fd IN_FD,OUT_FD` is for stdio MCP. At startup the browser
reads the existing JSON cookie jar from `IN_FD` and closes it. At exit,
including `SIGTERM`, it writes the current jar to `OUT_FD` and closes it.
It never writes the jar to a path.

Cookies for hosts outside `--allow-hosts` are dropped. Expired cookies are
dropped on load and on save. A malformed jar logs `cookie jar could not be
read` and starts empty. A pin mismatch in the session writes an empty jar.
The flag is refused with `--ephemeral`. `--mcp-guard` still blocks the
cookies tool. Cookie values are not logged.

## Rationale

The wrapper owns persistence. The browser only sees descriptors it did not
open. Dropping off-list and expired cookies keeps a restored jar inside
the session policy.

## Alternatives rejected

- Reuse `--cookie-jar PATH`. Rejected: that writes a file.
- Keep the jar when a pin fails. Rejected: a pin failure means the session
  may have talked to the wrong server.

## Consequences

The wrapper must pass a readable jar and a writable descriptor, and must
read `OUT_FD` before the browser exits.
