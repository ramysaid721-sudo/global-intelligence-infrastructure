"""UPBE 0.1 plan-only project-build workflow contract."""
from __future__ import annotations

from typing import Any
import hashlib
import json

UPBE_VERSION = "0.1"

_ALLOWED_ROLES = {
    "strategic_planner", "systems_architect", "researcher",
    "software_engineer", "ai_ml_engineer", "database_engineer",
    "security_reviewer", "code_reviewer", "testing_verification",
    "performance_optimizer", "documentation", "integration_engineer",
    "human_approver",
}
_TOP_FIELDS = {
    "upbe_version", "build_id", "idempotency_key", "project_id", "goal",
    "created_by_node_id", "stages", "budget", "privacy", "execution_policy",
}
_STAGE_FIELDS = {
    "stage_id", "role", "task", "input_refs", "output_artifact_refs",
    "depends_on", "required_scopes", "acceptance_criteria", "side_effect",
    "requires_human_review",
}
_FORBIDDEN_KEYS = {
    "token", "access_token", "api_key", "secret", "password",
    "private_key", "credentials", "authorization",
}
_FORBIDDEN_NORMALIZED = {
    "".join(char for char in key if char.isalnum())
    for key in _FORBIDDEN_KEYS
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _unknown_fields(
    value: dict[str, Any], allowed: set[str], path: str, errors: list[str]
) -> None:
    for key in sorted(set(value) - allowed, key=lambda item: str(item)):
        errors.append(f"{path} contains unsupported field {key}")


def _contains_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = "".join(
                char for char in str(key).lower() if char.isalnum()
            )
            if normalized in _FORBIDDEN_NORMALIZED:
                return True
            if _contains_forbidden_key(child):
                return True
    elif isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def validate_build_workflow(document: Any) -> list[str]:
    """Validate structure, dependency order, and artifact provenance references."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["build workflow must be an object"]

    _unknown_fields(document, _TOP_FIELDS, "workflow", errors)
    if document.get("upbe_version") != UPBE_VERSION:
        errors.append(f"upbe_version must equal {UPBE_VERSION}")

    for field in (
        "build_id", "idempotency_key", "project_id", "goal",
        "created_by_node_id",
    ):
        if not _nonempty(document.get(field)):
            errors.append(f"{field} must be a non-empty string")

    stages = document.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append("stages must be a non-empty list")
        stages = []

    stage_ids: set[str] = set()
    stages_by_id: dict[str, dict[str, Any]] = {}
    artifact_producers: dict[str, str] = {}

    for index, stage in enumerate(stages):
        path = f"stages[{index}]"
        if not isinstance(stage, dict):
            errors.append(f"{path} must be an object")
            continue

        _unknown_fields(stage, _STAGE_FIELDS, path, errors)
        stage_id = stage.get("stage_id")
        if not _nonempty(stage_id):
            errors.append(f"{path}.stage_id must be a non-empty string")
        elif stage_id in stage_ids:
            errors.append(f"duplicate stage_id: {stage_id}")
        else:
            stage_ids.add(stage_id)
            stages_by_id[stage_id] = stage

        role = stage.get("role")
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            errors.append(f"{path}.role is not a supported role")
        if not _nonempty(stage.get("task")):
            errors.append(f"{path}.task must be a non-empty string")

        for field in (
            "input_refs", "output_artifact_refs", "depends_on",
            "acceptance_criteria",
        ):
            value = stage.get(field)
            if not isinstance(value, list):
                errors.append(f"{path}.{field} must be a list")
            elif any(not _nonempty(item) for item in value):
                errors.append(
                    f"{path}.{field} items must be non-empty strings"
                )

        output_refs = stage.get("output_artifact_refs", [])
        if isinstance(output_refs, list):
            for artifact_ref in output_refs:
                if not _nonempty(artifact_ref):
                    continue
                if artifact_ref in artifact_producers:
                    errors.append(
                        f"duplicate output artifact reference: {artifact_ref}"
                    )
                else:
                    artifact_producers[artifact_ref] = (
                        stage_id if _nonempty(stage_id) else ""
                    )

        required_scopes = stage.get("required_scopes")
        if not isinstance(required_scopes, list) or any(
            not _nonempty(scope) for scope in required_scopes
        ):
            errors.append(
                f"{path}.required_scopes must be a list of non-empty strings"
            )

        if stage.get("side_effect") is not False:
            errors.append(f"{path}.side_effect must be false in UPBE 0.1")
        if stage.get("requires_human_review") is not True:
            errors.append(f"{path}.requires_human_review must be true")

    dependency_graph: dict[str, list[str]] = {}
    for stage_id, stage in stages_by_id.items():
        dependencies = stage.get("depends_on", [])
        if not isinstance(dependencies, list):
            continue

        dependency_graph[stage_id] = []
        seen_dependencies: set[str] = set()
        for dependency in dependencies:
            if not _nonempty(dependency):
                continue
            if dependency == stage_id:
                errors.append(f"stage {stage_id} cannot depend on itself")
            if dependency not in stages_by_id:
                errors.append(
                    f"stage {stage_id} depends on unknown stage {dependency}"
                )
            if dependency in seen_dependencies:
                errors.append(
                    f"stage {stage_id} has duplicate dependency {dependency}"
                )
            seen_dependencies.add(dependency)
            if dependency in stages_by_id:
                dependency_graph[stage_id].append(dependency)

    # Kahn's algorithm detects cycles without recursing through the graph.
    remaining = {
        stage_id: set(dependencies)
        for stage_id, dependencies in dependency_graph.items()
    }
    ready = sorted(
        stage_id
        for stage_id, dependencies in remaining.items()
        if not dependencies
    )
    visited = 0
    while ready:
        current = ready.pop(0)
        visited += 1
        for other in sorted(remaining):
            if current in remaining[other]:
                remaining[other].remove(current)
                if not remaining[other] and other not in ready:
                    ready.append(other)
                    ready.sort()

    graph_is_acyclic = visited == len(remaining)
    if not graph_is_acyclic:
        errors.append("stage dependency graph contains a cycle")

    if graph_is_acyclic:
        ancestor_cache: dict[str, set[str]] = {}

        def ancestors_of(stage_id: str) -> set[str]:
            if stage_id in ancestor_cache:
                return ancestor_cache[stage_id]
            ancestors: set[str] = set()
            for dependency in dependency_graph.get(stage_id, []):
                ancestors.add(dependency)
                ancestors.update(ancestors_of(dependency))
            ancestor_cache[stage_id] = ancestors
            return ancestors

        for stage_id, stage in stages_by_id.items():
            input_refs = stage.get("input_refs", [])
            if not isinstance(input_refs, list):
                continue
            ancestors = ancestors_of(stage_id)
            for artifact_ref in input_refs:
                producer = artifact_producers.get(artifact_ref)
                if producer is not None and producer not in ancestors:
                    errors.append(
                        f"stage {stage_id} consumes artifact {artifact_ref} "
                        f"without depending on its producer {producer}"
                    )

    budget = document.get("budget")
    if not isinstance(budget, dict):
        errors.append("budget must be an object")
    else:
        _unknown_fields(
            budget, {"max_stages", "max_retries_per_stage"}, "budget", errors
        )
        for field in ("max_stages", "max_retries_per_stage"):
            value = budget.get(field)
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < 0
                or value > 9_007_199_254_740_991
            ):
                errors.append(
                    f"budget.{field} must be a non-negative integer"
                )
        max_stages = budget.get("max_stages")
        if (
            isinstance(max_stages, int)
            and not isinstance(max_stages, bool)
            and len(stages) > max_stages
        ):
            errors.append("stage count exceeds budget.max_stages")

    privacy = document.get("privacy")
    if not isinstance(privacy, dict):
        errors.append("privacy must be an object")
    else:
        _unknown_fields(
            privacy,
            {"private_data_shared_by_default", "input_mode"},
            "privacy",
            errors,
        )
        if privacy.get("private_data_shared_by_default") is not False:
            errors.append(
                "privacy.private_data_shared_by_default must be false"
            )
        input_mode = privacy.get("input_mode")
        if not isinstance(input_mode, str) or input_mode not in (
            "references_only", "public_inline"
        ):
            errors.append(
                "privacy.input_mode must be references_only or public_inline"
            )

    execution_policy = document.get("execution_policy")
    if not isinstance(execution_policy, dict):
        errors.append("execution_policy must be an object")
    else:
        _unknown_fields(
            execution_policy,
            {
                "plan_only", "execution_authorized",
                "human_approval_required", "external_side_effects_performed",
            },
            "execution_policy",
            errors,
        )
        required_values = {
            "plan_only": True,
            "execution_authorized": False,
            "human_approval_required": True,
            "external_side_effects_performed": False,
        }
        for field, expected in required_values.items():
            if execution_policy.get(field) is not expected:
                errors.append(
                    f"execution_policy.{field} must be {str(expected).lower()}"
                )

    if _contains_forbidden_key(document):
        errors.append("workflow must not contain credentials or secret fields")
    return errors


def build_workflow_plan(document: Any) -> dict[str, Any]:
    """Create deterministic topological layers; never execute any stage."""
    errors = validate_build_workflow(document)
    if errors:
        raise ValueError("invalid UPBE workflow: " + "; ".join(errors))

    stages = {
        stage["stage_id"]: stage for stage in document["stages"]
    }
    remaining = {
        stage_id: set(stage["depends_on"])
        for stage_id, stage in stages.items()
    }
    layers: list[list[str]] = []
    completed: set[str] = set()

    while len(completed) < len(stages):
        layer = sorted(
            stage_id
            for stage_id, dependencies in remaining.items()
            if stage_id not in completed
            and dependencies.issubset(completed)
        )
        if not layer:
            raise ValueError("UPBE dependency graph cannot be scheduled")
        layers.append(layer)
        completed.update(layer)

    return {
        "upbe_version": UPBE_VERSION,
        "build_id": document["build_id"],
        "idempotency_key": document["idempotency_key"],
        "project_id": document["project_id"],
        "plan_only": True,
        "execution_authorized": False,
        "approval_status": "pending",
        "external_side_effects_performed": False,
        "parallel_layers": layers,
        "stages": [
            {
                "stage_id": stage_id,
                "role": stages[stage_id]["role"],
                "task": stages[stage_id]["task"],
                "input_refs": list(stages[stage_id]["input_refs"]),
                "output_artifact_refs": list(
                    stages[stage_id]["output_artifact_refs"]
                ),
                "depends_on": list(stages[stage_id]["depends_on"]),
                "required_scopes": list(
                    stages[stage_id]["required_scopes"]
                ),
                "retry_limit": document["budget"]["max_retries_per_stage"],
                "status": "planned",
                "requires_human_review": True,
            }
            for layer in layers
            for stage_id in layer
        ],
    }


def _validate_canonical_value(value: Any, path: str = "$") -> None:
    """Restrict digest input to the cross-language JSON-safe value profile."""
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        if abs(value) > 9_007_199_254_740_991:
            raise ValueError(f"{path} integer exceeds the interoperable safe range")
        return
    if isinstance(value, float):
        raise ValueError(f"{path} floating-point values are not allowed in UPBE digests")
    if isinstance(value, str):
        if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise ValueError(f"{path} contains an unpaired Unicode surrogate")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_canonical_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.isascii():
                raise ValueError(f"{path} object keys must be ASCII strings")
            _validate_canonical_value(key, f"{path}.<key>")
            _validate_canonical_value(item, f"{path}.{key}")
        return
    raise ValueError(f"{path} contains a value outside the UPBE digest profile")


def canonical_plan_json(plan: Any) -> str:
    """Serialize a plan using GII's restricted, cross-language canonical JSON profile.

    Object keys are sorted lexicographically; arrays retain order; strings use
    minimal JSON escaping and UTF-8; floats and unpaired surrogates are rejected.
    """
    _validate_canonical_value(plan)
    return json.dumps(
        plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )


def build_plan_digest(document: Any) -> str:
    """Return SHA-256 of the canonical plan, excluding any external digest field."""
    plan = build_workflow_plan(document)
    canonical = canonical_plan_json(plan).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()
