# ADR 0003: Ephemeral cookies and profile

## Context

`--cookie-jar` writes a plaintext JSON file of cookie values, mode 600.
A CDP `--user-data-dir` writes `blood-storage.json` with cookies and
localStorage in plaintext. Logged-in medical sessions would leave those
values on disk.

Encryption at rest needs a key, a KDF, and a new file format. An ephemeral
mode needs none of that.

## Decision

Add `--ephemeral`. It keeps cookies in memory for the life of the process.
It refuses `--cookie-jar`. With CDP or WebDriver it neither loads nor saves
`blood-storage.json`.

Persistent jars and profiles stay plaintext. Callers that need persistence
must not use those files for logged-in sessions until a later encryption
change.

## Rationale

This is the smallest change that stops cookies and profile data from being
written at rest. A login lasts for the browser process, which is enough for
a sandboxed session.

## Alternatives rejected

- Encrypt cookie jars and profiles now. Rejected for this change: key
  handling is a larger design, and a wrong KDF is worse than not writing
  the file.
- Change the default to ephemeral. Rejected: that would break existing
  `--cookie-jar` and `--user-data-dir` users without a flag.

## Consequences

`--ephemeral` sessions lose cookies when the process exits. Disk jars and
profiles remain plaintext unless the caller avoids them. The font index
`fonts.idx` can still be written under the cache directory. It stores font
paths, sizes, modification times, font names, and character coverage. It does
not hold cookies or page content.
