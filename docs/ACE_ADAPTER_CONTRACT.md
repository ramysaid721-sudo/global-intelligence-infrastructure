# ACE adapter contract

ACE is a private-memory subsystem, not a shared global knowledge pool.

Every request must include:
- authenticated owner identity;
- action (`read`, `propose`, `accept`, `export`, `delete`);
- resource/key;
- scope grant with expiry and revocation state;
- audit correlation ID.

A model can create a proposed update. It cannot commit it unless the owner-authorized application accepts it. Cross-owner reads and writes are denied even if a caller knows another owner's identifier.

The included in-process `MemoryVault` exists only to demonstrate the contract. Production ACE requires a durable encrypted backend, identity integration, access-control review, retention/deletion behavior, backups, and adversarial tests.
