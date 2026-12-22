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


## Project creation and publication expansion

- Added GPP 1.0 project artifact manifest and publication proposal contracts, JSON Schemas, examples, Python validators, CLI checks, and negative tests. The contract requires pending human approval and never marks a proposal execution-authorized.
- Next: implement an artifact packager with exact-byte digest verification, then a GitHub adapter that stages changes on a new branch and opens a pull request only after authenticated user approval; add equivalent adapters for GitLab and Hugging Face after platform-specific review.

## GIC interoperability expansion

- Added dependency-free JavaScript and Python reference implementations of GIC 1.0, including local registries and plan-only planners with explicit non-execution boundaries.
- Added a registry-entry schema and example plus a capability-registry/planner design contract, shared registry fixture checks, and negative tests for digest, expiry, scopes, data classes, and malformed inputs.
- Next: run cross-language positive and negative conformance vectors locally and in CI, then design an authenticated registry publication and query service without mixing discovery with trust or execution.


## UPBE 0.1 foundation

- Added a language-neutral plan-only project-build workflow contract, JSON Schema, portable example, Python structural/DAG validator, deterministic parallel-layer planner, CLI validation/planning commands, and negative tests.
- Added a dependency-free JavaScript UPBE 0.1 validator and plan-only planner; Python and JavaScript now enforce transitive artifact producer/consumer dependencies and closed-schema field validation against the shared workflow example.
- Next: shared positive/negative cross-language conformance vectors, a specified canonical JSON profile and immutable plan digest for approval binding, and a non-executing orchestration interface. Runtime dispatch remains out of scope until identity, consent, sandboxing, idempotency, and audit controls are production-grade.
