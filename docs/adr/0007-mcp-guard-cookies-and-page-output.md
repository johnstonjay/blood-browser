# ADR 0007: MCP guard blocks cookies

## Context

`--mcp-guard` refused form changes and off-list navigation. The cookies
tool can still return session cookie names, and screenshot, HTML, and
Markdown can return medical page content to the agent.

## Decision

`--mcp-guard` also refuses the cookies tool.

Screenshot, HTML, and Markdown stay available so the operator can read a
page. Their output must stay inside the sandbox session folder. That folder
is wiped when the session ends. The guard does not write those results
anywhere else.

## Rationale

Cookie reads are a direct session leak to the agent. Page reads are the
reason to open the portal, so they stay, with the output confined to the
wiped folder.

## Alternatives rejected

- Block screenshot, HTML, and Markdown as well. Rejected: the operator
  could no longer read the portal through MCP.
- Leave cookies available under the guard. Rejected: a prompt injection
  could ask for the cookie list.

## Consequences

A guarded MCP session cannot list cookies. Page captures remain possible
and must not be copied out of the session folder.
