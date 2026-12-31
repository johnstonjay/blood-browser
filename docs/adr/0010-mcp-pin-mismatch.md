# ADR 0010: MCP names an SPKI pin mismatch

## Context

The CLI says the public key does not match the SPKI pin and exits 4. MCP
navigation reports the same failure as `net::ERR_CERT_AUTHORITY_INVALID`,
which does not say that a pin failed.

## Decision

When an MCP navigation fails because of an SPKI pin mismatch, the tool
error says it was a pin mismatch and names the host. The error does not
include the pin or any other key material. CDP keeps the Chrome error
name.

## Rationale

The operator needs to tell a pin failure from an untrusted certificate.
The host is already in the navigation URL. The pin is not needed to
explain the failure.

## Alternatives rejected

- Change the CDP error name too. Rejected: CDP clients expect the Chrome
  name.
- Include the expected pin in the MCP error. Rejected: the request says
  the error must not carry key material.

## Consequences

An MCP client can stop and report a pin mismatch without reading the
browser's standard error.
