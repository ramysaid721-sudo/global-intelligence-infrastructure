"""UPBE 0.1 plan-only project-build workflow contract.

Validates a portable workflow and derives dependency layers. It does not call
models, execute tools, access files, spend budgets, or publish artifacts.
"""
from __future__ import annotations
from typing import Any

UPBE_VERSION = "0.1"
_ALLOWED_ROLES = {"strategic_planner","systems_architect","researcher","software_engineer","ai_ml_engineer","database_engineer","security_reviewer","code_reviewer","testing_verification","performance_optimizer","documentation","integration_engineer","human_approver"}
_FORBIDDEN_KEYS = {"token","access_token","api_key","secret","password","private_key","credentials","authorization"}

def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())

def _contains_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        return any(str(k).lower() in _FORBIDDEN_KEYS or _contains_forbidden_key(v) for k,v in value.items())
    if isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False

def validate_build_workflow(document: Any) -> list[str]:
    """Validate structure and dependency graph, not trust or authorization."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["build workflow must be an object"]
    if document.get("upbe_version") != UPBE_VERSION:
        errors.append(f"upbe_version must equal {UPBE_VERSION}")
    for field in ("build_id","idempotency_key","project_id","goal","created_by_node_id"):
        if not _nonempty(document.get(field)):
            errors.append(f"{field} must be a non-empty string")
    stages = document.get("stages")
    if not isinstance(stages,list) or not stages:
        errors.append("stages must be a non-empty list")
        stages = []
    ids: set[str] = set()
    stage_by_id: dict[str,dict[str,Any]] = {}
    output_refs: set[str] = set()
    for i,stage in enumerate(stages):
        p=f"stages[{i}]"
        if not isinstance(stage,dict):
            errors.append(f"{p} must be an object")
            continue
        sid=stage.get("stage_id")
        if not _nonempty(sid):
            errors.append(f"{p}.stage_id must be a non-empty string")
        elif sid in ids:
            errors.append(f"duplicate stage_id: {sid}")
        else:
            ids.add(sid); stage_by_id[sid]=stage
        if stage.get("role") not in _ALLOWED_ROLES:
            errors.append(f"{p}.role is not a supported role")
        if not _nonempty(stage.get("task")):
            errors.append(f"{p}.task must be a non-empty string")
        for field in ("input_refs","output_artifact_refs","depends_on","acceptance_criteria"):
            value=stage.get(field)
            if not isinstance(value,list):
                errors.append(f"{p}.{field} must be a list")
                continue
            if any(not _nonempty(x) for x in value):
                errors.append(f"{p}.{field} items must be non-empty strings")
        outputs=stage.get("output_artifact_refs",[])
        if isinstance(outputs,list):
            for ref in outputs:
                if _nonempty(ref):
                    if ref in output_refs: errors.append(f"duplicate output artifact reference: {ref}")
                    output_refs.add(ref)
        scopes=stage.get("required_scopes",[])
        if not isinstance(scopes,list) or any(not _nonempty(x) for x in scopes):
            errors.append(f"{p}.required_scopes must be a list of non-empty strings")
        if stage.get("side_effect") is not False:
            errors.append(f"{p}.side_effect must be false in UPBE 0.1")
        if stage.get("requires_human_review") is not True:
            errors.append(f"{p}.requires_human_review must be true")
    graph: dict[str,list[str]]={}
    for sid,stage in stage_by_id.items():
        deps=stage.get("depends_on",[])
        if not isinstance(deps,list): continue
        graph[sid]=[]
        seen=set()
        for dep in deps:
            if not _nonempty(dep): continue
            if dep==sid: errors.append(f"stage {sid} cannot depend on itself")
            if dep not in stage_by_id: errors.append(f"stage {sid} depends on unknown stage {dep}")
            if dep in seen: errors.append(f"stage {sid} has duplicate dependency {dep}")
            seen.add(dep)
            if dep in stage_by_id: graph[sid].append(dep)
    remaining={node:set(deps) for node,deps in graph.items()}
    ready=sorted(node for node,deps in remaining.items() if not deps)
    visited=0
    while ready:
        node=ready.pop(0); visited+=1
        for other in sorted(remaining):
            if node in remaining[other]:
                remaining[other].remove(node)
                if not remaining[other] and other not in ready: ready.append(other); ready.sort()
    if visited != len(remaining): errors.append("stage dependency graph contains a cycle")
    budget=document.get("budget")
    if not isinstance(budget,dict):
        errors.append("budget must be an object")
    else:
        for field in ("max_stages","max_retries_per_stage"):
            value=budget.get(field)
            if not isinstance(value,int) or isinstance(value,bool) or value<0:
                errors.append(f"budget.{field} must be a non-negative integer")
        if isinstance(budget.get("max_stages"),int) and len(stages)>budget["max_stages"]:
            errors.append("stage count exceeds budget.max_stages")
    privacy=document.get("privacy")
    if not isinstance(privacy,dict):
        errors.append("privacy must be an object")
    else:
        if privacy.get("private_data_shared_by_default") is not False:
            errors.append("privacy.private_data_shared_by_default must be false")
        if privacy.get("input_mode") not in {"references_only","public_inline"}:
            errors.append("privacy.input_mode must be references_only or public_inline")
    policy=document.get("execution_policy")
    if not isinstance(policy,dict):
        errors.append("execution_policy must be an object")
    else:
        for key,expected in {"plan_only":True,"execution_authorized":False,"human_approval_required":True,"external_side_effects_performed":False}.items():
            if policy.get(key) is not expected: errors.append(f"execution_policy.{key} must be {str(expected).lower()}")
    if _contains_forbidden_key(document): errors.append("workflow must not contain credentials or secret fields")
    return errors

def build_workflow_plan(document: Any) -> dict[str,Any]:
    """Create deterministic parallelizable layers without executing any stage."""
    errors=validate_build_workflow(document)
    if errors: raise ValueError("invalid UPBE workflow: "+"; ".join(errors))
    stages={stage["stage_id"]:stage for stage in document["stages"]}
    remaining={key:set(stage["depends_on"]) for key,stage in stages.items()}
    layers=[]; completed=set()
    while len(completed)<len(stages):
        layer=sorted(key for key,deps in remaining.items() if key not in completed and deps.issubset(completed))
        if not layer: raise ValueError("UPBE dependency graph cannot be scheduled")
        layers.append(layer); completed.update(layer)
    return {
        "upbe_version":UPBE_VERSION,"build_id":document["build_id"],
        "idempotency_key":document["idempotency_key"],"project_id":document["project_id"],
        "plan_only":True,"execution_authorized":False,"approval_status":"pending",
        "external_side_effects_performed":False,"parallel_layers":layers,
        "stages":[{"stage_id":sid,"role":stages[sid]["role"],"task":stages[sid]["task"],
          "input_refs":list(stages[sid]["input_refs"]),"output_artifact_refs":list(stages[sid]["output_artifact_refs"]),
          "depends_on":list(stages[sid]["depends_on"]),"required_scopes":list(stages[sid]["required_scopes"]),
          "retry_limit":document["budget"]["max_retries_per_stage"],"status":"planned","requires_human_review":True}
          for layer in layers for sid in layer]
    }
