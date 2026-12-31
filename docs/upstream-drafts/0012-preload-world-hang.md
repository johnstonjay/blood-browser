# Draft upstream issue: preload world test hangs (not posted)

This text is a draft for Jay. It has not been opened on
context-dot-dev/blood-browser.

## Title

`Page.addScriptToEvaluateOnNewDocument` test hangs with an empty source

## Body

The test `a preload with nothing to run makes its named world only when it is to run at once` in `pkg/app/cdp_nav_tests.blood` does not finish.

It calls `Page.addScriptToEvaluateOnNewDocument` with an empty `source`, `worldName` `utility`, and `runImmediately` false, then true. The command does not return within 120 seconds.

This reproduces on upstream `main` at `e620d27` with Blood 0.0.21, and on the Blood 0.0.28 bump with Blood 0.0.28. It is not introduced by a later change in this fork.

CI in the fork skips this one test until upstream fixes the hang.
