# GII Reference Node (JavaScript)

This is a minimal, dependency-free JavaScript implementation of GIC 1.0. It is
provided to demonstrate that a compatible node does not need Python or the
GII Python package.

## Requirements and tests

- Node.js 18 or newer.
- No third-party dependencies.
- From this directory: `npm test`.

The tests consume the same three canonical JSON fixtures used by the Python
reference implementation. They check valid documents, representative malformed
documents, and the read-only node behavior.

## Run the node

From the repository root:

```bash
node reference-node-js/src/stdio.mjs examples/gic-node-manifest.json
```

Send one JSON request per line:

```json
{"id":"health-1","method":"gii.node.health"}
{"id":"discover-1","method":"gii.node.discover"}
```

The node responds with one JSON object per input line. It exposes only health
and manifest discovery. Task execution, authorization, consent verification,
identity, persistence, and network transport are intentionally absent.

## Security boundary

A valid manifest is a self-description, not authenticated identity or proof
that the node can perform its declared capabilities. The node must not be
exposed as an execution service. The stdio process is a local reference
demonstration, not a production server.

## Interoperability

GIC is the shared data contract; this implementation is one language-specific
reference. Other implementations may use Rust, Go, Java, C#, Swift, Kotlin,
C++, or another language, provided they preserve the GIC fields and security
semantics. A transport adapter (MCP, A2A, HTTPS, queue, or IPC) is a separate
component and must preserve task IDs, idempotency keys, scopes, consent
references, evidence, provenance, and terminal status.


## Local registry demonstration

The package exports `validateRegistryEntry` and `createLocalRegistry`.
The registry is deliberately process-local. Registration checks the exact
manifest bytes against the declared SHA-256 digest, validates the GIC manifest,
and checks the declared node ID. Search can filter by capability and protocol.
It does not authenticate publishers or persist entries.
