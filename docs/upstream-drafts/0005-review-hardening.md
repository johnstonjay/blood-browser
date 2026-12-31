# Draft upstream PR: review hardening (not posted)

This text is a draft for Jay. It has not been opened on
context-dot-dev/blood-browser.

## Title

Bind OCSP issuers to the leaf signature and tighten host pins

## Body

### Why

An OCSP staple was accepted when a look-alike issuer with the same subject
signed it. Pin hosts and MCP flags also needed the same checks as the CLI.

### What changed

- Verify the OCSP issuer with the leaf signature.
- Normalize pin hosts, reject malformed pins, and allow more than one pin
  per host.
- Pass the hardening flags through MCP, add `--mcp-guard`, and refuse
  `file://` under a CDP allowlist.

### Proof

`pkg/tls12/tools/ocsp_staple.py` and `tests/net/allow_hosts.py`.
