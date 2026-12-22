# Signed consent reference module

## Purpose

`gii.security` adds a standard-library HMAC-SHA256 signed-consent envelope.
It binds the signature to owner ID, subject ID, granted scopes, expiry, and a
nonce. Verification also requires the owner ID supplied by an already
authenticated upstream principal and an operation ID.

## Important security boundary

This module does not authenticate a human or an agent. The caller must obtain
`authenticated_owner_id` from a trusted identity provider or authenticated
session; it must never copy that value from an untrusted request body.

HMAC is a shared-secret construction. Anyone holding the signing key can mint
consents. A real deployment therefore needs an owner-controlled signing
service or asymmetric signatures, secure key storage/rotation, and a verified
identity-to-key binding.

Replay tracking is in-memory and owner-scoped by operation ID, so re-signing a
fresh envelope does not permit the same operation ID to be used again in the
same verifier process. Check-and-reserve is protected by a process-local lock,
so concurrent threads in that process cannot both reserve the same operation.
It resets after process restart and does not coordinate separate processes or
hosts. Production use requires a durable transactional store with a uniqueness
constraint, multi-instance replay protection, and persistent revocation state. The module is not currently wired into MCP and does not
enable write or execution tools. The default MCP facade remains read-only.

## Covered reference checks

- minimum HMAC key length
- timezone-aware expiry
- owner, subject, and exact scope binding
- signature integrity
- expiry rejection
- operation replay rejection within the verifier process
- repeated grant use for distinct operation IDs

These tests validate only this reference module, not production identity,
key management, persistence, or end-to-end MCP authorization.
