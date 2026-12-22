# Universal Project Build Engine (UPBE) 0.1

## Purpose
UPBE is a language-neutral workflow contract for coordinating complete project production across specialized agents, models, tools, and human reviewers. It sits above GIC (node/task interoperability) and GPP (artifact packaging/publication).

UPBE 0.1 is a contract and plan generator only. It does not invoke models, execute code, access referenced files, allocate compute, spend money, authenticate actors, or publish artifacts.

## Relationship to GII
- GIC describes interoperable nodes, task envelopes, and task results.
- UPBE describes multi-stage project builds, dependency graphs, roles, artifact references, budgets, and acceptance criteria.
- GPP packages resulting artifacts and plans publication.
- MCP/A2A/HTTPS may transport requests and results; UPBE does not replace a transport.
- ACE may provide owner-controlled memory references. UPBE must not embed private memory or share it by default.

## Workflow object
The canonical example is examples/upbe-build-workflow-0.1.json. It contains stable build and idempotency identifiers, project goal, stages, role assignments, input/output references, dependencies, required scopes, acceptance criteria, explicit budgets, privacy policy, and execution policy.

The dependency graph must be acyclic. Independent stages can be placed in the same parallel layer. Every stage is non-side-effecting and requires human review in version 0.1. Private data is not shared by default; inputs are references rather than copied private content.

## Planning semantics
The build_workflow_plan function validates the workflow and emits deterministic topological layers. Stages in one layer have no dependency on one another and are candidates for parallel execution; this is not a guarantee that resources or agents are available.

## Safety and trust boundaries
Structural validation does not prove node identity, capability claims, artifact existence or safety, consent authenticity, reviewer independence, or test execution. A future execution engine must separately provide authenticated owner identity, consent verification, least-privilege scope enforcement, sandboxing, resource metering, durable idempotency, artifact integrity checks, audit records, cancellation, and rollback where possible.

Approval must be bound to the exact immutable plan digest, target, and scope. Editing the plan invalidates approval.

## Version boundary
UPBE 0.1 excludes runtime retries, dynamic replanning, model selection, remote dispatch, tool execution, persistent orchestration, and publication. These require later contracts and security review rather than implicit behavior.

## Minimal usage
    import json
    from gii.build import build_workflow_plan
    with open("examples/upbe-build-workflow-0.1.json", encoding="utf-8") as f:
        workflow = json.load(f)
    plan = build_workflow_plan(workflow)
    print(json.dumps(plan, indent=2))

The output is a plan, not an execution request.
