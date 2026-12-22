# GII publication and engineering status

Last reviewed: 2026-12-22

## Verified

- The public GitHub repository exists.
- A local foundation archive, GII v0.2.1, was prepared.
- The archive contains the Python reference core, schemas, documentation, tests, and a GitHub Actions workflow.
- Local verification reported 15/15 unit tests passing and successful example-manifest validation.
- The package is dependency-free at runtime.

## Not yet published or integrated

- The complete source archive has not yet been committed into this repository.
- The existing ICIF-Next source tree has not been merged or independently re-tested here.
- ACE is represented by a privacy boundary and adapter contract, not a production memory service.
- No live MCP/A2A service, model-provider adapter, identity provider, distributed compute network, or production database is connected.
- No production cryptographic signing, key management, replay protection, or encrypted persistent memory is implemented.

## Release checklist

- [ ] Commit the complete source tree and schemas.
- [ ] Confirm repository license and notices against all included material.
- [ ] Run GitHub Actions on the committed tree.
- [ ] Review dependency and workflow supply-chain risks.
- [ ] Add integration tests for consent expiry, revocation, owner isolation, and audit integrity.
- [ ] Implement authenticated identities and cryptographically signed consent grants.
- [ ] Implement durable encrypted memory with export, deletion, retention, and recovery tests.
- [ ] Build and test actual ICIF-Next and ACE adapters against their canonical source versions.
- [ ] Publish a tagged release only after CI and security review pass.

## Important interpretation

A passing local test suite validates only the tested reference implementation. It does not establish production security, global federation, scientific correctness of every contributed claim, or availability of a deployed service.
