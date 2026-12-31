# Draft upstream PR: ephemeral cookies and profile (not posted)

Not opened on context-dot-dev/blood-browser.

## Title

Add --ephemeral so cookies and profiles stay in memory

## Body

`--cookie-jar` and `--user-data-dir` store cookie values as plaintext JSON.
`--ephemeral` keeps them in memory, refuses a cookie jar, and skips profile
load and save.
