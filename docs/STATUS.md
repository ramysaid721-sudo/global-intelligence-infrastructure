# GII publication and engineering status

Last reviewed: 2026-12-22

## Published to the public repository

- Python reference core, CLI, package metadata, and unit tests.
- Example manifest and task, consent, evidence, and manifest schemas.
- Architecture, governance, security, contribution, and integration documentation.
- ACE and ICIF adapter contracts, onboarding guide, roadmap, and agent instructions.
- Apache-2.0 license and GitHub Actions test workflow.

## Verification evidence

- The original foundation archive passed 15/15 unit tests and manifest validation.
- The hardened source passed 21/21 unit tests, manifest validation, and Python bytecode compilation in a local review checkout.
- GitHub Actions runs were created but failed before a runner was assigned: job metadata showed runner_id=0 and no executed steps. This does not establish a code-test failure; remote CI remains unverified.
- The workflow runner label was changed from ubuntu-latest to ubuntu-22.04 as a troubleshooting step; the new run has not yet been confirmed.

## Not implemented

- No live MCP/A2A service or model-provider adapter.
- Task authorization is revalidated at task start; direct task transitions into AUTHORIZED/RUNNING are blocked by the reference API.
- No production identity provider, cryptographic grant signatures, key management, or replay protection.
- ACE is not a durable encrypted memory service.
- No distributed compute network, production database, or globally running federation.
- ICIF-Next and ACE source trees have not been merged.

## Next steps

- Diagnose GitHub Actions runner allocation and obtain one successful remote CI run.
- Review workflow and dependency supply-chain risks.
- Add integration tests for consent expiry, revocation, owner isolation, and audit integrity.
- Implement authenticated identities and cryptographically signed consent grants.
- Implement durable encrypted memory with export, deletion, retention, and recovery tests.
- Build and test actual ICIF-Next and ACE adapters against canonical source versions.
- Publish a tagged release only after CI and security review pass.

A passing local test suite validates only the tested reference implementation. It does not establish production security, global federation, or scientific correctness of every contributed claim.
