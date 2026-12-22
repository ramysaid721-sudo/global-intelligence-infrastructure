/** GPP 1.0 project manifest and publication proposal validators. */
export const GPP_VERSION = "1.0";
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const sha256 = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const safePath = value => nonempty(value) &&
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
    if (!nonempty(target.repository_name)) errors.push("target.repository_name must be a non-empty string");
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
