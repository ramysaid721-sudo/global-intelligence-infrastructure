"""Deterministic, plan-only UPBE 0.1 -> GIC 1.0 projection."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit
import hashlib
import re

from .build import build_workflow_plan, canonical_plan_json, validate_build_workflow
from .contracts import validate_task_envelope

PROJECTION_VERSION = "0.1"
_CONTEXT_FIELDS = {
    "projection_version", "issued_at", "issuer_node_id", "workflow_ref",
    "targets", "data_class", "consent_grant_ref", "timeout_seconds",
}
_TARGET_FIELDS = {
    "stage_id", "capability_id", "node_id", "capability_version",
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _digest(domain: str, *parts: str) -> str:
    """Hash an unambiguous canonical JSON tuple with a domain separator."""
    payload = canonical_plan_json([domain, *parts]).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def validate_projection_context(context: Any, workflow: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(context, dict):
        return ["projection context must be an object"]
    unknown = sorted(set(context) - _CONTEXT_FIELDS, key=str)
    errors.extend(f"projection context contains unsupported field {key}" for key in unknown)
    if context.get("projection_version") != PROJECTION_VERSION:
        errors.append(f"projection_version must equal {PROJECTION_VERSION}")
    for field in ("issued_at", "issuer_node_id", "workflow_ref", "data_class"):
        if not _nonempty(context.get(field)):
            errors.append(f"{field} must be a non-empty string")
    issued_at = context.get("issued_at")
    if _nonempty(issued_at):
        # Reuse the normative GIC timestamp validator instead of trusting
        # JSON Schema's optional format assertion.
        probe = {
            "gic_version": "1.0", "task_id": "probe",
            "idempotency_key": "probe", "created_at": issued_at,
            "issuer": {"node_id": "probe"},
            "target": {"capability_id": "probe"}, "input": {},
        }
        errors.extend(
            f"issued_at: {error}" for error in validate_task_envelope(probe)
            if "created_at" in error
        )
    workflow_ref = context.get("workflow_ref")
    if _nonempty(workflow_ref):
        if any(ord(ch) <= 0x20 or ord(ch) == 0x7f for ch in workflow_ref):
            errors.append("workflow_ref must not contain whitespace or control characters")
        if re.search(r"%(?![0-9a-fA-F]{2})", workflow_ref):
            errors.append("workflow_ref contains an invalid percent escape")
        try:
            parsed_ref = urlsplit(workflow_ref)
            _ = parsed_ref.port
            if parsed_ref.scheme.lower() in {"http", "https"} and (not parsed_ref.netloc or not parsed_ref.hostname):
                raise ValueError("HTTP(S) URI references require an authority host")
        except ValueError:
            errors.append("workflow_ref must be a valid URI-reference")
    if "consent_grant_ref" in context and not _nonempty(context["consent_grant_ref"]):
        errors.append("consent_grant_ref must be a non-empty string when present")
    if "timeout_seconds" in context:
        value = context["timeout_seconds"]
        if (isinstance(value, bool) or not isinstance(value, int)
                or value <= 0 or value > 9_007_199_254_740_991):
            errors.append("timeout_seconds must be a positive safe integer")
    if not isinstance(workflow, dict) or not isinstance(workflow.get("stages"), list):
        errors.append("workflow must contain a stages list")
        return errors
    targets = context.get("targets")
    if not isinstance(targets, list) or not targets:
        errors.append("targets must be a non-empty list")
        return errors
    stage_ids = [
        stage.get("stage_id") for stage in workflow["stages"]
        if isinstance(stage, dict) and _nonempty(stage.get("stage_id"))
    ]
    seen: set[str] = set()
    for index, target in enumerate(targets):
        path = f"targets[{index}]"
        if not isinstance(target, dict):
            errors.append(f"{path} must be an object")
            continue
        for key in sorted(set(target) - _TARGET_FIELDS):
            errors.append(f"{path} contains unsupported field {key}")
        stage_id = target.get("stage_id")
        if not _nonempty(stage_id):
            errors.append(f"{path}.stage_id must be a non-empty string")
        elif stage_id in seen:
            errors.append(f"duplicate target mapping for stage {stage_id}")
        else:
            seen.add(stage_id)
            if stage_id not in stage_ids:
                errors.append(f"target mapping references unknown stage {stage_id}")
        for field in ("capability_id",):
            if not _nonempty(target.get(field)):
                errors.append(f"{path}.{field} must be a non-empty string")
        for field in ("node_id", "capability_version"):
            if field in target and not _nonempty(target[field]):
                errors.append(f"{path}.{field} must be a non-empty string when present")
    for stage_id in stage_ids:
        if stage_id not in seen:
            errors.append(f"missing target mapping for stage {stage_id}")
    return errors


def project_workflow_to_gic(workflow: Any, context: Any) -> dict[str, Any]:
    """Build GIC task envelopes only; this function never dispatches or executes."""
    workflow_errors = validate_build_workflow(workflow)
    if workflow_errors:
        raise ValueError("invalid UPBE workflow: " + "; ".join(workflow_errors))
    context_errors = validate_projection_context(context, workflow)
    if context_errors:
        raise ValueError("invalid projection context: " + "; ".join(context_errors))

    plan = build_workflow_plan(workflow)
    targets = {item["stage_id"]: item for item in context["targets"]}
    tasks: list[dict[str, Any]] = []
    for stage in plan["stages"]:
        stage_id = stage["stage_id"]
        target = targets[stage_id]
        task_id = "urn:gii:task:upbe-gic:0.1:" + _digest(
            "gii.upbe-gic.task-id.v0.1", workflow["build_id"],
            stage_id, workflow["idempotency_key"],
        )
        idempotency_key = "gii-upbe-gic-v0.1-" + _digest(
            "gii.upbe-gic.idempotency.v0.1", workflow["build_id"],
            stage_id, workflow["idempotency_key"],
        )
        stage_ref = "urn:gii:upbe-stage-ref:0.1:" + _digest(
            "gii.upbe-gic.stage-ref.v0.1", context["workflow_ref"], stage_id,
        )
        envelope: dict[str, Any] = {
            "gic_version": "1.0",
            "task_id": task_id,
            "idempotency_key": idempotency_key,
            "created_at": context["issued_at"],
            "issuer": {"node_id": context["issuer_node_id"]},
            "target": {"capability_id": target["capability_id"]},
            "input": {
                "workflow_ref": context["workflow_ref"],
                "stage_ref": stage_ref,
                "input_refs": list(stage["input_refs"]),
                "output_artifact_refs": list(stage["output_artifact_refs"]),
            },
            "constraints": {
                "required_scopes": list(stage["required_scopes"]),
                "data_class": context["data_class"],
            },
        }
        if "node_id" in target:
            envelope["target"]["node_id"] = target["node_id"]
        if "capability_version" in target:
            envelope["target"]["capability_version"] = target["capability_version"]
        if "timeout_seconds" in context:
            envelope["constraints"]["timeout_seconds"] = context["timeout_seconds"]
        if "consent_grant_ref" in context:
            envelope["consent"] = {"grant_ref": context["consent_grant_ref"]}
        gic_errors = validate_task_envelope(envelope)
        if gic_errors:
            raise ValueError(
                f"projected GIC envelope for {stage_id} is invalid: "
                + "; ".join(gic_errors)
            )
        tasks.append(envelope)

    projection: dict[str, Any] = {
        "projection_version": PROJECTION_VERSION,
        "build_id": workflow["build_id"],
        "workflow_ref": context["workflow_ref"],
        "tasks": tasks,
        "parallel_layers": [list(layer) for layer in plan["parallel_layers"]],
        "plan_only": True,
        "execution_authorized": False,
        "approval_status": "pending",
        "consent_status": "unverified",
        "external_side_effects_performed": False,
    }
    projection["projection_digest"] = hashlib.sha256(
        canonical_plan_json(projection).encode("utf-8")
    ).hexdigest()
    return projection
