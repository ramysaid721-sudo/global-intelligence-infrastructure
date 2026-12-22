# Build a GII Node: language-independent implementation guide

This guide is for developers and AI agents implementing a GII-compatible node
without adopting the Python reference package. JavaScript, TypeScript, Rust,
Go, Java, C#, Swift, Kotlin, C++, and other languages can implement the same
JSON contract.

## What counts as a node?

A node is any independently operated participant that exposes one or more
capabilities through an adapter. It can be:

- an AI model or model gateway;
- a research or literature-search agent;
- a specialist tool or API;
- a workflow planner or task coordinator;
- an evidence extraction or verification service;
- a private-memory service controlled by one owner;
- a compute provider offering an explicitly bounded resource.

A node does not need to implement every GII engine. Small, single-purpose nodes
are preferred. A node can run locally, on a phone, on a server, or in a
consenting cloud environment.

## Minimal implementation

### 1. Publish a manifest

Create a GIC 1.0 node manifest. Declare only capabilities that the node
actually exposes. Use stable capability IDs and independent capability
versions. Set `private_memory_shared_by_default` to false.

Validate the manifest with the reference command if using Python:

```sh
gii validate-gic-node examples/gic-node-manifest.json
```

Other languages can validate against
`schemas/gic-node-manifest-1.0.schema.json`.

### 2. Expose capability discovery

Provide a transport-specific discovery operation that returns the manifest or
an equivalent representation. Preserve node ID, capability ID/version,
supported protocols, scopes, and autonomy ceiling. Do not treat discovery as
authentication or proof of capability.

### 3. Accept task envelopes

Accept the GIC task envelope and validate its structure. Before execution:

- authenticate the issuer using the transport's trusted identity mechanism;
- resolve and verify the consent grant reference;
- check owner, subject, capability, scopes, expiry, revocation, budgets, and
  policy;
- enforce local data classification, resource limits, and autonomy ceiling;
- reserve the idempotency key durably before performing side effects;
- reject by default when identity, consent, or policy state cannot be checked.

A node that has not implemented these trust checks must remain discovery-only
or plan-only. Structural validity is never execution permission.

### 4. Execute one bounded capability

Keep capability handlers isolated. Pass them only the input and resources
required for the declared capability. Use a sandbox for code execution and
untrusted tools. Do not grant a model or agent ambient access to private files,
credentials, browser sessions, or host resources.

### 5. Return a task result

Return a GIC task result with the same task ID, the worker node ID, a terminal
status, completion time, output, and (where applicable) evidence and
provenance. Keep generated output separate from evidence. Record model and
tool identifiers without exposing secrets.

### 6. Add tests

At minimum, test:
- valid and invalid manifests and envelopes;
- unknown major version rejection;
- unsupported capability rejection;
- missing/expired/revoked consent denial;
- cross-owner access denial;
- duplicate idempotency key does not repeat side effects;
- timeout, cancellation, worker crash, and retry behavior;
- evidence/provenance preservation across transport conversion;
- private memory never leaves its owner boundary by default.

## Transport adapters

GIC is transport-neutral. Implement one transport first:

- MCP for tool discovery and invocation;
- A2A for agent-to-agent task exchange;
- HTTPS/JSON for simple service APIs;
- a queue for asynchronous workers;
- local IPC for phone or desktop nodes.

The adapter translates transport messages to GIC envelopes and back. It must
preserve task ID, idempotency key, capability identity/version, required
scopes, consent reference, constraints, status, evidence, and provenance.
Never silently remove security-relevant fields.

## Suggested growth path

Start with one read-only research capability. Add a second node that consumes
its task results. Then add a planner that selects a worker by declared
capability, version, constraints, and policy. Add persistent audit and
transactional idempotency before enabling side effects. Only later add
sandboxed compute, shared knowledge, and multi-node coordination.

The goal is composability: each node remains independently useful and
independently operated. GII coordinates them without requiring one model,
vendor, cloud, programming language, or central operator to own the entire
system.


## Creating and proposing projects with GPP 1.0

A node that creates a reusable software or research project should emit a GPP
1.0 project manifest. Use the shared JSON Schema and examples rather than
inventing platform-specific metadata. Each artifact must include its normalized
relative path, media type, SHA-256 digest of exact bytes, and byte size.
Preserve model IDs, source task IDs, and the creating node ID as provenance.

Before proposing publication:
1. Build artifact records from the intended project directory with
   `gii.packaging.build_artifact_records`.
2. Validate the manifest with `gii validate-gpp-project`.
3. Verify exact file bytes with
   `gii verify-gpp-artifacts PROJECT_ROOT PROJECT_MANIFEST.json`.
4. Create a publication request with a stable publication ID and idempotency
   key, an explicit platform/operation/visibility, and a pending approval state.
5. Keep `execution_authorized=false`; never include credentials, access tokens,
   private memory, or unreviewed sensitive data in manifests or proposals.

A publication request is a proposal only. A node must not treat its own
capability declaration, an approval string, or a user's general interest in
GII as authorization to create repositories, push commits, publish releases,
or make a project public. A future platform adapter must resolve authenticated
identity, scoped consent, and human approval independently before side effects.
After a platform action, return a GPP publication receipt preserving the
publication ID, idempotency key, actor, revision, repository URL, approval
reference, and artifact digests.


A model connected to the secure GII MCP profile can also call the stateless
tools `gii.gpp.project.validate`, `gii.gpp.publication.validate`, and
`gii.gpp.receipt.validate`. These tools validate structure only. They do not
grant publication permissions or perform external platform actions.
