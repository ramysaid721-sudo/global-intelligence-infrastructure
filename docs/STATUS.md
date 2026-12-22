# GII publication and engineering status

Last reviewed: 2026-12-22

## Published to the public repository

- Python reference core, CLI, package metadata, and unit tests.
- Minimal dependency-free MCP stdio adapter with status, consent grant, task planning, authorization, start, and audit verification tools.
- Example manifest and task, consent, evidence, and manifest schemas.
- Architecture, governance, security, contribution, integration, MCP limitations, and status documentation.
- ACE and ICIF adapter contracts, onboarding guide, roadmap, and agent instructions.
- Apache-2.0 license, GitHub Actions test workflow, and a minimal permissionless hosted-runner diagnostic workflow.

## Verification evidence

- The original foundation archive passed 15/15 unit tests and manifest validation.
- The hardened 0.2.1 source passed 21/21 unit tests, manifest validation, and Python bytecode compilation in a local review checkout before the MCP adapter was added.
- Fifty automated test cases are present in the repository: 22 core tests and 28 MCP adapter tests. The latest addition tests that direct `Task.transition()` calls cannot mark tasks VERIFIED, RECORDED, SHARED, or FAILED; these newly expanded tests have not yet been executed in a local checkout in this session., including coverage for modern stateless discovery without a legacy handshake, per-request metadata, result/cache fields, unsupported versions, invalid client capabilities, modern unknown-tool errors, and required legacy initialization plus protection against bypassing the handshake with request metadata. The MCP tests have not yet been executed in a local checkout in this session.
- The reference core now requires engine authority for direct transition calls into AUTHORIZED, RUNNING, VERIFIED, RECORDED, SHARED, and FAILED. This is an API-level guard only; mutable Python objects and in-memory state mean it is not a security boundary.
- The MCP adapter now enforces the input schemas it advertises: required properties, rejection of additional properties, primitive types (including rejecting booleans where integers are required), minimum lengths/counts, and string array items. Invalid non-object JSON-RPC params and unsupported JSON-RPC versions are rejected as invalid requests; JSON-RPC notifications without an id receive no response.
- GitHub Actions runs 20–24 failed before a runner was assigned. Run 24 showed runner_id=0 and an empty steps array; this does not establish a code-test failure.
- Runs 25–28 also completed with failure before runner allocation. The latest inspected job (run 28) had runner_id=0, an empty steps array, and no runner name. The repeated pattern across both ubuntu-latest and ubuntu-22.04 strongly indicates a GitHub Actions runner provisioning/availability issue, but the exact platform-side cause is not exposed by the available job metadata.
- The test workflow uses ubuntu-22.04 and Python 3.12. Remote CI is not confirmed successful; no test step has run in the failed jobs inspected above.
- Added `.github/workflows/runner-probe.yml`, a deliberately minimal public-repository workflow using `ubuntu-latest`, no actions, and `permissions: {}`. On commit `cf2dbed9`, both the probe (run 1, job 157449541911) and normal tests (run 69, job 157449542528) failed before execution: both had `runner_id=0`, empty `runner_name`, and `steps=[]`. This strongly isolates the issue to hosted-runner allocation or account/repository-level eligibility rather than GII test code or third-party actions. The exact cause is still unknown.
- GitHub's public status page reported Actions operational and no incident for 2026-12-22 at the time checked; this does not rule out account-specific restrictions or a localized provisioning issue. Runs 29–71 were observed completing as failures with empty job-step arrays. The latest inspected jobs (runs 66–71) also had no executed steps; no successful test execution has been observed. A separate minimal `.github/workflows/runner-probe.yml` workflow with `permissions: {}` was also observed failing in its three runs (1–3), with no steps or downloadable logs. This makes a test-code or repository write-permission problem less likely; hosted-runner provisioning or account/repository Actions availability remains the leading explanation, but the exact cause is not exposed. This means the test commands did not execute; the available metadata does not expose the exact platform-side cause. Remote CI remains unverified.

## Current implementation boundaries

- The MCP adapter has limited stdio support for modern `2026-07-28` discovery/tools methods and a legacy `2025-03-26` initialize/ping/tools path; the legacy path now requires both the initialize response and the `notifications/initialized` notification before other legacy requests. It is not a full MCP implementation or production service; Streamable HTTP, subscriptions, resources, prompts, pagination, and multi-round-trip requests are not implemented.
- MCP server state is in-memory and is lost at process exit.
- MCP callers are not authenticated; owner and subject fields are data, not identity proof.
- Consent grants are not cryptographically signed; there is no key management or replay protection.
- Audit hash chaining is mutable in memory and is not immutable storage.
- Task authorization is revalidated at task start; direct task transitions into AUTHORIZED/RUNNING are blocked by the reference API.
- No production identity provider, durable encrypted memory, distributed compute network, production database, or globally running federation.
- ICIF-Next and ACE source trees have not been merged; live adapters for them are not implemented.

## Next steps

- Diagnose the hosted-runner allocation failure using the permissionless control workflow evidence; check repository/account Actions eligibility, billing/usage restrictions, and any run-level annotations in GitHub UI or Support. The connector cannot inspect account billing restrictions or check-run annotations.
- Obtain a successful remote CI run and execute the test steps before claiming cloud verification.
- Execute the 28 MCP adapter tests and expand protocol conformance tests against target MCP clients.
- Review workflow and dependency supply-chain risks.
- Add cryptographically signed consent grants, authenticated caller identities, and replay protection.
- Implement durable encrypted memory with export, deletion, retention, and recovery tests.
- Build and test actual ICIF-Next and ACE adapters against canonical source versions.
- Publish a tagged release only after CI and security review pass.

A passing local test suite validates only the tested reference implementation. It does not establish production security, global federation, or scientific correctness of every contributed claim.
