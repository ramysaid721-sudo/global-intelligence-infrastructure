# GII MCP stdio reference adapter

The repository includes a minimal, dependency-free Model Context Protocol (MCP) server over standard input/output. It now has a limited stateless implementation for MCP `2026-07-28` and retains legacy `2025-11-25` and `2025-03-26` initialize-handshake paths.

## Run

From the repository root with Python 3.10 or newer:

```bash
python -m gii.mcp_server
```

After installing the package:

```bash
gii-mcp
```

The process reads one JSON-RPC message per line from stdin and writes one response per line to stdout. Diagnostics must not be written to stdout because it is the protocol transport.

## Exposed tools

- `gii.status`: report in-memory status and object counts.
- `gii.grant.create`: create a scoped consent grant with an expiry and optional cumulative budget.
- `gii.task.create`: create a task in DISCOVERED state.
- `gii.task.plan`: classify and plan a task.
- `gii.task.authorize`: authorize a planned task against a grant.
- `gii.task.start`: revalidate consent and start an authorized task.
- `gii.audit.verify`: verify the in-memory audit hash chain.
- `gii.gpp.project.validate`: stateless GPP 1.0 project manifest validation.
- `gii.gpp.publication.validate`: stateless validation of a pending publication proposal.
- `gii.gpp.receipt.validate`: stateless validation of a platform publication receipt.

The adapter does not execute arbitrary code or automatically run tasks. A successful `gii.task.start` only changes the reference task state to RUNNING.

## Important security and deployment limitations

This is a protocol adapter for local integration development, not a production security boundary:

- State is held in process memory and disappears when the process exits.
- The server has no authenticated caller identity. A client able to access the process can submit owner and grant fields; these fields are not proof of identity.
- Consent grants are not cryptographically signed and there is no key management or replay protection.
- The audit chain is mutable in memory and is not immutable or remotely anchored.
- There is no network listener, multi-tenant isolation layer, durable database, or production authorization service.

Run it only in a trusted local environment. Do not expose it as a network service or use it to authorize real-world high-impact actions. Production deployment requires authenticated identity binding, signed grants, durable encrypted storage, isolation, rate limits, and an independent security review.

## Protocol scope

The adapter supports these protocol paths over stdio:

- Modern `2026-07-28`: `server/discover`, `tools/list`, and `tools/call`, with per-request protocol metadata, required client capabilities, `resultType`, server identity metadata, and cache hints on discovery/list results.
- Legacy `2025-11-25` and `2025-03-26`: `initialize`, `ping`, `tools/list`, and `tools/call`. The initialize request must include `protocolVersion`, an object-valued `capabilities`, and `clientInfo` with non-empty `name` and `version`; both `initialize` and `notifications/initialized` are required before legacy requests. Legacy requests may also carry an ordinary `_meta` object (for example, a progress token) after the handshake; the metadata cannot replace or bypass the handshake.

This is deliberately a limited subset, not full MCP conformance. It does not implement Streamable HTTP, `subscriptions/listen`, resources, prompts, multi-round-trip requests, pagination, or extensions. The stateless protocol requires `_meta` on every modern request, including `protocolVersion`, `clientCapabilities`, and `clientInfo` with non-empty `name` and `version`; all three are validated per request, including `server/discover`. Unknown modern tool names return JSON-RPC Invalid Params, while invalid tool arguments are returned as tool execution errors.

Specification references: https://modelcontextprotocol.io/specification/2026-07-28 and https://modelcontextprotocol.org/specification/2026-07-28/schema
