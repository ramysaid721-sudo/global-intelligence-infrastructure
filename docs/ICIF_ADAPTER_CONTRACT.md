# ICIF-Next adapter contract (planned)

This document defines the boundary; it is not a working network connector.

Required mapping:
- GII `Task` -> ICIF task/delegation envelope.
- GII `ConsentGrant` -> ICIF grant, preserving subject, scopes, expiry, revocation, and cumulative budget.
- GII `EvidenceRecord` -> ICIF evidence/audit attachment.
- GII cancellation -> ICIF revoke/cancel semantics.
- GII agent identity -> authenticated ICIF principal.

Conformance requirements:
- deny by default;
- reject scope widening;
- reject expired/revoked grants;
- preserve audit provenance;
- reject cross-owner memory operations;
- never infer real provider connectivity from a mock adapter.

Before implementation, import the canonical ICIF-Next source package and run its own full test suite. The currently inspected deployment's README describes 36 local unit tests but the deployed file tree did not expose the prototype source tree.
