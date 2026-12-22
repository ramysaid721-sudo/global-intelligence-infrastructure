"""GPP 1.0 project and publication-intent contracts.

These validators describe artifacts and proposed publication operations. They do
not upload files, authenticate platform accounts, verify approvals, or execute
external side effects.
"""
from __future__ import annotations

import re
from typing import Any

_SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_SAFE_PATH = re.compile(r"^(?!/)(?!.*(?:^|/)\.\.(?:/|$))(?!.*(?:^|/)\.(?:/|$))(?!.*//)[A-Za-z0-9._@+/-]+$")
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")


def _object(value: Any, name: str, errors: list[str]) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        errors.append(f"{name} must be an object")
        return None
    return value


def _string(value: Any, name: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{name} must be a non-empty string")


def _string_list(value: Any, name: str, errors: list[str]) -> None:
    if not isinstance(value, list):
        errors.append(f"{name} must be a list")
        return
    for i, item in enumerate(value):
        _string(item, f"{name}[{i}]", errors)


def validate_project_manifest(document: Any) -> list[str]:
    """Validate a GPP project artifact manifest without trusting its claims."""
    errors: list[str] = []
    data = _object(document, "project manifest", errors)
    if data is None:
        return errors
    if data.get("gpp_version") != GPP_VERSION:
        errors.append(f"gpp_version must equal {GPP_VERSION}")
    for field in ("project_id", "title", "description", "license", "created_by_node_id"):
        _string(data.get(field), field, errors)
    visibility = data.get("visibility")
    if not isinstance(visibility, str) or visibility not in {"public", "private", "unlisted"}:
        errors.append("visibility must be public, private, or unlisted")
    artifacts = data.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        errors.append("artifacts must be a non-empty list")
    else:
        seen: set[str] = set()
        for i, item in enumerate(artifacts):
            artifact = _object(item, f"artifacts[{i}]", errors)
            if artifact is None:
                continue
            path = artifact.get("path")
            _string(path, f"artifacts[{i}].path", errors)
            if isinstance(path, str) and path:
                if not _SAFE_PATH.fullmatch(path) or path in {".", ".."} or "//" in path or path.endswith("/") or "\\" in path:
                    errors.append(f"artifacts[{i}].path must be a safe relative path without traversal")
                if path in seen:
                    errors.append(f"duplicate artifact path: {path}")
                seen.add(path)
            _string(artifact.get("media_type"), f"artifacts[{i}].media_type", errors)
            digest = artifact.get("sha256")
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                errors.append(f"artifacts[{i}].sha256 must be 64 lowercase hexadecimal characters")
            size = artifact.get("size_bytes")
            if not isinstance(size, int) or isinstance(size, bool) or size < 0 or size > 9007199254740991:
                errors.append(f"artifacts[{i}].size_bytes must be a non-negative integer")
    provenance = _object(data.get("provenance"), "provenance", errors)
    if provenance is not None:
        _string(provenance.get("created_by_node_id"), "provenance.created_by_node_id", errors)
        if provenance.get("created_by_node_id") != data.get("created_by_node_id"):
            errors.append("provenance.created_by_node_id must match created_by_node_id")
        _string_list(provenance.get("model_ids", []), "provenance.model_ids", errors)
        _string_list(provenance.get("source_task_ids", []), "provenance.source_task_ids", errors)
    policy = _object(data.get("publication_policy"), "publication_policy", errors)
    if policy is not None:
        if visibility == "public" and policy.get("allow_public_release") is not True:
            errors.append("public visibility requires publication_policy.allow_public_release=true")
        if policy.get("human_approval_required") is not True:
            errors.append("publication_policy.human_approval_required must be true")
        if not isinstance(policy.get("allow_public_release"), bool):
            errors.append("publication_policy.allow_public_release must be boolean")
    forbidden = {"credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"}
    def contains_secret_key(value: Any) -> bool:
        if isinstance(value, dict):
            return any(str(key).lower() in forbidden or contains_secret_key(item) for key, item in value.items())
        if isinstance(value, list):
            return any(contains_secret_key(item) for item in value)
        return False
    if contains_secret_key(data):
        errors.append("project manifests must not contain credentials or secret fields")
    return errors


def validate_publication_request(document: Any) -> list[str]:
    """Validate a proposed platform operation; never treats it as authorization."""
    errors: list[str] = []
    data = _object(document, "publication request", errors)
    if data is None:
        return errors
    if data.get("gpp_version") != GPP_VERSION:
        errors.append(f"gpp_version must equal {GPP_VERSION}")
    for field in ("publication_id", "idempotency_key", "project_id", "requested_by_node_id"):
        _string(data.get(field), field, errors)
    target = _object(data.get("target"), "target", errors)
    if target is not None:
        if not isinstance(target.get("platform"), str) or target.get("platform") not in {"github", "gitlab", "huggingface", "generic"}:
            errors.append("target.platform must be github, gitlab, huggingface, or generic")
        if not isinstance(target.get("operation"), str) or target.get("operation") not in {
            "create_repository", "create_branch", "commit_files",
            "open_pull_request", "create_release", "update_existing_project",
        }:
            errors.append("target.operation is not supported")
        _string(target.get("namespace"), "target.namespace", errors)
        _string(target.get("repository_name"), "target.repository_name", errors)
        options = target.get("options", {})
        if not isinstance(options, dict):
            errors.append("target.options must be an object")
        else:
            required_options = {
                "create_repository": (),
                "create_branch": ("branch_name",),
                "commit_files": ("branch_name", "commit_message"),
                "open_pull_request": ("head_branch", "base_branch", "title"),
                "create_release": ("tag_name", "release_title"),
                "update_existing_project": ("branch_name", "commit_message"),
            }.get(target.get("operation"), ())
            for field in required_options:
                _string(options.get(field), f"target.options.{field}", errors)
        if not isinstance(target.get("visibility"), str) or target.get("visibility") not in {"public", "private", "unlisted"}:
            errors.append("target.visibility must be public, private, or unlisted")
    approval = _object(data.get("approval"), "approval", errors)
    if approval is not None:
        if approval.get("status") != "pending":
            errors.append("approval.status must be pending in a publication proposal")
        if approval.get("required") is not True:
            errors.append("approval.required must be true")
    if data.get("execution_authorized") is not False:
        errors.append("execution_authorized must be false in a publication proposal")
    forbidden = {"credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"}
    def contains_secret_key(value: Any) -> bool:
        if isinstance(value, dict):
            return any(str(key).lower() in forbidden or contains_secret_key(item) for key, item in value.items())
        if isinstance(value, list):
            return any(contains_secret_key(item) for item in value)
        return False
    if contains_secret_key(data):
        errors.append("publication requests must not contain credentials or secret fields")
    return errors


def validate_publication_receipt(document: Any) -> list[str]:
    """Validate a platform adapter receipt; it does not prove the remote action occurred."""
    from datetime import datetime
    from urllib.parse import urlsplit

    errors: list[str] = []
    data = _object(document, "publication receipt", errors)
    if data is None:
        return errors
    if data.get("gpp_version") != GPP_VERSION:
        errors.append(f"gpp_version must equal {GPP_VERSION}")
    for field in ("publication_id", "idempotency_key", "actor_id", "completed_at"):
        _string(data.get(field), field, errors)
    platform = data.get("platform")
    if not isinstance(platform, str) or platform not in {"github", "gitlab", "huggingface", "generic"}:
        errors.append("platform must be github, gitlab, huggingface, or generic")
    operation = data.get("operation")
    allowed_operations = {
        "create_repository", "create_branch", "commit_files",
        "open_pull_request", "create_release", "update_existing_project",
    }
    if not isinstance(operation, str) or operation not in allowed_operations:
        errors.append("operation is not supported")
    status = data.get("status")
    if not isinstance(status, str) or status not in {"succeeded", "failed", "partial"}:
        errors.append("status must be succeeded, failed, or partial")
    completed_at = data.get("completed_at")
    if isinstance(completed_at, str):
        if _TIMESTAMP.fullmatch(completed_at) is None:
            errors.append("completed_at must be an ISO-8601 timestamp with timezone")
        try:
            parsed = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                errors.append("completed_at must include a timezone")
        except ValueError:
            errors.append("completed_at must be an ISO-8601 timestamp with timezone")
    if status == "succeeded":
        for field in ("repository_url", "revision_id", "approval_ref"):
            _string(data.get(field), field, errors)
        url = data.get("repository_url")
        if isinstance(url, str) and url.strip():
            try:
                parsed_url = urlsplit(url)
                if parsed_url.scheme.lower() not in {"http", "https"} or not parsed_url.netloc or not parsed_url.hostname:
                    errors.append("repository_url must be an absolute HTTP(S) URL")
            except ValueError:
                errors.append("repository_url must be an absolute HTTP(S) URL")
    artifacts = data.get("artifacts")
    if not isinstance(artifacts, list):
        errors.append("artifacts must be a list")
    else:
        seen: set[str] = set()
        for index, item in enumerate(artifacts):
            artifact = _object(item, f"artifacts[{index}]", errors)
            if artifact is None:
                continue
            path = artifact.get("path")
            _string(path, f"artifacts[{index}].path", errors)
            if isinstance(path, str):
                if not _SAFE_PATH.fullmatch(path):
                    errors.append(f"artifacts[{index}].path must be a safe relative path")
                if path in seen:
                    errors.append(f"duplicate receipt artifact path: {path}")
                seen.add(path)
            digest = artifact.get("sha256")
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                errors.append(f"artifacts[{index}].sha256 must be 64 lowercase hexadecimal characters")
    forbidden = {"credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"}
    def contains_secret_key(value: Any) -> bool:
        if isinstance(value, dict):
            return any(str(key).lower() in forbidden or contains_secret_key(item) for key, item in value.items())
        if isinstance(value, list):
            return any(contains_secret_key(item) for item in value)
        return False
    if contains_secret_key(data):
        errors.append("publication receipts must not contain credentials or secret fields")
    return errors


def validate_publication_plan(document: Any) -> list[str]:
    """Validate a non-executable GPP plan and its mandatory safety invariants."""
    errors: list[str] = []
    data = _object(document, "publication plan", errors)
    if data is None:
        return errors
    if data.get("gpp_version") != GPP_VERSION:
        errors.append(f"gpp_version must equal {GPP_VERSION}")
    for field in ("plan_id", "publication_id", "idempotency_key", "project_id", "repository_name", "namespace"):
        _string(data.get(field), field, errors)
    platform = data.get("platform")
    if not isinstance(platform, str) or platform not in {"github", "gitlab", "huggingface", "generic"}:
        errors.append("platform is not supported")
    operation = data.get("operation")
    if not isinstance(operation, str) or operation not in {
        "create_repository", "create_branch", "commit_files",
        "open_pull_request", "create_release", "update_existing_project",
    }:
        errors.append("operation is not supported")
    visibility = data.get("visibility")
    if not isinstance(visibility, str) or visibility not in {"public", "private", "unlisted"}:
        errors.append("visibility is not supported")
    count = data.get("artifact_count")
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        errors.append("artifact_count must be a positive integer")
    if data.get("approval_required") is not True:
        errors.append("approval_required must be true")
    if data.get("approval_status") != "pending":
        errors.append("approval_status must be pending")
    if data.get("execution_authorized") is not False:
        errors.append("execution_authorized must be false")
    if data.get("plan_only") is not True:
        errors.append("plan_only must be true")
    if data.get("external_side_effects_performed") is not False:
        errors.append("external_side_effects_performed must be false")
    options = data.get("options")
    if not isinstance(options, dict):
        errors.append("options must be an object")
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps must be a non-empty list")
    else:
        seen_ids: set[str] = set()
        side_effect_actions: list[str] = []
        approval_gates = 0
        for index, item in enumerate(steps):
            step = _object(item, f"steps[{index}]", errors)
            if step is None:
                continue
            step_id = step.get("step_id")
            if not isinstance(step_id, str) or not re.fullmatch(r"\d{2}", step_id):
                errors.append(f"steps[{index}].step_id must be a two-digit string")
            elif step_id in seen_ids:
                errors.append(f"duplicate step_id: {step_id}")
            else:
                seen_ids.add(step_id)
            _string(step.get("action"), f"steps[{index}].action", errors)
            if not isinstance(step.get("side_effect"), bool):
                errors.append(f"steps[{index}].side_effect must be boolean")
            elif step["side_effect"]:
                side_effect_actions.append(step.get("action", ""))
            if not isinstance(step.get("requires_human_approval"), bool):
                errors.append(f"steps[{index}].requires_human_approval must be boolean")
            if step.get("action") == "resolve_owner_approval":
                approval_gates += 1
                if step.get("requires_human_approval") is not True:
                    errors.append("resolve_owner_approval step must require human approval")
        expected_action = "execute_" + str(data.get("operation"))
        if side_effect_actions != [expected_action]:
            errors.append("exactly one side-effect step must match the requested operation")
        if approval_gates != 1:
            errors.append("plan must contain exactly one resolve_owner_approval gate")
    forbidden = {"credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"}
    def contains_secret_key(value: Any) -> bool:
        if isinstance(value, dict):
            return any(str(key).lower() in forbidden or contains_secret_key(item) for key, item in value.items())
        if isinstance(value, list):
            return any(contains_secret_key(item) for item in value)
        return False
    if contains_secret_key(data):
        errors.append("publication plans must not contain credentials or secret fields")
    _validate_plan_dependencies(data, errors)
    return errors


def _validate_plan_dependencies(data: dict[str, Any], errors: list[str]) -> None:
    steps = data.get("steps")
    if not isinstance(steps, list):
        return
    dependencies_by_id: dict[str, list[str]] = {}
    actions_by_id: dict[str, str] = {}
    for step in steps:
        if not isinstance(step, dict):
            continue
        step_id = step.get("step_id")
        action = step.get("action")
        dependencies = step.get("depends_on")
        if isinstance(step_id, str):
            actions_by_id[step_id] = action if isinstance(action, str) else ""
            if not isinstance(dependencies, list) or any(not isinstance(item, str) for item in dependencies):
                errors.append("steps.depends_on must be a list of step ID strings")
            else:
                dependencies_by_id[step_id] = dependencies
                if len(dependencies) != len(set(dependencies)):
                    errors.append("step dependencies must be unique")
                if step_id in dependencies:
                    errors.append("a step cannot depend on itself")
        if step.get("side_effect") is True and step.get("requires_human_approval") is not True:
            errors.append("side-effect step must require human approval")
    known_ids = set(actions_by_id)
    for step_id, dependencies in dependencies_by_id.items():
        for dependency in dependencies:
            if dependency not in known_ids:
                errors.append("step " + step_id + " depends on unknown step " + dependency)
    visiting: set[str] = set()
    visited: set[str] = set()
    def visit(step_id: str) -> None:
        if step_id in visiting:
            errors.append("step dependency graph must be acyclic")
            return
        if step_id in visited:
            return
        visiting.add(step_id)
        for dependency in dependencies_by_id.get(step_id, []):
            if dependency in dependencies_by_id:
                visit(dependency)
        visiting.remove(step_id)
        visited.add(step_id)
    for step_id in dependencies_by_id:
        visit(step_id)
    expected_action = "execute_" + str(data.get("operation"))
    execution_ids = [step_id for step_id, action in actions_by_id.items() if action == expected_action]
    approval_ids = [step_id for step_id, action in actions_by_id.items() if action == "resolve_owner_approval"]
    artifact_ids = [step_id for step_id, action in actions_by_id.items() if action == "verify_artifact_bytes"]
    auth_ids = [step_id for step_id, action in actions_by_id.items() if action == "authenticate_authorized_actor"]
    scope_ids = [step_id for step_id, action in actions_by_id.items() if action == "verify_target_access_and_scopes"]
    if len(execution_ids) == 1:
        execution_dependencies = dependencies_by_id.get(execution_ids[0], [])
        required_groups = (artifact_ids, approval_ids, auth_ids, scope_ids)
        if any(len(group) != 1 or group[0] not in execution_dependencies for group in required_groups):
            errors.append("publication side-effect step must depend on artifact verification, approval, authentication, and target-scope checks")
