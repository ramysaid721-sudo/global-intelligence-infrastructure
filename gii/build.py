"""UPBE 0.1 plan-only project-build workflow contract."""
from __future__ import annotations
from typing import Any
UPBE_VERSION="0.1"
_ALLOWED_ROLES={"strategic_planner","systems_architect","researcher","software_engineer","ai_ml_engineer","database_engineer","security_reviewer","code_reviewer","testing_verification","performance_optimizer","documentation","integration_engineer","human_approver"}
_FORBIDDEN_KEYS={"token","access_token","api_key","secret","password","private_key","credentials","authorization"}
_TOP={"upbe_version","build_id","idempotency_key","project_id","goal","created_by_node_id","stages","budget","privacy","execution_policy"}
_STAGE={"stage_id","role","task","input_refs","output_artifact_refs","depends_on","required_scopes","acceptance_criteria","side_effect","requires_human_review"}
def _nonempty(v:Any)->bool: return isinstance(v,str) and bool(v.strip())
def _unknown(obj:dict,allowed:set,path:str,errors:list)->None:
    for key in sorted(set(obj)-allowed): errors.append(f"{path} contains unsupported field {key}")
def _contains_forbidden(value:Any)->bool:
    if isinstance(value,dict):
        for k,v in value.items():
            normalized="".join(ch for ch in str(k).lower() if ch.isalnum())
            if normalized in {"".join(ch for ch in item if ch.isalnum()) for item in _FORBIDDEN_KEYS} or _contains_forbidden(v): return True
    if isinstance(value,list): return any(_contains_forbidden(v) for v in value)
    return False
def validate_build_workflow(document:Any)->list[str]:
    errors=[]
    if not isinstance(document,dict): return ["build workflow must be an object"]
    _unknown(document,_TOP,"workflow",errors)
    if document.get("upbe_version")!=UPBE_VERSION: errors.append("upbe_version must equal 0.1")
    for f in ("build_id","idempotency_key","project_id","goal","created_by_node_id"):
        if not _nonempty(document.get(f)): errors.append(f"{f} must be a non-empty string")
    stages=document.get("stages")
    if not isinstance(stages,list) or not stages: errors.append("stages must be a non-empty list"); stages=[]
    ids=set(); by_id={}; producers={}
    for i,s in enumerate(stages):
        p=f"stages[{i}]"
        if not isinstance(s,dict): errors.append(f"{p} must be an object"); continue
        _unknown(s,_STAGE,p,errors)
        sid=s.get("stage_id")
        if not _nonempty(sid): errors.append(f"{p}.stage_id must be a non-empty string")
        elif sid in ids: errors.append(f"duplicate stage_id: {sid}")
        else: ids.add(sid); by_id[sid]=s
        role=s.get("role")
        if not isinstance(role,str) or role not in _ALLOWED_ROLES: errors.append(f"{p}.role is not a supported role")
        if not _nonempty(s.get("task")): errors.append(f"{p}.task must be a non-empty string")
        for f in ("input_refs","output_artifact_refs","depends_on","acceptance_criteria"):
            v=s.get(f)
            if not isinstance(v,list): errors.append(f"{p}.{f} must be a list")
            elif any(not _nonempty(x) for x in v): errors.append(f"{p}.{f} items must be non-empty strings")
        outs=s.get("output_artifact_refs",[])
        if isinstance(outs,list):
            for ref in outs:
                if _nonempty(ref):
                    if ref in producers: errors.append(f"duplicate output artifact reference: {ref}")
                    else: producers[ref]=sid if _nonempty(sid) else ""
        scopes=s.get("required_scopes",[])
        if not isinstance(scopes,list) or any(not _nonempty(x) for x in scopes): errors.append(f"{p}.required_scopes must be a list of non-empty strings")
        if s.get("side_effect") is not False: errors.append(f"{p}.side_effect must be false in UPBE 0.1")
        if s.get("requires_human_review") is not True: errors.append(f"{p}.requires_human_review must be true")
    graph={}
    for sid,s in by_id.items():
        deps=s.get("depends_on",[])
        if not isinstance(deps,list): continue
        graph[sid]=[]; seen=set()
        for dep in deps:
            if not _nonempty(dep): continue
            if dep==sid: errors.append(f"stage {sid} cannot depend on itself")
            if dep not in by_id: errors.append(f"stage {sid} depends on unknown stage {dep}")
            if dep in seen: errors.append(f"stage {sid} has duplicate dependency {dep}")
            seen.add(dep)
            if dep in by_id: graph[sid].append(dep)
    remaining={n:set(ds) for n,ds in graph.items()}
    ready=sorted(n for n,ds in remaining.items() if not ds); visited=0
    while ready:
        n=ready.pop(0); visited+=1
        for other in sorted(remaining):
            if n in remaining[other]:
                remaining[other].remove(n)
                if not remaining[other] and other not in ready: ready.append(other); ready.sort()
    acyclic=visited==len(remaining)
    if not acyclic: errors.append("stage dependency graph contains a cycle")
    if acyclic:
        cache={}
        def ancestors(sid):
            if sid in cache: return cache[sid]
            found=set()
            for dep in graph.get(sid,[]): found.add(dep); found.update(ancestors(dep))
            cache[sid]=found
            return found
        for sid,s in by_id.items():
            ins=s.get("input_refs",[])
            if isinstance(ins,list):
                for ref in ins:
                    producer=producers.get(ref)
                    if producer is not None and producer not in ancestors(sid):
                        errors.append(f"stage {sid} consumes artifact {ref} without depending on its producer {producer}")
    budget=document.get("budget")
    if not isinstance(budget,dict): errors.append("budget must be an object")
    else:
        _unknown(budget,{"max_stages","max_retries_per_stage"},"budget",errors)
        for f in ("max_stages","max_retries_per_stage"):
            v=budget.get(f)
            if not isinstance(v,int) or isinstance(v,bool) or v<0: errors.append(f"budget.{f} must be a non-negative integer")
        m=budget.get("max_stages")
        if isinstance(m,int) and not isinstance(m,bool) and len(stages)>m: errors.append("stage count exceeds budget.max_stages")
    privacy=document.get("privacy")
    if not isinstance(privacy,dict): errors.append("privacy must be an object")
    else:
        _unknown(privacy,{"private_data_shared_by_default","input_mode"},"privacy",errors)
        if privacy.get("private_data_shared_by_default") is not False: errors.append("privacy.private_data_shared_by_default must be false")
        mode=privacy.get("input_mode")
        if not isinstance(mode,str) or mode not in ("references_only","public_inline"): errors.append("privacy.input_mode must be references_only or public_inline")
    policy=document.get("execution_policy")
    if not isinstance(policy,dict): errors.append("execution_policy must be an object")
    else:
        _unknown(policy,{"plan_only","execution_authorized","human_approval_required","external_side_effects_performed"},"execution_policy",errors)
        for k,expected in {"plan_only":True,"execution_authorized":False,"human_approval_required":True,"external_side_effects_performed":False}.items():
            if policy.get(k) is not expected: errors.append(f"execution_policy.{k} must be {str(expected).lower()}")
    if _contains_forbidden(document): errors.append("workflow must not contain credentials or secret fields")
    return errors
def build_workflow_plan(document:Any)->dict[str,Any]:
    errors=validate_build_workflow(document)
    if errors: raise ValueError("invalid UPBE workflow: "+"; ".join(errors))
    stages={s["stage_id"]:s for s in document["stages"]}
    remaining={k:set(s["depends_on"]) for k,s in stages.items()}
    layers=[]; done=set()
    while len(done)<len(stages):
        layer=sorted(k for k,deps in remaining.items() if k not in done and deps.issubset(done))
        if not layer: raise ValueError("UPBE dependency graph cannot be scheduled")
        layers.append(layer); done.update(layer)
    return {"upbe_version":UPBE_VERSION,"build_id":document["build_id"],"idempotency_key":document["idempotency_key"],"project_id":document["project_id"],"plan_only":True,"execution_authorized":False,"approval_status":"pending","external_side_effects_performed":False,"parallel_layers":layers,"stages":[{"stage_id":sid,"role":stages[sid]["role"],"task":stages[sid]["task"],"input_refs":list(stages[sid]["input_refs"]),"output_artifact_refs":list(stages[sid]["output_artifact_refs"]),"depends_on":list(stages[sid]["depends_on"]),"required_scopes":list(stages[sid]["required_scopes"]),"retry_limit":document["budget"]["max_retries_per_stage"],"status":"planned","requires_human_review":True} for layer in layers for sid in layer]}
