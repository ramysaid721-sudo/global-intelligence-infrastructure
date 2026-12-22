# Identity and Consent Architecture

**Status:** Design specification; not an implemented production identity system.  
**Scope:** Trust boundaries and requirements for safely connecting authenticated principals, owner-approved consent, GII authorization, and durable audit.

## 1. Design decision

GII must treat identity, consent, and authorization as three separate decisions:

1. **Authentication** establishes the principal that is making the request. The identity comes from a trusted authentication boundary, never from request-body fields such as `owner_id`.
2. **Consent verification** establishes that the data owner approved a specific subject, set of scopes, resource boundary, and validity interval.
3. **Authorization** decides whether that authenticated subject may perform this exact operation against this exact resource, considering current revocation, expiry, policy, budget, and replay state.

A valid signature is not proof that a human is who they claim to be. A valid identity is not consent. Consent is not permission to bypass policy.

## 2. Current-state boundary

The current Python core accepts owner and subject identifiers as ordinary values. The lower-level MCP adapter can create grants and tasks using caller-supplied owner identifiers. The default secure MCP facade blocks mutating tools and exposes only status and audit verification.

The separate `gii.security` HMAC-SHA256 module is a reference verifier only. It is not integrated with the core or MCP. It can optionally use `gii.consent_store.SQLiteConsentStateStore` for durable single-host revocation checks and atomic owner-scoped operation reservations across local processes. The default in-memory fallback is process-local. The SQLite store is not distributed and does not provide identity, secure key custody, key rotation, durable task outcomes, or a complete authorization transaction.

**Therefore: do not expose mutating tools to untrusted clients and do not describe this design as production-secure.**

## 3. Trust boundaries

### 3.1 Authenticated request context

A future transport adapter must validate an authentication credential at the transport boundary and construct an immutable internal principal:

- `principal_id`: stable subject identity from the identity provider;
- `issuer`: trusted issuer identifier;
- `audience`: GII service identifier;
- `auth_time` and `expires_at`: validated timestamps;
- `authentication_strength`: provider-defined assurance level;
- `session_id`: opaque session reference for revocation and audit correlation.

The adapter must reject missing, expired, wrong-issuer, wrong-audience, or invalid credentials before invoking application services. Never accept a caller-supplied `authenticated_owner_id` field as proof. Derive ownership from the verified principal and a server-controlled ownership mapping.

The identity provider and its configuration are deployment choices. No provider, token format, or login flow is selected by this design document.

### 3.2 Owner-controlled consent

A consent must be created only through an owner-controlled approval flow. The approval UI/service must clearly show:

- the owner account and the subject receiving access;
- exact scopes and resource identifiers;
- permitted action classes and any limits;
- start and expiry times;
- whether onward sharing or delegation is allowed;
- revocation consequences.

The service signs the approved canonical payload only after the owner completes the approval step. The signing service must bind the owner identity from its authenticated session, not from client-supplied payload fields.

### 3.3 Authorization service

A single policy enforcement point must combine:

- authenticated principal;
- owner/resource relationship;
- verified consent;
- requested scope and action;
- expiry and revocation status;
- operation ID / idempotency state;
- usage budget and rate limits;
- policy restrictions and human-approval gates.

A denial must fail closed. No fallback to caller-supplied owner IDs or unsigned grants is allowed.

## 4. Consent envelope

The signed payload should be versioned and canonically encoded. Required logical fields:

| Field | Meaning |
|---|---|
| `version` | Envelope format version |
| `consent_id` | Unique immutable consent identifier |
| `issuer` | Signing authority / key namespace |
| `owner_id` | Owner identity bound by the approval service |
| `subject_id` | Exact principal or registered agent receiving permission |
| `resource` | Resource namespace and resource identifier |
| `scopes` | Explicit allowlisted actions |
| `constraints` | Budget, data class, location, delegation, and execution limits |
| `issued_at` | Issuance timestamp |
| `not_before` | Optional activation timestamp |
| `expires_at` | Expiration timestamp |
| `nonce` | Unique random envelope identifier |
| `key_id` | Signing key identifier |
| `signature` | Signature over the canonical payload |

The current HMAC module is a prototype of payload integrity and shared-secret verification, not the final envelope contract. A production design should prefer asymmetric signatures where independent verifiers need to validate consent without receiving the owner's signing secret. Algorithm selection, key format, and cryptographic library must be chosen and reviewed before implementation; do not invent a home-grown signature scheme.

## 5. Key lifecycle

Production signing requires:

- keys generated by a cryptographically secure mechanism;
- private signing keys held in a protected owner-controlled or service-controlled key store;
- public-key distribution through an authenticated, integrity-protected key registry;
- explicit key identifiers and algorithm allowlists;
- rotation with bounded overlap and defined retirement;
- emergency revocation and compromised-key handling;
- backup and recovery policy that does not expose signing secrets;
- audit records for key creation, rotation, revocation, and use.

No key may be embedded in source code, committed to Git, placed in ordinary environment examples, or shared with agents that only need verification capability.

## 6. Replay, idempotency, and concurrency

A process-local set is insufficient. Production replay prevention must use a durable store with an atomic uniqueness constraint and transactional semantics.

At minimum, the store must enforce unique operation identity for the authenticated owner and target resource. A retry with the same operation ID must return the prior recorded outcome or a safe in-progress state; it must not execute the operation twice. A new consent envelope must not bypass operation-level idempotency.

The authorization decision and reservation of the operation ID/budget must be atomic. For distributed workers, use a transactional reservation or equivalent compare-and-set mechanism. Define expiration/retention of idempotency records without allowing an old operation to become executable again.

## 7. Revocation and expiry

Revocation must be checked at the point of authorization and again at execution start for long-running tasks. A cached decision must not outlive the consent's expiry or revocation freshness bound.

Revocation records must be durable and monotonic. A revoked consent ID must never become valid again. Reissuing permission creates a new consent ID and new signed envelope.

For running tasks, policy must define cancellation behavior and safe checkpoints. Revocation cannot retroactively undo an external side effect that has already occurred; the system must record that limitation.

## 8. Durable audit

Audit records should be append-only at the application interface and stored in a durable system with access controls. Each record should include:

- event ID and timestamp;
- authenticated principal and issuer;
- owner, consent ID, subject, resource, scope, and operation ID;
- decision (allow/deny) and stable reason code;
- policy version and key ID;
- previous-record digest or equivalent integrity linkage;
- task/result reference, with sensitive payloads excluded or separately protected.

Hash chaining alone is not immutable if an attacker can rewrite the entire store. Production integrity needs independent anchoring, protected retention, and restricted administrative access. Audit logs must not contain raw credentials, signing keys, or unnecessary personal data.

## 9. Required authorization sequence

1. Validate transport credential and construct authenticated principal.
2. Resolve owner/resource relationship from trusted server-side data.
3. Parse and validate the consent envelope and its version.
4. Resolve the signing key by trusted issuer and key ID; verify signature and algorithm.
5. Check owner, subject, resource, scope, constraints, not-before, expiry, and revocation.
6. Atomically reserve operation ID and budget.
7. Evaluate policy and any human-approval gate.
8. Record the authorization decision durably.
9. Execute only through a sandboxed worker carrying a short-lived, narrowly scoped capability.
10. Recheck revocation/expiry before execution and at defined checkpoints.
11. Record outcome and evidence; never infer success from a request being accepted.

Any failure before step 9 denies execution. A worker must not be able to mint grants, elevate scopes, change owner identity, or disable audit.

## 10. Security and verification requirements before enabling writes

Required tests include:

- missing, invalid, expired, wrong-issuer, and wrong-audience authentication;
- caller attempts to override owner identity;
- owner/subject/resource/scope mismatch;
- malformed or altered signed payload;
- unknown, revoked, or wrong-algorithm key;
- key rotation and retired-key behavior;
- expired, not-yet-valid, and revoked consent;
- replay with same envelope and with a newly issued envelope;
- concurrent duplicate requests and multi-worker race tests;
- budget reservation under concurrency;
- revocation racing with task start;
- durable recovery after process restart;
- audit tampering, truncation, reordering, and unavailable-store fail-closed behavior;
- no side effect on every denied path;
- end-to-end tests through the actual authenticated transport.

A security review must examine the transport, identity provider integration, key custody, persistence, concurrency, worker isolation, and operational recovery—not only unit tests.

## 11. Implementation sequence

1. Keep the default MCP facade read-only.
2. Define a transport-neutral authenticated principal interface and trusted owner/resource resolver.
3. Choose a maintained identity integration and cryptographic signature library based on deployment constraints; document the threat model and key lifecycle.
4. Define and validate the versioned consent schema.
5. Implement a durable transactional consent/revocation/idempotency store.
6. Implement a single authorization service and negative tests.
7. Integrate only after end-to-end tests prove caller-supplied identity cannot cross the boundary.
8. Enable a minimal, low-risk write operation behind an explicit opt-in and human approval. Expand only after independent review.

## 12. Non-goals and open decisions

This design does not select an identity provider, production database, key-management service, hosting platform, signature algorithm, or retention period. A SQLite single-host reference state store has since been added, but it is not a production or distributed database. Those choices require deployment requirements and threat-model review. It does not authorize arbitrary code execution, unrestricted agent delegation, cross-user memory access, or silent sharing.

The architecture is intentionally provider-neutral and should remain usable by self-hosted and low-resource deployments. Provider neutrality must not weaken identity assurance or security controls.
