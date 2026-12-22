# GII MCP stdio reference adapter

The repository includes a minimal, dependency-free Model Context Protocol (MCP) server over standard input/output. It currently targets the legacy `2025-03-26` protocol revision; it is not yet upgraded to the `2026-07-28` stateless protocol revision.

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

The adapter implements the legacy MCP JSON-RPC initialization, ping, tools/list, and tools/call methods over stdio. The current MCP specification revision `2026-07-28` removes the initialize/initialized handshake and ping, and adds `server/discover` plus per-request protocol metadata. This adapter has not yet implemented that revision. It intentionally does not claim full MCP specification conformance; validate against the target MCP client and its supported protocol revision before relying on it.

Specification references: https://modelcontextprotocol.io/specification/2026-07-28/basic and https://modelcontextprotocol.io/specification/2026-07-28/changelog
