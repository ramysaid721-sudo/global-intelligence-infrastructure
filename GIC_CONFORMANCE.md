# GIC 1.0 Conformance

A GIC implementation should pass these checks before claiming GIC 1.0 support.

## Manifest

- Accept a valid manifest with one or more capabilities and protocols.
- Reject an unknown `gic_version`.
- Reject missing node ID, name, version, implementation language, capability
  identity/version/description, protocols, or privacy default.
- Reject duplicate capability IDs.
- Treat autonomy A0–A5 as a declared ceiling only.
- Never treat a manifest as authenticated identity or proof of capability.

## Task envelope

- Accept a valid task with a timezone-aware ISO-8601 timestamp.
- Reject missing task/idempotency IDs, issuer, capability ID, or object input.
- Reject invalid timeouts and malformed required scopes.
- Preserve idempotency key across transport conversion.
- Reject execution unless issuer identity, consent reference, scopes, policy,
  and local safety constraints are independently verified.

## Task result

- Accept only succeeded, failed, rejected, or cancelled terminal statuses.
- Require task ID, worker node ID, and timezone-aware completion time.
- Keep evidence and provenance separate from output.
- Do not interpret worker success as proof that claims are true.
- Preserve source, method, and limitations where evidence is supplied.

## Interoperability

- JSON documents must be UTF-8.
- Receivers should preserve unknown optional fields.
- Major-version mismatch requires explicit negotiation.
- Transport adapters must preserve task ID, idempotency key, consent reference,
  required scopes, and provenance.
- Duplicate idempotency keys must not repeat side effects.

## Security

- Reject forged or unresolved consent references.
- Never accept owner identity from an untrusted body as authentication.
- Deny by default when consent or policy state is unavailable.
- Do not expose private memory across owners or nodes without explicit grants.
- Do not let a node self-upgrade autonomy or capabilities.
- Record security-relevant decisions in an auditable event stream.


## Registry entry

- Accept a valid entry with a stable entry ID, node ID, absolute HTTP(S)
  manifest URI, lowercase SHA-256 digest, timezone-aware publication/expiry,
  and active/withdrawn status.
- Reject malformed digests, invalid URI schemes, unknown status values, and
  expiry at or before publication.
- Verify the digest against the exact retrieved manifest bytes before
  accepting the referenced manifest.
- Require the manifest node ID to equal the registry entry node ID.
- Treat a digest match as content integrity only, never publisher
  authentication or proof of capability.
- Exclude withdrawn and expired entries from active discovery.
