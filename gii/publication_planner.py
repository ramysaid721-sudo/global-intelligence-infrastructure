"""Plan-only GPP publication planner with an explicit dependency DAG.

The planner emits a reviewable plan. It never authenticates, contacts a
platform, resolves approval, or performs side effects.
"""
from __future__ import annotations

from typing import Any

from .publication import GPP_VERSION, validate_project_manifest, validate_publication_request


def build_publication_plan(manifest: Any, request: Any) -> dict[str, Any]:
    """Build a deterministic, non-executable DAG for a valid publication proposal."""
    manifest_errors = validate_project_manifest(manifest)
    request_errors = validate_publication_request(request)
    if manifest_errors or request_errors:
        raise ValueError(
            "invalid GPP input: "
            + "; ".join([*(f"manifest: {e}" for e in manifest_errors),
                         *(f"request: {e}" for e in request_errors)])
        )
    if request["project_id"] != manifest["project_id"]:
        raise ValueError("publication request project_id does not match the project manifest")
    target = request["target"]
    if target["visibility"] != manifest["visibility"]:
        raise ValueError("target visibility must match the manifest visibility")
    if target["visibility"] == "public" and manifest["publication_policy"]["allow_public_release"] is not True:
        raise ValueError("public publication is not allowed by the project manifest")

    operation = target["operation"]
    actions = [
        ("validate_contracts", [], False, False),
        ("verify_artifact_bytes", ["01"], False, False),
        ("resolve_owner_approval", ["01"], False, True),
        ("authenticate_authorized_actor", ["01"], False, False),
        ("verify_target_access_and_scopes", ["04"], False, False),
        ("execute_" + operation, ["02", "03", "04", "05"], True, True),
        ("verify_remote_state", ["06"], False, False),
        ("emit_publication_receipt", ["07"], False, False),
        ("append_audit_event", ["08"], False, False),
    ]
    steps = [
        {
            "step_id": f"{index + 1:02d}",
            "action": action,
            "depends_on": dependencies,
            "side_effect": side_effect,
            "requires_human_approval": requires_approval,
        }
        for index, (action, dependencies, side_effect, requires_approval) in enumerate(actions)
    ]
    return {
        "gpp_version": GPP_VERSION,
        "plan_id": f"urn:gii:gpp:plan:{request['publication_id']}",
        "publication_id": request["publication_id"],
        "idempotency_key": request["idempotency_key"],
        "project_id": manifest["project_id"],
        "platform": target["platform"],
        "operation": operation,
        "namespace": target["namespace"],
        "repository_name": target["repository_name"],
        "options": target.get("options", {}),
        "visibility": target["visibility"],
        "artifact_count": len(manifest["artifacts"]),
        "steps": steps,
        "approval_required": True,
        "approval_status": "pending",
        "execution_authorized": False,
        "plan_only": True,
        "external_side_effects_performed": False,
    }
