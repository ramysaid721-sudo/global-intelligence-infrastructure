/** GPP 1.0 project manifest and publication proposal validators. */
export const GPP_VERSION = "1.0";
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const sha256 = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const strictTimestamp = value => {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/.exec(value);
  if (!match) return false;
  const [, ys, mos, ds, hs, mis, ss, , , ohs, oms] = match;
  const y = Number(ys), mo = Number(mos), d = Number(ds);
  const h = Number(hs), mi = Number(mis), sec = Number(ss);
  const date = new Date(0);
  date.setUTCFullYear(y, mo - 1, d);
  date.setUTCHours(h, mi, sec, 0);
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== mo - 1 || date.getUTCDate() !== d) return false;
  if (h > 23 || mi > 59 || sec > 59) return false;
  if (ohs !== undefined && (Number(ohs) > 23 || Number(oms) > 59)) return false;
  return !Number.isNaN(Date.parse(value));
};
const safePath = value => nonempty(value) && !value.endsWith("/") && !value.includes("\\") &&
  /^(?!\/)(?!.*(?:^|\/)\.\.(?:\/|$))(?!.*(?:^|\/)\.(?:\/|$))(?!.*\/\/)[A-Za-z0-9._@+\/-]+$/.test(value);

export function validateProjectManifest(document) {
  const errors = [];
  if (!isObject(document)) return ["project manifest must be an object"];
  if (document.gpp_version !== GPP_VERSION) errors.push("gpp_version must equal 1.0");
  for (const field of ["project_id", "title", "description", "license", "created_by_node_id"]) {
    if (!nonempty(document[field])) errors.push(field + " must be a non-empty string");
  }
  if (!["public", "private", "unlisted"].includes(document.visibility)) errors.push("visibility must be public, private, or unlisted");
  if (!Array.isArray(document.artifacts) || document.artifacts.length === 0) {
    errors.push("artifacts must be a non-empty list");
  } else {
    const seen = new Set();
    document.artifacts.forEach((artifact, index) => {
      if (!isObject(artifact)) { errors.push("artifacts[" + index + "] must be an object"); return; }
      if (!safePath(artifact.path)) errors.push("artifacts[" + index + "].path must be a safe relative path without traversal");
      if (nonempty(artifact.path)) {
        if (seen.has(artifact.path)) errors.push("duplicate artifact path: " + artifact.path);
        seen.add(artifact.path);
      }
      if (!nonempty(artifact.media_type)) errors.push("artifacts[" + index + "].media_type must be a non-empty string");
      if (!sha256(artifact.sha256)) errors.push("artifacts[" + index + "].sha256 must be 64 lowercase hexadecimal characters");
      if (!Number.isSafeInteger(artifact.size_bytes) || artifact.size_bytes < 0) errors.push("artifacts[" + index + "].size_bytes must be a non-negative safe integer");
    });
  }
  if (!isObject(document.provenance)) errors.push("provenance must be an object");
  else {
    if (!nonempty(document.provenance.created_by_node_id)) errors.push("provenance.created_by_node_id must be a non-empty string");
    if (document.provenance.created_by_node_id !== document.created_by_node_id) errors.push("provenance.created_by_node_id must match created_by_node_id");
    for (const field of ["model_ids", "source_task_ids"]) {
      const value = document.provenance[field] ?? [];
      if (!Array.isArray(value) || !value.every(nonempty)) errors.push("provenance." + field + " must be a list of non-empty strings");
    }
  }
  if (!isObject(document.publication_policy)) errors.push("publication_policy must be an object");
  else {
    if (document.publication_policy.human_approval_required !== true) errors.push("publication_policy.human_approval_required must be true");
    if (typeof document.publication_policy.allow_public_release !== "boolean") errors.push("publication_policy.allow_public_release must be boolean");
    if (document.visibility === "public" && document.publication_policy.allow_public_release !== true) errors.push("public visibility requires publication_policy.allow_public_release=true");
  }
  const forbiddenManifestKeys = new Set(["credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"]);
  const containsSecretManifestKey = value => {
    if (Array.isArray(value)) return value.some(containsSecretManifestKey);
    if (!isObject(value)) return false;
    return Object.entries(value).some(([key, child]) => forbiddenManifestKeys.has(key.toLowerCase()) || containsSecretManifestKey(child));
  };
  if (containsSecretManifestKey(document)) errors.push("project manifests must not contain credentials or secret fields");
  return errors;
}

export function validatePublicationRequest(document) {
  const errors = [];
  if (!isObject(document)) return ["publication request must be an object"];
  if (document.gpp_version !== GPP_VERSION) errors.push("gpp_version must equal 1.0");
  for (const field of ["publication_id", "idempotency_key", "project_id", "requested_by_node_id"]) {
    if (!nonempty(document[field])) errors.push(field + " must be a non-empty string");
  }
  const target = document.target;
  if (!isObject(target)) errors.push("target must be an object");
  else {
    if (!["github", "gitlab", "huggingface", "generic"].includes(target.platform)) errors.push("target.platform must be github, gitlab, huggingface, or generic");
    if (!["create_repository", "create_branch", "commit_files", "open_pull_request", "create_release", "update_existing_project"].includes(target.operation)) errors.push("target.operation is not supported");
    if (!nonempty(target.namespace)) errors.push("target.namespace must be a non-empty string");
    if (!nonempty(target.repository_name)) errors.push("target.repository_name must be a non-empty string");
    const options = target.options ?? {};
    if (!isObject(options)) errors.push("target.options must be an object");
    else {
      const requiredOptions = {
        create_repository: [],
        create_branch: ["branch_name"],
        commit_files: ["branch_name", "commit_message"],
        open_pull_request: ["head_branch", "base_branch", "title"],
        create_release: ["tag_name", "release_title"],
        update_existing_project: ["branch_name", "commit_message"]
      }[target.operation] ?? [];
      for (const field of requiredOptions) if (!nonempty(options[field])) errors.push("target.options." + field + " must be a non-empty string");
    }
    if (!["public", "private", "unlisted"].includes(target.visibility)) errors.push("target.visibility must be public, private, or unlisted");
  }
  const approval = document.approval;
  if (!isObject(approval)) errors.push("approval must be an object");
  else {
    if (approval.status !== "pending") errors.push("approval.status must be pending in a publication proposal");
    if (approval.required !== true) errors.push("approval.required must be true");
  }
  if (document.execution_authorized !== false) errors.push("execution_authorized must be false in a publication proposal");
  const forbidden = new Set(["credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"]);
  const containsSecretKey = value => {
    if (Array.isArray(value)) return value.some(containsSecretKey);
    if (!isObject(value)) return false;
    return Object.entries(value).some(([key, child]) => forbidden.has(key.toLowerCase()) || containsSecretKey(child));
  };
  if (containsSecretKey(document)) errors.push("publication requests must not contain credentials or secret fields");
  return errors;
}

export function validatePublicationReceipt(document) {
  const errors = [];
  if (!isObject(document)) return ["publication receipt must be an object"];
  if (document.gpp_version !== GPP_VERSION) errors.push("gpp_version must equal 1.0");
  for (const field of ["publication_id", "idempotency_key", "actor_id", "completed_at"]) {
    if (!nonempty(document[field])) errors.push(field + " must be a non-empty string");
  }
  if (!["github", "gitlab", "huggingface", "generic"].includes(document.platform)) errors.push("platform must be github, gitlab, huggingface, or generic");
  if (!["create_repository", "create_branch", "commit_files", "open_pull_request", "create_release", "update_existing_project"].includes(document.operation)) errors.push("operation is not supported");
  if (!["succeeded", "failed", "partial"].includes(document.status)) errors.push("status must be succeeded, failed, or partial");
  if (nonempty(document.completed_at)) {
    if (!strictTimestamp(document.completed_at)) errors.push("completed_at must be a valid ISO-8601 timestamp with timezone");
  }
  if (document.status === "succeeded") {
    for (const field of ["repository_url", "revision_id", "approval_ref"]) if (!nonempty(document[field])) errors.push(field + " must be a non-empty string");
    if (nonempty(document.repository_url)) {
      try {
        const url = new URL(document.repository_url);
        if (!["http:", "https:"].includes(url.protocol) || !url.hostname) errors.push("repository_url must be an absolute HTTP(S) URL");
      } catch { errors.push("repository_url must be an absolute HTTP(S) URL"); }
    }
  }
  const artifacts = document.artifacts;
  if (!Array.isArray(artifacts)) errors.push("artifacts must be a list");
  else {
    const seen = new Set();
    artifacts.forEach((artifact, index) => {
      if (!isObject(artifact)) { errors.push("artifacts[" + index + "] must be an object"); return; }
      if (!safePath(artifact.path)) errors.push("artifacts[" + index + "].path must be a safe relative path");
      if (nonempty(artifact.path)) {
        if (seen.has(artifact.path)) errors.push("duplicate receipt artifact path: " + artifact.path);
        seen.add(artifact.path);
      }
      if (!sha256(artifact.sha256)) errors.push("artifacts[" + index + "].sha256 must be 64 lowercase hexadecimal characters");
    });
  }
  const forbidden = new Set(["credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"]);
  const containsSecretKey = value => {
    if (Array.isArray(value)) return value.some(containsSecretKey);
    if (!isObject(value)) return false;
    return Object.entries(value).some(([key, child]) => forbidden.has(key.toLowerCase()) || containsSecretKey(child));
  };
  if (containsSecretKey(document)) errors.push("publication receipts must not contain credentials or secret fields");
  return errors;
}

export function buildPublicationPlan(manifest, request) {
  const manifestErrors = validateProjectManifest(manifest);
  const requestErrors = validatePublicationRequest(request);
  if (manifestErrors.length || requestErrors.length) {
    throw new TypeError("invalid GPP input: " + [
      ...manifestErrors.map(error => "manifest: " + error),
      ...requestErrors.map(error => "request: " + error)
    ].join("; "));
  }
  if (request.project_id !== manifest.project_id) throw new TypeError("publication request project_id does not match the project manifest");
  const target = request.target;
  if (target.visibility !== manifest.visibility) throw new TypeError("target visibility must match the manifest visibility");
  if (target.visibility === "public" && manifest.publication_policy.allow_public_release !== true) {
    throw new TypeError("public publication is not allowed by the project manifest");
  }
  const actions = [
    ["validate_contracts", [], false, false], ["verify_artifact_bytes", ["01"], false, false],
    ["resolve_owner_approval", ["01"], false, true], ["authenticate_authorized_actor", ["01"], false, false],
    ["verify_target_access_and_scopes", ["04"], false, false], ["execute_" + target.operation, ["02", "03", "04", "05"], true, true],
    ["verify_remote_state", ["06"], false, false], ["emit_publication_receipt", ["07"], false, false],
    ["append_audit_event", ["08"], false, false]
  ];
  return {
    gpp_version: GPP_VERSION,
    plan_id: "urn:gii:gpp:plan:" + request.publication_id,
    publication_id: request.publication_id,
    idempotency_key: request.idempotency_key,
    project_id: manifest.project_id,
    platform: target.platform,
    operation: target.operation,
    namespace: target.namespace,
    repository_name: target.repository_name,
    options: target.options ?? {},
    visibility: target.visibility,
    artifact_count: manifest.artifacts.length,
    steps: actions.map(([action, depends_on, side_effect, requires_human_approval], index) => ({
      step_id: String(index + 1).padStart(2, "0"),
      action, depends_on, side_effect, requires_human_approval
    })),
    approval_required: true,
    approval_status: "pending",
    execution_authorized: false,
    plan_only: true,
    external_side_effects_performed: false
  };
}

export function assembleProjectManifest(metadata, artifacts) {
  if (!isObject(metadata)) throw new TypeError("project metadata must be an object");
  if (!Array.isArray(artifacts) || artifacts.length === 0) throw new TypeError("artifacts must be a non-empty list");
  const createdBy = metadata.created_by_node_id;
  const provenance = metadata.provenance ?? {
    created_by_node_id: createdBy,
    model_ids: [],
    source_task_ids: []
  };
  const manifest = {
    gpp_version: GPP_VERSION,
    project_id: metadata.project_id,
    title: metadata.title,
    description: metadata.description,
    license: metadata.license,
    visibility: metadata.visibility,
    created_by_node_id: createdBy,
    artifacts,
    provenance,
    publication_policy: metadata.publication_policy
  };
  const errors = validateProjectManifest(manifest);
  if (errors.length) throw new TypeError("invalid project metadata or artifact records: " + errors.join("; "));
  return manifest;
}

export function validatePublicationPlan(document) {
  const errors = [];
  if (!isObject(document)) return ["publication plan must be an object"];
  if (document.gpp_version !== GPP_VERSION) errors.push("gpp_version must equal 1.0");
  for (const field of ["plan_id", "publication_id", "idempotency_key", "project_id", "repository_name", "namespace"]) {
    if (!nonempty(document[field])) errors.push(field + " must be a non-empty string");
  }
  if (!["github", "gitlab", "huggingface", "generic"].includes(document.platform)) errors.push("platform is not supported");
  if (!["create_repository", "create_branch", "commit_files", "open_pull_request", "create_release", "update_existing_project"].includes(document.operation)) errors.push("operation is not supported");
  if (!["public", "private", "unlisted"].includes(document.visibility)) errors.push("visibility is not supported");
  if (!Number.isSafeInteger(document.artifact_count) || document.artifact_count < 1) errors.push("artifact_count must be a positive safe integer");
  if (!isObject(document.options)) errors.push("options must be an object");
  if (document.approval_required !== true) errors.push("approval_required must be true");
  if (document.approval_status !== "pending") errors.push("approval_status must be pending");
  if (document.execution_authorized !== false) errors.push("execution_authorized must be false");
  if (document.plan_only !== true) errors.push("plan_only must be true");
  if (document.external_side_effects_performed !== false) errors.push("external_side_effects_performed must be false");
  if (!Array.isArray(document.steps) || document.steps.length === 0) errors.push("steps must be a non-empty list");
  else {
    const ids = new Set();
    const sideEffects = [];
    const dependencyMap = new Map();
    const actionsById = new Map();
    let approvalGates = 0;
    document.steps.forEach((step, index) => {
      if (!isObject(step)) { errors.push("steps[" + index + "] must be an object"); return; }
      if (typeof step.step_id !== "string" || !/^\\d{2}$/.test(step.step_id)) errors.push("steps[" + index + "].step_id must be a two-digit string");
      else if (ids.has(step.step_id)) errors.push("duplicate step_id: " + step.step_id);
      else ids.add(step.step_id);
      if (!nonempty(step.action)) errors.push("steps[" + index + "].action must be a non-empty string");
      if (typeof step.step_id === "string") actionsById.set(step.step_id, step.action);
      if (!Array.isArray(step.depends_on) || step.depends_on.some(dep => typeof dep !== "string")) errors.push("steps[" + index + "].depends_on must be a list of step ID strings");
      else if (typeof step.step_id === "string") {
        dependencyMap.set(step.step_id, step.depends_on);
        if (new Set(step.depends_on).size !== step.depends_on.length) errors.push("step dependencies must be unique");
        if (step.depends_on.includes(step.step_id)) errors.push("a step cannot depend on itself");
      }
      if (typeof step.side_effect !== "boolean") errors.push("steps[" + index + "].side_effect must be boolean");
      else if (step.side_effect) {
        sideEffects.push(step.action);
        if (step.requires_human_approval !== true) errors.push("side-effect step must require human approval");
      }
      if (typeof step.requires_human_approval !== "boolean") errors.push("steps[" + index + "].requires_human_approval must be boolean");
      if (step.action === "resolve_owner_approval") {
        approvalGates++;
        if (step.requires_human_approval !== true) errors.push("resolve_owner_approval step must require human approval");
      }
    });
    if (sideEffects.length !== 1 || sideEffects[0] !== "execute_" + document.operation) errors.push("exactly one side-effect step must match the requested operation");
    if (approvalGates !== 1) errors.push("plan must contain exactly one resolve_owner_approval gate");
    const knownIds = new Set(actionsById.keys());
    for (const [stepId, dependencies] of dependencyMap) {
      for (const dependency of dependencies) if (!knownIds.has(dependency)) errors.push("step " + stepId + " depends on unknown step " + dependency);
    }
    const visiting = new Set();
    const visited = new Set();
    const visit = stepId => {
      if (visiting.has(stepId)) { errors.push("step dependency graph must be acyclic"); return; }
      if (visited.has(stepId)) return;
      visiting.add(stepId);
      for (const dependency of dependencyMap.get(stepId) ?? []) if (dependencyMap.has(dependency)) visit(dependency);
      visiting.delete(stepId);
      visited.add(stepId);
    };
    for (const stepId of dependencyMap.keys()) visit(stepId);
    const findIds = action => [...actionsById.entries()].filter(([, value]) => value === action).map(([key]) => key);
    const executeIds = findIds("execute_" + document.operation);
    const requiredIds = ["verify_artifact_bytes", "resolve_owner_approval", "authenticate_authorized_actor", "verify_target_access_and_scopes"].map(action => findIds(action));
    if (executeIds.length === 1 && requiredIds.some(group => group.length !== 1 || !(dependencyMap.get(executeIds[0]) ?? []).includes(group[0]))) {
      errors.push("publication side-effect step must depend on artifact verification, approval, authentication, and target-scope checks");
    }
  }
  const forbidden = new Set(["credentials", "access_token", "token", "api_key", "secret", "password", "private_key", "authorization"]);
  const containsSecretKey = value => {
    if (Array.isArray(value)) return value.some(containsSecretKey);
    if (!isObject(value)) return false;
    return Object.entries(value).some(([key, child]) => forbidden.has(key.toLowerCase()) || containsSecretKey(child));
  };
  if (containsSecretKey(document)) errors.push("publication plans must not contain credentials or secret fields");
  return errors;
}
