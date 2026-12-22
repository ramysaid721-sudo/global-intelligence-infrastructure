# SQLite consent state store

`gii.consent_store.SQLiteConsentStateStore` is a reference implementation of
durable consent revocation and operation-idempotency state using Python's
standard-library SQLite driver.

## Guarantees within its deployment boundary

- State persists across process restarts when the same database file is reused.
- A primary-key constraint on `(owner_id, operation_id)` prevents duplicate
  reservations across concurrent connections and processes sharing the same
  local SQLite database.
- `reserve_if_active` checks revocation and reserves the operation in one
  `BEGIN IMMEDIATE` transaction, so a revocation committed before that
  transaction prevents reservation.
- Revocation is monotonic in this API: duplicate revoke calls do not remove or
  reverse a revocation.

## Limits

- This is a single-host/local-file design, not a distributed database.
- Do not use an arbitrary network filesystem; SQLite locking and durability
  depend on filesystem semantics.
- The database and SQLite WAL/SHM files need OS-level access control and
  encrypted storage. This module does not encrypt the database or manage keys.
- The store does not authenticate users, verify signatures, resolve ownership,
  meter budgets, execute tasks, or provide an append-only audit log.
- A reservation is an idempotency claim, not proof that a task completed. The
  reference store now persists the states reserved/running/completed/failed and
  an optional result reference, with guarded state transitions. It does not
  implement worker leases, automatic crash recovery, or guarantee that a
  referenced external result still exists.
- A revocation racing after reservation must be checked again immediately
  before side effects and at safe checkpoints. This store cannot undo an
  external side effect already performed.
- No automatic pruning is provided: deleting reservation rows could make old
  operation IDs reusable. Retention must preserve non-reuse guarantees.

## Example

```python
store = SQLiteConsentStateStore("var/gii-consent.sqlite3")
store.revoke_consent("consent-nonce", revoked_at="2030-01-01T00:00:00Z")
result = store.reserve_if_active(
    owner_id="owner-123",
    operation_id="operation-456",
    consent_nonce="consent-nonce",
)
# result is "reserved", "replayed", or "revoked"
```

The existing `ConsentVerifier` has not yet been wired to this store. The
default MCP facade remains read-only. Integration must be a separate reviewed
change with authenticated-principal binding and end-to-end negative tests.
