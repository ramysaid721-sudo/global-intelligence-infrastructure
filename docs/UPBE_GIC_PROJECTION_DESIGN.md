# UPBE → GIC Projection Design (Proposed 0.1)

## Status

Runtime projector implemented in Python and JavaScript on the feature branch. It remains plan-only: no dispatch path, authorization mechanism, or execution capability. UPBE 0.1 and GIC 1.0 remain unchanged.

The purpose is to define a deterministic, language-neutral mapping from each UPBE build stage to a GIC 1.0 task envelope without guessing worker capabilities or copying private inputs into task payloads.

## Why a separate projection context is required

UPBE 0.1 intentionally describes a build graph, not a routable distributed task. It does not contain:
- an issuance timestamp for each GIC task;
- an authenticated issuer identity;
- a target GIC capability ID (or optional target node/version);
- a workflow URI from which a worker can retrieve the approved stage specification.

These values must not be inferred from a stage role. For example, `security_reviewer` is a human/agent role label, not proof that a node advertises a particular capability.

The projection therefore takes two explicit inputs:
1. a validated UPBE 0.1 workflow;
2. an owner/operator-supplied projection context with one explicit target mapping per stage.

## Projection context contract

The initial context schema and illustrative fixture are published at `schemas/upbe-gic-projection-0.1.schema.json` and `examples/upbe-gic-projection-0.1.json`. A future `UPBE-GIC-Projection 0.1` request should contain:

| Field | Requirement | Meaning |
|---|---|---|
| `projection_version` | Required, exactly `0.1` | Version of this mapping contract |
| `issued_at` | Required, timezone-aware ISO-8601 | Timestamp copied to each GIC task's `created_at` |
| `issuer_node_id` | Required, non-empty | GIC issuer node identifier; identity remains unverified |
| `workflow_ref` | Required, non-empty URI/reference | Locator for the workflow document; it is not fetched by the projector |
| `targets` | Required, one entry per stage | Explicit `stage_id` → `capability_id` mapping |
| `targets[].node_id` | Optional | Explicit target node restriction |
| `targets[].capability_version` | Optional | Explicit capability version restriction |
| `data_class` | Required | Declared classification for the referenced task inputs |
| `consent_grant_ref` | Optional | Opaque consent reference; never treated as verified authorization |
| `timeout_seconds` | Optional, positive | Requested task timeout |

The example capability identifiers are illustrative and are not advertised by real nodes. The target list must cover every workflow stage exactly once. Missing, duplicate, or unknown stage mappings are validation errors. No fallback from role names to capability IDs is permitted.

## Deterministic mapping

For each UPBE stage, create one GIC 1.0 task envelope:

- `gic_version`: `1.0`.
- `created_at`: projection context `issued_at`.
- `issuer.node_id`: projection context `issuer_node_id`.
- `target.capability_id`, optional `node_id` and `capability_version`: copied only from that stage's explicit target mapping.
- `constraints.required_scopes`: copied from the UPBE stage.
- `constraints.data_class`: copied from the projection context.
- `constraints.timeout_seconds`: copied when supplied.
- `consent.grant_ref`: copied only when supplied; its status remains unverified.
- `input`: references only — `workflow_ref`, a stable stage reference derived from `workflow_ref` and `stage_id`, and the stage's `input_refs` / `output_artifact_refs`. Do not inline raw private content, credentials, or ACE memory.
- The stage task description and acceptance criteria remain in the referenced workflow. A worker must retrieve them through an independently authorized mechanism; the projection itself does not fetch referenced content.

Task IDs and idempotency keys must be deterministic across Python and JavaScript implementations. The implementation should derive them from a documented UTF-8 byte encoding and SHA-256 domain-separated inputs (including the build ID, stage ID, and workflow idempotency key). It must not use timestamps or random values in these identifiers.

The projection output must preserve the UPBE topological parallel layers. It is a plan only:
- `plan_only = true`
- `execution_authorized = false`
- `approval_status = pending`
- `consent_status = unverified`
- `external_side_effects_performed = false`

## Validation and trust boundaries

A conforming projector must:
1. validate the UPBE workflow with the UPBE 0.1 validator;
2. validate the projection context and exact stage-target coverage;
3. construct each GIC envelope without accessing referenced resources;
4. validate every result with the GIC 1.0 task-envelope validator;
5. produce deterministic output for identical inputs;
6. reject unsupported projection versions and malformed timestamps;
7. retain unknown authorization as unknown — a `grant_ref` is not proof of consent;
8. never dispatch, execute, publish, allocate compute, or change external state.

Structural GIC validation does not authenticate the issuer, target node, or capability claim. It does not verify that the target supports the required scopes. A separate trusted registry and authenticated authorization layer must do so before any future dispatch.

Approval, when implemented in a later contract, must bind to the exact projection digest, target mappings, scopes, data classification, and referenced workflow digest. Changing any of these inputs must invalidate that approval.

## Cross-language conformance requirements

Python and JavaScript implementations must share fixtures covering:
- complete and incomplete target mappings;
- duplicate and unknown stage mappings;
- optional node and capability-version restrictions;
- empty and malformed identifiers;
- timezone-aware and timezone-naive timestamps;
- scopes copied without expansion;
- opaque consent references remaining unverified;
- reference-only inputs (no task text or raw private data copied);
- deterministic task IDs and idempotency keys;
- preserved topological layers;
- GIC validator acceptance of every generated envelope;
- explicit proof that projection never authorizes or dispatches a task.

## Implementation sequence

1. Freeze this mapping contract and JSON Schemas.
2. Add Python projector and shared conformance fixtures.
3. Add an independent JavaScript projector against the same fixtures.
4. Add CLI preview/validation commands that only print or write a local plan when explicitly invoked.
5. Run both complete test suites in a working CI environment and obtain independent review.
6. Only after a separate security design and explicit owner approval may a dispatcher be considered.

The projection contract is implemented as a plan-only reference adapter on the `upbe-gic-projector-01` feature branch. It is not yet merged into `main`, and automated test execution has not been established. The adapter is not a dispatcher or authorization service.


## Implementation status (0.1)

The feature-branch reference implementations are `gii/projection.py` and `reference-node-js/src/projection.mjs`. Both expose context validation and deterministic projection functions. Python also exposes `gii validate-upbe-gic` and `gii plan-upbe-gic` for local validation and preview. The runtime restricts `timeout_seconds` to positive safe integers so the shared canonical JSON profile produces identical SHA-256 digests in Python and JavaScript. This is a stricter runtime constraint than a generic JSON number.

The projector emits one GIC task envelope per stage, validates each envelope with the existing GIC validator, preserves topological layers, and returns a projection digest. It does not fetch workflow references, authenticate identities, validate target capability advertisements, verify consent, dispatch tasks, or authorize execution. Automated test runs are still pending verification.
