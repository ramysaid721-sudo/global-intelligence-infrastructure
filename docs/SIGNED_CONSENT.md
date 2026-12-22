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

The verifier can use `SQLiteConsentStateStore` for durable, single-host
operation reservations and revocation checks. The SQLite implementation uses
a transaction and a unique owner/operation key, and is tested for concurrent
connections and persistence across verifier restarts. Without a configured
store, the verifier uses its process-local lock/set fallback. SQLite is not a
distributed database; it does not provide authenticated identity, secure key
custody, durable task outcome state, or a complete production authorization
service. The default MCP facade remains read-only.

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
