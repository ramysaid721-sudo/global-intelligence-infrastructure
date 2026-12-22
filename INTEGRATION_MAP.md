# Integration map: GII + ICIF-Next + ACE + Automation

## ICIF-Next
GII treats ICIF-Next as a separately versioned interoperability protocol. A future adapter maps GII tasks, consent grants, evidence, cancellation, and authenticated identities to ICIF envelopes while preserving authorization semantics. No live federation is claimed.

## ACE
ACE is represented here by an owner-isolated memory interface and adapter contract. The in-process MemoryVault is a demonstration only, not a production encrypted vault or durable database. Production requirements include trusted identity, scoped grants, owner-approved proposals, encryption, export/deletion/retention, audit, recovery, and adversarial tests.

## Automation
The browser automation project remains a separate private execution substrate. This package does not copy its source or secrets. A future adapter must use narrow task scopes, user-approved browser permissions, and isolated credentials.

## Consolidation status
This repository contains the GII reference foundation. ICIF-Next and ACE source trees have not been merged. No MCP/A2A service, provider integration, identity provider, or distributed compute network is live.
