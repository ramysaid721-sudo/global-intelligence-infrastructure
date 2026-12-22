# GII Project Packaging and Publication Contract (GPP) 1.0

## Purpose

GPP defines portable project metadata and a publication proposal that any GII node can create, inspect, validate, or hand to a platform adapter. It is language- and platform-neutral. It complements GIC task/node interoperability; it does not replace Git, GitHub, GitLab, Hugging Face, MCP, A2A, or their APIs.

## Project manifest

A project manifest identifies a project and lists the exact artifacts intended for packaging. Each artifact declares a relative path, media type, SHA-256 digest of its exact bytes, and byte size. Paths must not be absolute, contain parent-directory traversal, or duplicate another artifact path.

The manifest records stable project ID, title, description, and license; requested visibility; creating GII node and provenance references to model IDs and source task IDs; and a publication policy requiring human approval and an explicit public-release policy flag.

The digest and metadata provide integrity references, not proof of authorship, license ownership, safety, or scientific validity. A future packager must hash the actual artifact bytes and compare them with the manifest before upload.

## Publication proposal

A publication request records a stable publication ID and idempotency key; project ID and requesting node ID; target platform; destination namespace/owner and repository name; intended visibility; constrained operation; and a pending approval state. Namespace is mandatory because a repository name alone does not uniquely identify an account or organization destination.

Operations that need branch or release context carry it in `target.options`: `create_branch` requires `branch_name`; `commit_files` requires `branch_name` and `commit_message`; `open_pull_request` requires `head_branch`, `base_branch`, and `title`; `create_release` requires `tag_name` and `release_title`; and `update_existing_project` requires `branch_name` and `commit_message`. `create_repository` needs no operation-specific options.

Every GPP proposal must set approval.required=true, approval.status=pending, and execution_authorized=false. A proposal is not an instruction to perform an external side effect. It must not contain access tokens, credentials, private memory, or raw secret values.

## Adapter execution contract (future implementation)

A platform adapter must authenticate using a user-authorized installation or scoped credential store; verify the authenticated principal and target repository ownership/access; re-fetch and hash each artifact, rejecting mismatches and unsafe paths; resolve approval and consent using a trusted authority, not request fields; enforce least-privilege platform scopes and visibility policy; use the publication idempotency key to prevent duplicate side effects; prefer a new branch and pull request over direct mutation of protected branches; preserve project, task, artifact, and provenance identifiers; return a receipt with platform URL, commit/revision ID, artifact digests, operation status, actor, and timestamp; record an append-only audit event and support reconciliation after partial failures.

No adapter may infer permission from a model's capability declaration, a manifest, a self-asserted approval field, or possession of a publication ID. Public release, repository creation, branch protection changes, merging, and release publication require explicit authorization. Destructive operations such as deleting repositories or overwriting protected history are outside GPP 1.0.

## Current implementation

The repository contains dependency-free Python structural validators, JSON Schemas, examples, tests, and CLI checks for GPP 1.0. The local packager hashes selected files beneath a project root and verifies exact byte sizes and SHA-256 digests, rejecting absolute paths, traversal, missing files, and symlink escapes. Both Python and JavaScript validators share the project, publication-request, and receipt examples. The receipt schema requires platform actor, time, idempotency, and (on success) repository, revision, and approval references. The secure read-only MCP profile exposes four stateless GPP validators (`gii.gpp.project.validate`, `gii.gpp.publication.validate`, `gii.gpp.receipt.validate`, `gii.gpp.publication.plan.validate`) and one non-executable planning tool (`gii.gpp.publication.plan`). This lets any MCP-compatible model validate GPP objects without gaining publication permissions. The plan-only publication planner checks project/request ID consistency and visibility policy, requires an explicit destination namespace, validates operation-specific branch/release parameters, then emits a deterministic dependency DAG. Independent preflight checks can be scheduled in parallel; the publication side-effect step must depend on artifact verification, owner approval, actor authentication, and target-scope checks. The DAG validator rejects unknown dependencies, cycles, missing approval dependencies, and effect steps without a human-approval gate. The plan remains pending with `execution_authorized=false`. It never executes the outlined operation. These utilities do not create archives, connect to external platforms, authenticate users, resolve approval, upload files, open pull requests, or execute publication operations.

The publication-plan JSON Schema (`schemas/gpp-publication-plan-1.0.schema.json`) and shared example (`examples/gpp-publication-plan.json`) define the exact portable plan shape; Python and JavaScript reference planners are tested against the same shared example, and both languages validate the plan's safety invariants.

## Plan-only publication planning

`gii plan-gpp-publication PROJECT_MANIFEST PUBLICATION_REQUEST` produces a JSON plan for review. `gii validate-gpp-plan PLAN_JSON` checks its safety invariants, including DAG acyclicity, valid dependency references, the pending approval gate, the single requested side-effect step, and the invariant that execution has not been authorized. It rejects mismatched project IDs and visibility escalation, preserves publication and idempotency IDs, and marks the requested platform operation as a potential side effect. The plan is not a credential, an approval, or an executable command.

## Conformance

A conforming validator must reject unsupported contract versions or platform operations; absolute paths, parent traversal, duplicate artifact paths, malformed digests, and invalid sizes; publication proposals without a pending human approval gate; proposals that claim execution is already authorized; and embedded credentials or secret fields.

A conforming execution adapter must additionally satisfy every requirement in the adapter execution contract above and pass platform-specific negative tests.