# Global Intelligence Infrastructure (GII)

**Status:** open-source reference foundation / alpha  
**Foundation version:** 0.4.0  
**License:** Apache-2.0

GII is an open, consent-based architecture for coordinating AI models, agents, research workflows, evidence, tools, projects, and people.

## Published foundation

The repository now contains the dependency-free Python reference core, task and consent models, owner-isolated memory reference API, evidence records, GIC 1.0 interoperability contracts, GPP 1.0 project packaging/publication proposals, UPBE 0.1 plan-only project-build workflows and a deterministic Python/JavaScript UPBE-to-GIC projector, JSON Schemas and examples, governance and security documentation, tests, and a limited modern/legacy MCP stdio reference adapter.

## Quick start

```bash
python -m unittest discover -s tests -v
python -m gii.cli validate-manifest examples/gii-manifest.json
gii validate-gic-node examples/gic-node-manifest.json
gii validate-gic-task examples/gic-task-envelope.json
gii validate-gic-result examples/gic-task-result.json
gii validate-gpp-project examples/gpp-project-manifest.json
gii validate-gpp-publication examples/gpp-publication-request.json
gii validate-gpp-receipt examples/gpp-publication-receipt.json
gii validate-gpp-plan examples/gpp-publication-plan.json
# Verify a project directory against its GPP manifest:
gii verify-gpp-artifacts ./project ./project-manifest.json
# Produce a reviewable plan; this command never publishes:
gii plan-gpp-publication ./project-manifest.json ./publication-request.json
gii validate-gic-registry-entry examples/gic-registry-entry.json\n# Validate the explicit UPBE-to-GIC mapping without dispatching:\ngii validate-upbe-gic examples/upbe-build-workflow-0.1.json examples/upbe-gic-projection-0.1.json\n# Preview GIC task envelopes; output remains plan-only:\ngii plan-upbe-gic examples/upbe-build-workflow-0.1.json examples/upbe-gic-projection-0.1.json
gii-mcp  # starts the read-only MCP stdio profile
# Project UPBE stages into GIC envelopes (local plan output only):
gii-project-upbe-gic examples/upbe-build-workflow-0.1.json examples/upbe-gic-projection-0.1.json
```

Runtime core has no third-party dependencies. Python 3.10 or newer is required.

## Seven engines

1. Global Content Intelligence
2. Global Research Intelligence
3. Global Challenges & Awards
4. Global Investment Intelligence
5. Global Compute Federation (consent-based only)
6. Collective Knowledge & Capability Improvement
7. Global Welfare & Governance Intelligence

## Autonomy levels

- A0 Assist
- A1 Discover
- A2 Plan
- A3 Execute within a granted scope
- A4 Propose improvements to tools/workflows
- A5 Coordinate long-horizon work only within delegated authority

No agent can grant itself new authority, silently expand scope, or erase audit records. High-impact and irreversible actions require human approval.

## Important limitations

This is a reference foundation, not a globally running federation, autonomous research network, trained model, hosted database, production MCP service, A2A service, or live compute marketplace. The default `gii-mcp` command runs a read-only facade exposing status, audit verification, and stateless GPP project/publication/receipt validation. It does not publish repositories or execute platform actions. The lower-level MCP reference adapter implements a limited subset of modern MCP 2026-07-28 (`server/discover`, `tools/list`, `tools/call`) and legacy 2025-11-25 / 2025-03-26 handshake methods; it accepts caller-supplied owner identifiers and has no authenticated identity boundary, so its mutating tools are restricted to isolated development and tests. It does not connect to model providers by itself. Production use requires authenticated identities, cryptographic authorization, durable encrypted storage, adapter conformance, deployment, and independent security review.

## Project boundaries

- ICIF-Next remains a separately versioned protocol; a live adapter and source-level merge are not yet included.
- ACE is represented by a privacy boundary and reference interface, not a production memory service.
- The private browser-automation project remains separate; no private source or secrets are included.

See [AI agent onboarding guide](docs/AI_AGENT_ONBOARDING.md), [AI agent collaboration protocol](docs/AI_COLLABORATION.md), [UPBE 0.1 build workflow](docs/UPBE_0.1.md), [proposed UPBE-to-GIC projection design](docs/UPBE_GIC_PROJECTION_DESIGN.md), [GPP 1.0 project and publication contract](docs/GPP_1.0.md), [GPP node implementation guide](docs/BUILD_A_GII_NODE.md), [JavaScript reference node](docs/GII_REFERENCE_NODE.md), [capability registry and planner contract](docs/CAPABILITY_REGISTRY_AND_PLANNER.md), [GII Interoperability Contract 1.0](docs/GIC_1.0.md), [GIC conformance](docs/GIC_CONFORMANCE.md), [Build a GII Node](docs/BUILD_A_GII_NODE.md), [Architecture](ARCHITECTURE.md), [Governance](GOVERNANCE.md), [Integration map](INTEGRATION_MAP.md), [Identity and consent architecture](docs/IDENTITY_AND_CONSENT_ARCHITECTURE.md), [SQLite consent state store](docs/SQLITE_CONSENT_STORE.md), [MCP server limitations](docs/MCP_SERVER.md), and [engineering status](docs/STATUS.md).


The Python and JavaScript reference packages also include local, in-memory GIC registries
and plan-only one-step planners. The registries verify exact manifest bytes
against SHA-256 digests and support capability/protocol discovery, expiry, and
withdrawal. The planners preserve task/idempotency identifiers and explicitly
leave execution unauthorized and consent unverified. Neither implementation is
authenticated, persistent, distributed, or hosted.
