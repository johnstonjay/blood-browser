# Draft upstream PR: host allowlist (not posted)

Not opened on context-dot-dev/blood-browser.

## Title

Add --allow-hosts to limit requests to listed hosts

## Body

`--allow-origin` is exact. `--allow-hosts` allows a host and its subdomains
and refuses every other host on each hop, including WebSockets.
