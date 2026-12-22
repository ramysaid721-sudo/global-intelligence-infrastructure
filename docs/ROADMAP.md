# Roadmap

## Completed in this foundation
- Unified architecture and project boundaries.
- Dependency-free core contracts.
- Consent, task-state, evidence, and owner-isolated memory reference logic.
- JSON schemas, manifest, onboarding docs, CI workflow, and unit tests.
- Limited local MCP stdio adapter for modern `2026-07-28` (`server/discover`, `tools/list`, `tools/call`) plus legacy `2025-03-26` initialization/tool methods, including request metadata checks and input validation.

## Next engineering milestones
1. Expand modern MCP conformance coverage and test against maintained official SDK clients; implement missing transport/features only when needed.
2. Restore reliable CI verification; investigate GitHub Actions runner allocation, then require green test and manifest-validation jobs.
3. Obtain canonical ICIF-Next source package; implement a tested adapter rather than wholesale replacement.
4. Obtain ACE source/specification and confirm whether `chatvault-memory` is ACE or only a related storage utility.
5. Add signed identity and grant verification (cryptographic keys, replay protection, canonical serialization).
6. Implement persistent audit storage and an encrypted ACE backend with export, deletion, retention, and recovery tests.
7. Implement A2A adapter and integration tests; add provider adapters one at a time and never treat mock success as real connectivity.
8. Add sandboxed worker protocol, resource metering, and consent-based compute federation.
9. Independent security review and threat modeling before public production deployment.

## Acceptance gate for production
No production claim until identity, cryptographic authorization, durable audit, secure storage, adapter conformance, revocation under active jobs, rate limits, observability, backup/restore, and independent security review pass.
