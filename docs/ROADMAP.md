# Roadmap

## Completed in this foundation
- Unified architecture and project boundaries.
- Dependency-free core contracts.
- Consent, task-state, evidence, and owner-isolated memory reference logic.
- JSON schemas, manifest, onboarding docs, CI, and unit tests.

## Next engineering milestones
1. Obtain canonical ICIF-Next source package; merge via adapter, not wholesale replacement.
2. Obtain ACE source/specification and confirm whether `chatvault-memory` is ACE or only a related storage utility.
3. Add signed identity and grant verification (cryptographic keys, replay protection, canonical serialization).
4. Implement persistent audit storage and encrypted ACE backend.
5. Implement MCP server/client and A2A adapter with integration tests.
6. Add provider adapters one at a time; never use mock success as evidence of real connectivity.
7. Add sandboxed worker protocol and resource metering.
8. Independent security review and threat modeling before public production deployment.
9. Publish the new public GitHub repository and enable CI.

## Acceptance gate for production
No production claim until identity, cryptographic authorization, durable audit, secure storage, adapter conformance, revocation under active jobs, rate limits, observability, backup/restore, and independent security review pass.
