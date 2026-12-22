# Secure MCP profile

## Default entrypoint

The installed `gii-mcp` command uses `gii.secure_mcp_server`, a read-only
facade. It advertises only:

- `gii.status`
- `gii.audit.verify`

It blocks task creation, consent-grant creation, authorization, and execution before dispatch reaches the underlying reference handler. This ordering is security-critical: filtering a response after dispatch would not undo a mutation already performed.

## Why this boundary exists

The reference MCP adapter accepts caller-supplied `owner_id` and
`subject_id` fields. It does not authenticate the client or prove that a
person issuing a grant is the actual data owner. A grant created through that
adapter is therefore not a trustworthy production consent credential.

The secure profile avoids treating self-asserted identifiers as identity proof
by withholding all mutating and execution-related tools. This is a conservative
default, not a substitute for authentication.

## Reference adapter

`gii.mcp_server.GIIStdioServer` remains available for isolated development
and unit tests. It is not the default command-line entrypoint and must not be
exposed to untrusted clients. Its owner and subject fields are data, not
authenticated identity.

## Requirements before enabling write operations

1. Bind the transport to an authenticated principal.
2. Derive owner identity from the authenticated session, never from caller
   arguments.
3. Require owner-approved, cryptographically signed consent grants.
4. Add expiry, revocation, nonce/replay protection, and scope-bound operation
   authorization.
5. Persist audit records in an append-only store with independent integrity
   anchoring.
6. Add negative authorization tests and independent security review.

The [Identity and Consent Architecture](IDENTITY_AND_CONSENT_ARCHITECTURE.md) document specifies the required future trust boundaries and implementation gates. It is a design specification, not an implemented authentication system.

The read-only profile does not make the in-memory core production-ready.
