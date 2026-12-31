# Draft upstream PR: MCP secret from a file descriptor (not posted)

Not opened on context-dot-dev/blood-browser.

## Title

Read an MCP secret from an inherited file descriptor

## Body

`--secret` puts the credential in the environment. `--secret-fd` reads it
once from a pipe or sealed memfd, closes the descriptor, and keeps the
value in the existing in-memory cache. A bad descriptor exits 2.
