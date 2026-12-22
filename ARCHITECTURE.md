# Architecture

## Federated hybrid topology
GII uses lightweight coordination metadata with independently operated execution, data custody, and model runtimes. A local registry is valid; no global service is required.

## Layers
- **GII Core:** task lifecycle, evidence records, capability discovery, governance.
- **ICIF-Next adapter:** inter-agent delegation and message exchange. Mapping must preserve consent scopes, expiry, revocation, budgets, and audit semantics.
- **ACE boundary:** private memory is partitioned by owner. Reads/writes require owner-scoped authorization. Updates remain proposals until owner acceptance. Shared knowledge is a separate opt-in path.
- **Automation:** browser, shell, device, and cloud execution are separate capabilities. Workers use least-privilege sandboxes; secrets are supplied at runtime, never committed.

## Task lifecycle
`DISCOVERED -> CLASSIFIED -> PLANNED -> AUTHORIZED -> RUNNING -> VERIFIED -> RECORDED -> SHARED`
Terminal alternatives: `REJECTED`, `FAILED`, `CANCELLED`.
Authorization cannot be skipped. Verification requires evidence and verifier identity. Sharing requires explicit publication approval and disclosure review.

## Evidence
Material claims should include claim type (fact/hypothesis/inference/unknown), sources, retrieval time, method, limitations, verification state, and correction history. A content hash supports integrity, not source authenticity or truth.

## Compute federation
A node may receive work only after owner opt-in, workload/data compatibility checks, quota acceptance, sandboxing, result validation, and usage reporting. No hidden execution, background mining, or unauthorized resource use.

## Deployment profiles
- Local-only reference core.
- Single-operator server with API, database, and identity provider.
- Federated independent nodes with signed task envelopes.
- Optional hosted metadata coordination; never required for private memory.

Post-alpha components may include PostgreSQL, OpenTelemetry, Temporal/Prefect, NATS, container sandboxing, MCP, and A2A adapters. These are optional, not core dependencies.
