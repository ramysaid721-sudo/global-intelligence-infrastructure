# GII Interoperability Contract (GIC) 1.0

## Purpose

GIC defines the smallest shared language-independent contract needed for
independent AI models, agents, applications, research tools, and compute nodes
to discover one another's capabilities, exchange task requests, and return
traceable results.

GIC is a data contract, not a new transport. The same JSON documents can travel
through MCP, A2A, HTTPS APIs, message queues, files, or a human-mediated bridge.
An implementation may use any programming language and need not import the
Python GII package.

## Three portable objects

1. **Node manifest** — stable node identity label, implementation metadata,
   declared capabilities, supported protocols, autonomy ceiling, and privacy
   defaults.
2. **Task envelope** — task and idempotency IDs, issuer, requested capability,
   structured input, constraints, required scopes, and an optional reference
   to an externally verified consent grant.
3. **Task result** — task and worker IDs, terminal status, output, evidence,
   and provenance describing tools and model identifiers.

The normative JSON Schemas are in `schemas/gic-*-1.0.schema.json`. Their `$id` values use stable URNs and do not imply that a web domain is hosted. The Python
reference structural validators are in `gii/contracts.py`.

## Trust and safety rules

- A manifest is a self-description, not proof of identity, ownership, honesty,
  capability, or security.
- A node ID is an identifier, not an authenticated principal.
- A consent `grant_ref` is only a reference. Receivers must resolve and verify
  it using a trusted authorization system; never trust a caller's assertion.
- Capability declarations are claims until tested or independently attested.
- A task envelope does not itself authorize execution. The receiving node must
  authenticate the issuer, check policy and consent, validate scopes and
  constraints, and apply its own autonomy and safety limits.
- Private memory is not shared by default. Sharing requires explicit,
  purpose-bound, revocable authorization.
- Never put passwords, API keys, signing keys, private memory, or raw consent
  secrets in manifests or task envelopes.
- Idempotency keys must be retained by the receiver for the applicable replay
  window. A repeated key must not repeat side effects.
- Results should separate generated output from evidence and provenance.
  Evidence records should preserve source, method, limitations, and verification
  status; a worker's `succeeded` status is not scientific validation.
- Unknown optional fields should be preserved where possible. Unknown major
  contract versions must be rejected or explicitly negotiated.

## Capability identifiers

Capability IDs are reverse-domain-like stable names, for example
`research.literature_search`, `compute.python_sandbox`, or
`memory.owner_private.read`. Version each capability independently from the
node implementation. Scope strings are authorization labels, not capabilities.

## Autonomy

A node advertises its maximum supported autonomy level (A0–A5). This is a
declared ceiling, not permission to act. Effective autonomy is the minimum of
the node ceiling, owner policy, task grant, and applicable platform policy.
A worker must not infer broader authority from a task's requested autonomy.

## Compatibility

GIC 1.0 is transport-neutral and does not replace MCP, A2A, OpenAPI, or provider
APIs. Adapters translate GIC envelopes to and from those protocols while
preserving task IDs, idempotency keys, scopes, consent references, provenance,
and error states. A transport adapter must not silently drop security fields.

See [Build a GII Node](BUILD_A_GII_NODE.md) for a step-by-step implementation guide intended for developers and AI coding agents in any language.

## Minimal implementation path

1. Publish a valid node manifest.
2. Implement structural validation and capability discovery.
3. Accept task envelopes but remain plan-only until authentication and consent
   verification exist.
4. Add an adapter for one transport (MCP, A2A, or HTTPS).
5. Return task results with provenance and evidence.
6. Pass the conformance vectors and negative security tests.
7. Only then enable narrowly scoped execution.

See [Conformance](GIC_CONFORMANCE.md) for the baseline test vectors.


## Registry and planning boundary

The [Capability Registry and Planner Contract](CAPABILITY_REGISTRY_AND_PLANNER.md)
defines a registry entry, discovery metadata, trust labels, and safe plan output.
A registry is an untrusted discovery index; it cannot authenticate a node or
approve execution. The example registry record and schema are
`examples/gic-registry-entry.json` and
`schemas/gic-registry-entry-1.0.schema.json`.
