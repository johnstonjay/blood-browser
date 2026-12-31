# Draft upstream PR: cookie jar descriptors (not posted)

Not opened on context-dot-dev/blood-browser.

## Title

Pass a stdio MCP cookie jar on inherited descriptors

## Body

`--cookie-jar-fd IN_FD,OUT_FD` reads a cookie jar at startup and writes it
at exit. The browser does not write the jar to a path.
