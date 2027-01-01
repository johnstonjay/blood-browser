# ADR 0008: Release screenshot and evaluate after a secret leaves the page

## Context

After a `--secret` fill, screenshot and evaluate stayed off for the rest of
the browser session. Evaluate can read a filled field from the DOM, and a
screenshot can show it. Once that field is gone, those tools no longer
expose the filled value. Redaction of secret values in logs, errors, and
text output is a separate control and stays in place.

## Decision

Screenshot and evaluate stay off only while a field that received a secret
still holds a value on the same document. They turn back on when the tab
makes a real navigation away from that document, or when every such field
is cleared or removed. A hash change is not a navigation. A new document
loader is.

## Consequences

A later page can be screenshotted and evaluated. Text results are still
redacted. The filled value is not kept in the release check beyond the
live field.
