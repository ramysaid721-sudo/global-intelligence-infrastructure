# Universal Project Build Engine (UPBE) 0.1

## Purpose
UPBE is a language-neutral workflow contract for coordinating project production across specialized agents, models, tools, and human reviewers. It sits above GIC (node/task interoperability) and GPP (artifact packaging/publication).

UPBE 0.1 is a contract and plan generator only. It does not invoke models, execute code, access referenced files, allocate compute, spend money, authenticate actors, or publish artifacts.

## Relationship to GII
- GIC describes interoperable nodes, task envelopes, and task results.
- UPBE describes multi-stage builds, dependencies, roles, artifact references, budgets, and acceptance criteria.
- GPP packages resulting artifacts and plans publication.
- MCP/A2A/HTTPS may transport requests and results; UPBE does not replace a transport.
- ACE may provide owner-controlled memory references. Private memory is not embedded or shared by default.

## Workflow and graph semantics
The canonical fixture is `examples/upbe-build-workflow-0.1.json`; its JSON Schema is `schemas/upbe-build-workflow-0.1.schema.json`; the expected plan is shared in `examples/upbe-build-plan-0.1.json`. Python and JavaScript reference validators implement the same structural contract and plan-only scheduling behavior.

The dependency graph must be acyclic. Every internal artifact consumed by a stage must be produced by a different stage in that stage's transitive dependency ancestry. This prevents a plan from consuming an artifact before its producer stage is complete. References not produced inside the workflow are treated as external references; their existence and authorization are not verified.

Unknown fields are rejected to match the closed JSON Schema. Every stage is non-side-effecting and requires human review in version 0.1. Private data is not shared by default; inputs are references rather than copied private content.

## Planning semantics
The planners emit deterministic topological layers. Stages in one layer have no dependency on one another and are candidates for parallel scheduling; this is not a guarantee that resources or agents are available. Both implementations preserve build, idempotency, project, stage, scope, and artifact-reference identifiers.

## Safety and trust boundaries
Structural validation does not prove node identity, capability claims, artifact existence or safety, consent authenticity, reviewer independence, or test execution. A future execution engine must separately provide authenticated owner identity, consent verification, least-privilege scope enforcement, sandboxing, resource metering, durable idempotency, artifact integrity checks, audit records, cancellation, and rollback where possible.

Approval must be bound to the exact immutable plan digest, target, and scope. The reference implementations now calculate SHA-256 over a restricted cross-language canonical JSON profile: ASCII object keys sorted lexicographically, preserved array order, compact UTF-8 JSON, safe integers only, no floating-point values, and no unpaired Unicode surrogates. This is a GII-specific restricted profile, not a claim of full RFC 8785/JCS conformance. `examples/upbe-build-plan-0.1.sha256` is the shared golden digest used by both language test suites. The digest is a fingerprint, not an approval or authorization token; UPBE 0.1 still does not accept execution authorization.

## Version boundary
UPBE 0.1 excludes runtime retries, dynamic replanning, model selection, remote dispatch, tool execution, persistent orchestration, and publication. These require later contracts and security review rather than implicit behavior.

## Minimal usage
    import json
    from gii.build import build_workflow_plan
    with open("examples/upbe-build-workflow-0.1.json", encoding="utf-8") as f:
        workflow = json.load(f)
    plan = build_workflow_plan(workflow)

The output is a plan, not an execution request.
