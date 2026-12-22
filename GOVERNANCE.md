# Governance, safety, and trust

## Non-negotiable principles
1. Human dignity, equal protection, and non-discrimination.
2. Privacy and data minimization.
3. Explicit, informed, scoped, revocable consent.
4. Least privilege and separation of duties.
5. Traceable provenance and correction mechanisms.
6. Human approval for high-impact or irreversible actions.
7. No hidden persistence, covert surveillance, or unauthorized resource use.
8. No self-escalation of permissions.
9. No cross-user memory access by default.
10. Open participation without requiring paid subscriptions, institutional affiliation, or powerful hardware.

## Trust model
Remote nodes, model outputs, tool results, and contributed packages are untrusted until validated. Signatures establish control of a key, not honesty or correctness. Verification should use independent sources and reproducible methods.

## Human approval gates
Required for financial transactions, paid service activation, public release of sensitive material, access-control or identity changes, irreversible data changes, high-impact decisions, and expansion of compute/data/execution scope.

## Memory governance
Private memory belongs to its owner. A model may suggest a change, but only the owner-authorized application can commit it. Public knowledge sharing is distinct and must not include private memory by default.

## Autonomy
Autonomy levels are capability ceilings, not goals. Passing tests can qualify a component for higher-level review only after an authorized governance decision. No component can promote itself.
