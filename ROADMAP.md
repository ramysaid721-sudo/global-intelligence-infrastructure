# Roadmap

## Completed in this foundation
- Unified architecture and project boundaries.
- Dependency-free core contracts.
- **GIC 1.0 published:** language-neutral node manifest, task envelope, task result, JSON Schemas, Python structural validators, example manifest, and baseline conformance requirements. It is a data contract and does not replace MCP or A2A.
- Consent, task-state, evidence, and owner-isolated memory reference logic.
- JSON schemas, manifest, onboarding docs, CI workflow, and unit tests.
- Limited local MCP stdio adapter for modern `2026-07-28` (`server/discover`, `tools/list`, `tools/call`) plus legacy `2025-03-26` initialization/tool methods, including request metadata checks and input validation.

## Next engineering milestones
1. Publish independent reference implementations of GIC 1.0 in at least one non-Python language and create cross-language golden test vectors.
2. Expand modern MCP conformance coverage and test against maintained official SDK clients; implement missing transport/features only when needed.
3. Restore reliable CI verification; investigate GitHub Actions runner allocation, then require green test and manifest-validation jobs.
4. Obtain canonical ICIF-Next source package; implement a tested adapter rather than wholesale replacement.
5. Obtain ACE source/specification and confirm whether `chatvault-memory` is ACE or only a related storage utility.
6. **Design completed:** [Identity and Consent Architecture](IDENTITY_AND_CONSENT_ARCHITECTURE.md) defines authentication, owner-approved consent, authorization, key lifecycle, replay/idempotency, revocation, and audit trust boundaries. Implementation remains gated on selecting and reviewing deployment components.
7. Implement a durable authenticated-principal adapter, a versioned signed-consent format using a maintained cryptographic library, and transactional persistence for revocation, replay/idempotency, and audit. Keep the MCP facade read-only until end-to-end negative tests pass.
8. Implement persistent audit storage and an encrypted ACE backend with export, deletion, retention, and recovery tests.
9. Implement A2A adapter and integration tests; add provider adapters one at a time and never treat mock success as real connectivity.
10. Add sandboxed worker protocol, resource metering, and consent-based compute federation.
11. Independent security review and threat modeling before public production deployment.

## Acceptance gate for production
No production claim until identity, cryptographic authorization, durable audit, secure storage, adapter conformance, revocation under active jobs, rate limits, observability, backup/restore, and independent security review pass.


## GIC interoperability expansion

- Added a dependency-free JavaScript reference implementation of GIC 1.0 with local read-only discovery and health methods.
- Added a registry-entry schema and example plus a capability-registry/planner design contract.
- Added JavaScript local registry reference behavior and Python/JavaScript structural validators for registry entries, including digest, expiry, status, and discovery constraints.
- Next: add shared cross-language golden fixtures for registry validation and run positive/negative conformance locally and in CI, then design authenticated registry publication and query without mixing discovery with trust or execution.
