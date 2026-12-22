# GII publication and engineering status

Last reviewed: 2026-12-22

## Published to the public repository

- Python reference core, CLI, package metadata, and unit tests.
- Minimal dependency-free MCP stdio adapter with status, consent grant, task planning, authorization, start, and audit verification tools.
- Example manifest and task, consent, evidence, and manifest schemas.
- Architecture, governance, security, contribution, integration, MCP limitations, and status documentation.
- ACE and ICIF adapter contracts, onboarding guide, roadmap, and agent instructions.
- Apache-2.0 license and GitHub Actions test workflow.

## Verification evidence

- The original foundation archive passed 15/15 unit tests and manifest validation.
- The hardened 0.2.1 source passed 21/21 unit tests, manifest validation, and Python bytecode compilation in a local review checkout before the MCP adapter was added.
- Fourteen MCP adapter tests are present, including seven new checks for required/unknown arguments, boolean-vs-integer validation, and invalid JSON-RPC params. These newly added tests have not yet been executed in a local checkout in this session.
- The MCP adapter now enforces the input schemas it advertises: required properties, rejection of additional properties, primitive types (including rejecting booleans where integers are required), minimum lengths/counts, and string array items. Invalid non-object JSON-RPC params and unsupported JSON-RPC versions are rejected as invalid requests; JSON-RPC notifications without an id receive no response.
- GitHub Actions runs 20–24 failed before a runner was assigned. Run 24 showed runner_id=0 and an empty steps array; this does not establish a code-test failure.
- Runs 25–28 also completed with failure before runner allocation. The latest inspected job (run 28) had runner_id=0, an empty steps array, and no runner name. The repeated pattern across both ubuntu-latest and ubuntu-22.04 strongly indicates a GitHub Actions runner provisioning/availability issue, but the exact platform-side cause is not exposed by the available job metadata.
- The workflow uses ubuntu-22.04 and Python 3.12. Remote CI is not confirmed successful; no test step has run in the failed jobs inspected above. The exact GitHub-side provisioning cause is still unknown. Runs 29–40 were observed completing as failures with empty job-step arrays. This means the test commands did not execute; the available metadata does not expose the exact platform-side cause. Remote CI remains unverified.

## Current implementation boundaries

- The MCP adapter implements the legacy `2025-03-26` initialize/ping/tools methods over stdio. It is a local reference integration, not a production MCP service; the current `2026-07-28` stateless protocol is not implemented yet.
- MCP server state is in-memory and is lost at process exit.
- MCP callers are not authenticated; owner and subject fields are data, not identity proof.
- Consent grants are not cryptographically signed; there is no key management or replay protection.
- Audit hash chaining is mutable in memory and is not immutable storage.
- Task authorization is revalidated at task start; direct task transitions into AUTHORIZED/RUNNING are blocked by the reference API.
- No production identity provider, durable encrypted memory, distributed compute network, production database, or globally running federation.
- ICIF-Next and ACE source trees have not been merged; live adapters for them are not implemented.

## Next steps

- Diagnose the persistent GitHub Actions job-provisioning failure through repository/account-side checks; the available connector exposes no runner allocation logs.
- Obtain a successful remote CI run and execute the test steps before claiming cloud verification.
- Execute the newly added MCP adapter tests and expand protocol conformance tests against target MCP clients.
- Review workflow and dependency supply-chain risks.
- Add cryptographically signed consent grants, authenticated caller identities, and replay protection.
- Implement durable encrypted memory with export, deletion, retention, and recovery tests.
- Build and test actual ICIF-Next and ACE adapters against canonical source versions.
- Publish a tagged release only after CI and security review pass.

A passing local test suite validates only the tested reference implementation. It does not establish production security, global federation, or scientific correctness of every contributed claim.
