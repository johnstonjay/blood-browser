# Security

## Reporting a problem

Please don't open a public issue for a security problem. Report it privately
through GitHub's private vulnerability reporting: on the repository page, open
**Security**, then **Report a vulnerability**. Include the version
(`blood-browser --version`), how you ran it, and a page or script that shows the
problem if you have one. We'll answer there and agree on a date before anything
is made public.

## What to expect from Blood Browser

Be clear about what this program is and isn't:

- **There has been no security audit.** The HTML, CSS, JavaScript, image, font
  and network code is new and hasn't been reviewed by an outside party.
- **Worker processes are not a sandbox.** Pages run in separate processes so
  that one page's crash or memory doesn't take others down. That separation is
  not a security boundary between users. Don't run pages for tenants you don't
  trust in the same service, and don't run it on a machine with secrets you
  can't afford to lose.
- **The control ports are trusted.** Anyone who can reach the CDP, WebDriver,
  HTTP or MCP port can drive the browser, read its pages and cookies, and make
  it fetch any address it can reach. Keep them on `127.0.0.1`, set a token
  (`BLOOD_BROWSER_TOKEN`), and never expose them to the internet.

Only the latest release gets fixes.

## This fork

Source builds of this fork use Blood 0.0.28. Do not rebuild it with Blood
0.0.21 or any other toolchain through 0.0.23: those compilers are covered by
memory-safety advisories, including GHSA-3fm7-8g2x-5g6g.

The TLS stack is still first-party and unaudited. It now checks OCSP staples
when a server sends one, refuses must-staple certificates without a valid
staple, and can require a staple with `--require-ocsp`. It still does not
fetch OCSP or CRLs. `--pin-spki` can pin a host to a known public key.
Cookies and profiles are still stored as plaintext JSON unless the process
is started with `--ephemeral`, which keeps them in memory and writes neither
a cookie jar nor `blood-storage.json`. Until later changes land, use this
build for public pages inside the sandbox wrapper, with no logins. See
[docs/SECURITY-SETUP.md](docs/SECURITY-SETUP.md).
`--allow-hosts` refuses requests to hosts that are not listed.
An OCSP issuer must be the certificate that signed the leaf. A malformed
`--pin-spki` stops startup. MCP can take the same host, staple, pin, and
ephemeral flags, and `--mcp-guard` refuses form-changing tools.
