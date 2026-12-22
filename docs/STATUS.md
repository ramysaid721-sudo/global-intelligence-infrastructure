# GII publication and engineering status

Last reviewed: 2026-12-22

## Published implementation

- Dependency-free Python reference core, CLI, package metadata, schemas, example manifest, tests, and Apache-2.0 license.
- Consent grants with scope, expiry, revocation, and cumulative budgets.
- Task lifecycle with engine-controlled authorization, execution, verification, recording, sharing, rejection, failure, and cancellation transitions.
- Evidence-gated task verification: evidence must be explicitly marked `verified`, include sources and a method, and its digest is checked again before recording.
- Separate `task:share` consent is required before a recorded task can be shared.
- Minimal MCP stdio reference adapter supporting a limited modern `2026-07-28` subset (`server/discover`, `tools/list`, `tools/call`) and legacy `2025-11-25` / `2025-03-26` initialize/initialized/tools paths. Modern requests validate `protocolVersion`, `clientCapabilities`, and non-empty `clientInfo`; legacy initialization validates `protocolVersion`, `capabilities`, and `clientInfo`; ordinary legacy request `_meta` is accepted only after the handshake.
- Default `gii-mcp` CLI entrypoint now uses a read-only security facade exposing only `gii.status` and `gii.audit.verify`. Mutating and execution tools are blocked because the reference adapter does not authenticate owner identity. The lower-level `GIIStdioServer` remains a development/test adapter and must not be exposed to untrusted clients.
- ACE and ICIF-Next adapter contracts, onboarding documentation, governance, security, architecture, and roadmap.
- The signed-consent verifier now makes its in-process replay check-and-reserve atomic with a lock, with a concurrent duplicate-operation test.
- Added a file-backed SQLite consent state store for persistent revocations and owner-scoped operation reservations. SQLite transactions plus a primary-key uniqueness constraint coordinate concurrent connections/processes on the same local host. The verifier can optionally use this store to atomically check revocation and reserve an operation. This is not distributed storage and is not connected to MCP.
- A standalone HMAC-SHA256 signed-consent reference module was added. It binds owner, subject, scopes, expiry, and nonce; verifies against an upstream authenticated owner ID; and tracks owner-scoped operation IDs in memory to reject replays. It is not wired into MCP and does not establish identity, secure key custody, durable replay protection, or production authorization.
- A transport-neutral identity and consent architecture specification was added in `docs/IDENTITY_AND_CONSENT_ARCHITECTURE.md`. This is a design artifact only; no identity provider, key store, database, or mutating integration has been implemented.
- GitHub Actions test workflow scoped to source/test changes, plus a manual-only permissionless hosted-runner diagnostic workflow.

## Test inventory and verification

- 29 core tests, 32 reference MCP adapter tests, 7 secure MCP facade tests, 15 signed-consent tests, and 7 SQLite consent-store tests are present (90 total).
- The current 90-test suite has not been executed successfully in this session. Test presence is not test success.
- Earlier, the hardened 0.2.1 core passed 21/21 tests, manifest validation, and bytecode compilation in a local review checkout. That evidence predates the current MCP adapter and later lifecycle changes.
- Test workflow runs 112–119 (IDs 51035642107, 51035647386, 51035688111, 51035697204, 51035790172, 51035812397, 51036867702, and 51036873981) completed with failure before test execution could be observed; inspected job details have `steps: null` and no logs URL. Runs 118 and 119 are the latest observed runs. These results do not establish a test assertion failure.
- The latest completed runner probe inspected (run 51029931661) failed before diagnostic execution could be observed; its job also had no step details or downloadable logs. Earlier probe runs show the same pattern.
- Test runs 51033792976, 51033716475, 51033710270 and earlier test run 51029931614, as well as probe run 51029931661, completed as failures without executing steps. The test workflow now runs only for source, test, schema, example, package-metadata, or workflow changes; the runner diagnostic is manual-only to avoid redundant executions.
- The official GitHub status page reported Actions operational on 2026-12-22, with no incident listed for that date. This does not rule out a repository/account-specific runner eligibility or provisioning issue.
- The available connector cannot inspect account billing/usage restrictions, hosted-runner eligibility, or detailed check-run annotations. The exact cause remains unknown; cloud CI is unverified. No evidence currently shows that the test assertions themselves failed.
## Current implementation boundaries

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

1. Restore hosted-runner execution or establish a verified alternate free CI path; then run all 90 tests, manifest validation, and compilation.
2. Validate the read-only MCP facade and legacy/modern paths against maintained official SDK clients. Do not re-enable mutating tools until authenticated identity and signed consent are implemented.
3. Follow the new identity/consent architecture specification: choose and review an authenticated-principal integration and maintained signature library, then implement secure key custody/rotation, transactional durable replay protection, revocation, and append-only audit storage.
4. Design encrypted durable ACE storage with owner isolation, export, deletion, retention, and recovery tests.
5. Implement and test real ICIF-Next and ACE adapters against canonical source versions.
6. Build A2A and sandboxed worker integrations, then resource metering and consent-based compute federation.
7. Require independent security review before production deployment.

A passing test suite validates only the tested reference implementation. It does not establish production security, global federation, or scientific correctness of every contributed claim.
