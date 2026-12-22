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
    ["validate_contracts", false], ["verify_artifact_bytes", false],
    ["resolve_owner_approval", false], ["authenticate_authorized_actor", false],
    ["verify_target_access_and_scopes", false], ["execute_" + target.operation, true],
    ["verify_remote_state", false], ["emit_publication_receipt", false],
    ["append_audit_event", false]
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
    steps: actions.map(([action, side_effect], index) => ({
      step_id: String(index + 1).padStart(2, "0"),
      action, side_effect,
      requires_human_approval: action === "resolve_owner_approval"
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
