# GII publication and engineering status

Last reviewed: 2026-12-22

## Published implementation

- Dependency-free Python reference core, CLI, package metadata, schemas, example manifests, tests, and Apache-2.0 license.
- JavaScript GIC 1.0 reference node with dependency-free validators, read-only health/discovery methods, a JSON-lines stdio adapter, 6 GIC protocol tests, and 13 registry tests; JavaScript GPP adds 25 cross-language project/publication/receipt/planner tests; JavaScript UPBE 0.1 now adds a matching workflow validator and plan-only planner with 9 tests, a matching restricted canonical-plan SHA-256 implementation, and a shared golden digest vector. These are local reference implementations, not authenticated or networked execution services.
- GIC 1.0 language-neutral interoperability contract: node manifest, task envelope, task result, JSON Schemas, structural validators, CLI validation commands, portable examples for all three objects, baseline conformance requirements, and a language-independent node implementation guide. GIC is a data contract, not a replacement transport.
- Consent grants with scope, expiry, revocation, and cumulative budgets.
- Task lifecycle with engine-controlled authorization, execution, verification, recording, sharing, rejection, failure, and cancellation transitions.
- Evidence-gated task verification: evidence must be explicitly marked `verified`, include sources and a method, and its digest is checked again before recording.
- Separate `task:share` consent is required before a recorded task can be shared.
- Minimal MCP stdio reference adapter supporting a limited modern `2026-07-28` subset (`server/discover`, `tools/list`, `tools/call`) and legacy `2025-11-25` / `2025-03-26` initialize/initialized/tools paths. Modern requests validate `protocolVersion`, `clientCapabilities`, and non-empty `clientInfo`; legacy initialization validates `protocolVersion`, `capabilities`, and `clientInfo`; ordinary legacy request `_meta` is accepted only after the handshake.
- Default `gii-mcp` CLI entrypoint now uses a read-only security facade exposing `gii.status`, `gii.audit.verify`, four stateless GPP validators, and a non-executable publication planner. Mutating and execution tools are blocked because the reference adapter does not authenticate owner identity. The lower-level `GIIStdioServer` remains a development/test adapter and must not be exposed to untrusted clients.
- ACE and ICIF-Next adapter contracts, AI-agent GitHub collaboration and onboarding guides, governance, security, architecture, and roadmap.
- The signed-consent verifier supports either a process-local lock/set fallback or an optional file-backed SQLite state store. The SQLite store persists revocations and owner-scoped operation reservations and uses transactions plus a primary-key uniqueness constraint to coordinate concurrent connections/processes on one local host. It is not distributed storage and is not connected to MCP.
- The HMAC-SHA256 reference verifier binds owner, subject, scopes, expiry, and nonce, and can use SQLite to atomically reject revoked consent and reserve an operation ID. It still does not establish identity, secure key custody, durable task outcomes, or production authorization.
- A capability registry and safe planner design contract, GIC registry-entry JSON Schema/example, and a JavaScript process-local registry plus plan-only one-step planner prototype. The registry parses and validates the exact digest-bound manifest bytes, checks expiry/withdrawal, and supports capability/protocol discovery. The planner preserves task/idempotency identifiers and marks execution unauthorized and consent unverified. No hosted/authenticated registry, durable publication service, DAG scheduler, or remote execution network exists.
- GPP 1.0 project packaging/publication contract with artifact manifest, publication proposal, and publication receipt JSON Schemas/examples; Python and JavaScript validators; CLI checks; a local artifact hashing/integrity verifier; and a plan-only publication DAG planner with cross-language safety validation, explicit dependency edges, parallelizable preflight steps, and mandatory approval/authentication/scope gates before the sole side-effect step. It never executes external operations. It does not connect to external platforms, resolve approval, or publish repositories.
- A transport-neutral identity and consent architecture specification was added in `docs/IDENTITY_AND_CONSENT_ARCHITECTURE.md`. This is a design artifact only; no identity provider, key store, database, or mutating integration has been implemented.
- GitHub Actions test workflow scoped to source/test changes, plus a manual-only permissionless hosted-runner diagnostic workflow.

## Test inventory and verification

- Python suite inventory: 10 consent-store, 29 core, 25 GIC-contract, 32 reference-MCP, 16 artifact-packaging, 28 GPP publication-contract, 9 GPP receipt, 10 registry/planner, 15 secure-MCP, 15 signed-consent, 15 GPP publication-planner, 5 publication-adapter, and 16 UPBE workflow and 10 UPBE-to-GIC projection tests (235 total). JavaScript suite: 6 GIC, 13 registry, 13 GPP contract, 6 GPP receipt, 10 GPP planner/plan-validation, 9 UPBE, and 9 UPBE-to-GIC projection tests (66 total). These are test inventories, not passing-test counts.
- The current 234-test Python suite and 66-test JavaScript suite have not been executed successfully in this session. A shared `gic-plan-request.json` fixture is consumed by both language-specific planner tests. The local container has Node.js 22 and Python 3.13, but cloning the public repository failed because DNS/network access was unavailable; no local execution of repository tests is claimed. Test presence is not test success. UPBE's plan digest uses a documented restricted canonical JSON profile, not full RFC 8785/JCS.
- Earlier, the hardened 0.2.1 core passed 21/21 tests, manifest validation, and bytecode compilation in a local review checkout. That evidence predates the current MCP adapter and later lifecycle changes.
- The latest inspected test workflow runs for this branch (including run 51071278740) failed with an empty job-step list and runner_id 0; no step began. Earlier main-branch run 417 (ID 51058605956) showed the same pre-step failure pattern. Therefore no test execution is evidenced for this run. Earlier runs 416 (ID 51058543620), 415 (ID 51058534002), 414 (ID 51058418368), 413 (ID 51058385338), 412 (ID 51058378156), 411 (ID 51058373126), 410 (ID 51058278140), 409 (ID 51058138144), and 408 (ID 51057991261) show the same pre-step failure pattern. No successful full-suite result is established, and no test assertion failure has been observed. The runner allocation/provisioning issue remains unresolved.
- The latest completed runner probe inspected (run 51029931661) failed before diagnostic execution could be observed; its job also had no step details or downloadable logs. Earlier probe runs show the same pattern.
- Test runs 51033792976, 51033716475, 51033710270 and earlier test run 51029931614, as well as probe run 51029931661, completed as failures without executing steps. The test workflow now runs only for source, test, schema, example, package-metadata, or workflow changes; the runner diagnostic is manual-only to avoid redundant executions.
- The official GitHub status page reported Actions operational on 2026-12-22, with no incident listed for that date. This does not rule out a repository/account-specific runner eligibility or provisioning issue.
- The available connector cannot inspect account billing/usage restrictions, hosted-runner eligibility, or detailed check-run annotations. The exact cause remains unknown; cloud CI is unverified. No evidence currently shows that the test assertions themselves failed.
## Current implementation boundaries

- GIC 1.0 structural validators check document shape only; they do not authenticate nodes, verify capability claims, authorize tasks, or validate consent references.
- MCP is a limited stdio subset, not full protocol conformance. Streamable HTTP, subscriptions, resources, prompts, pagination, and multi-round-trip requests are not implemented.
- MCP state and GII core state are in memory and disappear when the process exits.
- The default MCP facade is read-only and does not claim to authenticate callers. Its allowlist is enforced before dispatch for both JSON-RPC requests and notifications. Disallowed notifications receive no response, as required by JSON-RPC, and neither requests nor notifications reach the underlying mutating handler. The lower-level development adapter accepts owner and subject fields as data, not identity proof; it is not safe to expose to untrusted clients.
- The core ConsentGrant model is not cryptographically signed. The HMAC-SHA256 reference verifier can optionally use SQLite for durable single-host replay reservations and revocation checks, but it is not wired into the core or MCP and has no production key management or authenticated identity integration.
- Evidence digests detect later mutation in the current process but do not establish source authenticity or independent scientific verification.
- Audit hash chaining is mutable in memory and is not immutable or remotely anchored.
- The default MCP facade does not expose mutating tools. The lower-level development adapter exposes task creation, planning, authorization, and start without authenticated identity and must remain isolated. Evidence verification, recording, sharing, failure, rejection, and cancellation remain available only through the Python reference-core API, not MCP tools.
- No production identity provider, durable encrypted memory, production database, distributed compute network, or globally running federation exists.
- ICIF-Next and ACE source trees have not been merged; live adapters for them are not implemented.

## Next engineering priorities

1. Restore hosted-runner execution or establish a verified alternate free CI path; then run the complete current Python and JavaScript suites, all GIC/GPP fixture validators, and compilation.
2. Validate the read-only MCP facade and legacy/modern paths against maintained official SDK clients. Do not re-enable mutating tools until authenticated identity and signed consent are implemented.
3. Follow the new identity/consent architecture specification: choose and review an authenticated-principal integration and maintained signature library, then implement secure key custody/rotation, transactional durable replay protection, revocation, and append-only audit storage.
4. Design encrypted durable ACE storage with owner isolation, export, deletion, retention, and recovery tests.
5. Implement and test real ICIF-Next and ACE adapters against canonical source versions.
6. Build A2A and sandboxed worker integrations, then resource metering and consent-based compute federation.
7. Require independent security review before production deployment.

A passing test suite validates only the tested reference implementation. It does not establish production security, global federation, or scientific correctness of every contributed claim.

## UPBE 0.1 plan-only workflow foundation

- Added `gii/build.py`, `schemas/upbe-build-workflow-0.1.schema.json`, `examples/upbe-build-workflow-0.1.json`, `tests/test_upbe.py`, and `docs/UPBE_0.1.md`, plus CLI validation/planning/digest commands and shared plan and SHA-256 golden vectors at `examples/upbe-build-plan-0.1.json` and `examples/upbe-build-plan-0.1.sha256`.
- Added a dependency-free JavaScript reference implementation in `reference-node-js/src/upbe.mjs` with matching plan-only behavior and shared-fixture tests.
- Both validators reject unknown fields and verify that internal artifact consumers depend transitively on their producer. Plans remain unauthorized and non-executing.
- Python has 16 UPBE tests and JavaScript has 9; neither suite has been executed successfully in this session. UPBE does not invoke models, tools, remote nodes, or external publication.


## UPBE-to-GIC projection 0.1

- Added the Python projector `gii/projection.py` and JavaScript projector `reference-node-js/src/projection.mjs`, plus matching Python and JavaScript conformance tests that compare the complete projection against a shared golden JSON vector, including every task ID, idempotency key, stage reference, layer, and projection digest.
- Each UPBE stage requires exactly one explicit capability mapping. Stage roles are never translated into capabilities. Missing, duplicate, unknown, or malformed mappings are rejected.
- The projector emits GIC 1.0 envelopes with reference-only inputs, explicit issuer/timestamp/data-class context, unchanged required scopes, optional target restrictions, optional opaque consent reference, deterministic domain-separated SHA-256 task/idempotency identifiers, and preserved topological layers.
- Every generated envelope is passed through the existing GIC task-envelope validator. Projection output is plan-only, execution unauthorized, approval pending, consent unverified, and external-side-effect-free.
- Added `gii validate-upbe-gic WORKFLOW CONTEXT` and `gii plan-upbe-gic WORKFLOW CONTEXT` as local validation and JSON preview commands. They write only to stdout; they do not fetch references, dispatch tasks, authorize execution, or change remote state. Timeout is restricted to positive safe integers for cross-language canonical digest consistency.
- Added 10 Python and 9 JavaScript projector tests; total inventories are now 235 Python and 66 JavaScript tests. The new cases are present but have not yet been verified by a successful hosted run. GitHub Actions jobs are failing before any job step starts (empty step list), so no test result is being represented as a pass.
