/** GIC 1.0 structural validators and a read-only reference node. */
export const GIC_VERSION = "1.0";
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const stringList = value => Array.isArray(value) && value.every(nonempty);
const timestamp = value => nonempty(value) && /^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?(?:Z|[+-]\\d{2}:\\d{2})$/.test(value) && !Number.isNaN(Date.parse(value));

export function validateNodeManifest(d) {
  const e = [];
  if (!isObject(d)) return ["manifest must be an object"];
  if (d.gic_version !== GIC_VERSION) e.push("gic_version must equal 1.0");
  for (const k of ["node_id", "name", "version"]) if (!nonempty(d[k])) e.push(`${k} must be a non-empty string`);
  if (!isObject(d.implementation)) e.push("implementation must be an object");
  else if (!nonempty(d.implementation.language)) e.push("implementation.language must be a non-empty string");
  if (!Array.isArray(d.capabilities) || d.capabilities.length === 0) e.push("capabilities must be a non-empty list");
  else {
    const seen = new Set();
    d.capabilities.forEach((c, i) => {
      if (!isObject(c)) { e.push(`capabilities[${i}] must be an object`); return; }
      for (const k of ["id", "version", "description"]) if (!nonempty(c[k])) e.push(`capabilities[${i}].${k} must be a non-empty string`);
      if (nonempty(c.id)) { if (seen.has(c.id)) e.push(`duplicate capability id: ${c.id}`); seen.add(c.id); }
      if (c.scopes !== undefined && !stringList(c.scopes)) e.push(`capabilities[${i}].scopes must be a list of non-empty strings`);
    });
  }
  if (!Array.isArray(d.protocols) || d.protocols.length === 0) e.push("protocols must be a non-empty list");
  else d.protocols.forEach((p, i) => {
    if (!isObject(p)) e.push(`protocols[${i}] must be an object`);
    else for (const k of ["id", "version"]) if (!nonempty(p[k])) e.push(`protocols[${i}].${k} must be a non-empty string`);
  });
  if (!["A0", "A1", "A2", "A3", "A4", "A5"].includes(d.autonomy_level)) e.push("autonomy_level must be one of A0 through A5");
  if (!isObject(d.privacy)) e.push("privacy must be an object");
  else if (typeof d.privacy.private_memory_shared_by_default !== "boolean") e.push("privacy.private_memory_shared_by_default must be boolean");
  return e;
}

export function validateTaskEnvelope(d) {
  const e = [];
  if (!isObject(d)) return ["task envelope must be an object"];
  if (d.gic_version !== GIC_VERSION) e.push("gic_version must equal 1.0");
  for (const k of ["task_id", "idempotency_key"]) if (!nonempty(d[k])) e.push(`${k} must be a non-empty string`);
  if (!timestamp(d.created_at)) e.push("created_at must be an ISO-8601 timestamp with timezone");
  if (!isObject(d.issuer) || !nonempty(d.issuer.node_id)) e.push("issuer.node_id must be a non-empty string");
  if (!isObject(d.target) || !nonempty(d.target.capability_id)) e.push("target.capability_id must be a non-empty string");
  else if (d.target.node_id !== undefined && !nonempty(d.target.node_id)) e.push("target.node_id must be a non-empty string");
  if (!isObject(d.input)) e.push("input must be an object");
  const c = d.constraints === undefined ? {} : d.constraints;
  if (!isObject(c)) e.push("constraints must be an object");
  else {
    if (c.required_scopes !== undefined && !stringList(c.required_scopes)) e.push("constraints.required_scopes must be a list of non-empty strings");
    if (c.timeout_seconds !== undefined && (typeof c.timeout_seconds !== "number" || !Number.isFinite(c.timeout_seconds) || c.timeout_seconds <= 0)) e.push("constraints.timeout_seconds must be a positive number");
  }
  const consent = d.consent === undefined ? {} : d.consent;
  if (!isObject(consent)) e.push("consent must be an object");
  else if (consent.grant_ref !== undefined && !nonempty(consent.grant_ref)) e.push("consent.grant_ref must be a non-empty string");
  return e;
}

export function validateTaskResult(d) {
  const e = [];
  if (!isObject(d)) return ["task result must be an object"];
  if (d.gic_version !== GIC_VERSION) e.push("gic_version must equal 1.0");
  for (const k of ["task_id", "worker_node_id"]) if (!nonempty(d[k])) e.push(`${k} must be a non-empty string`);
  if (!["succeeded", "failed", "rejected", "cancelled"].includes(d.status)) e.push("status must be succeeded, failed, rejected, or cancelled");
  if (!timestamp(d.completed_at)) e.push("completed_at must be an ISO-8601 timestamp with timezone");
  if (d.output !== undefined && !isObject(d.output)) e.push("output must be an object when present");
  if (d.evidence !== undefined && !Array.isArray(d.evidence)) e.push("evidence must be a list");
  else (d.evidence ?? []).forEach((r, i) => {
    if (!isObject(r)) e.push(`evidence[${i}] must be an object`);
    else for (const k of ["claim", "source", "method"]) if (!nonempty(r[k])) e.push(`evidence[${i}].${k} must be a non-empty string`);
  });
  const p = d.provenance === undefined ? {} : d.provenance;
  if (!isObject(p)) e.push("provenance must be an object");
  else for (const k of ["tools", "model_ids"]) if (p[k] !== undefined && !stringList(p[k])) e.push(`provenance.${k} must be a list of non-empty strings`);
  return e;
}

/** Discovery and health only: this reference node never executes task envelopes. */
export function createReferenceNode(manifest) {
  const errors = validateNodeManifest(manifest);
  if (errors.length) throw new TypeError(errors.join("; "));
  return Object.freeze({
    handle(request) {
      if (!isObject(request) || typeof request.method !== "string") return { id: request?.id ?? null, error: { code: "INVALID_REQUEST", message: "A JSON object with a method is required" } };
      if (request.method === "gii.node.discover") return { id: request.id ?? null, result: { gic_version: GIC_VERSION, manifest } };
      if (request.method === "gii.node.health") return { id: request.id ?? null, result: { status: "ready", mode: "read-only-discovery" } };
      return { id: request.id ?? null, error: { code: "METHOD_NOT_SUPPORTED", message: "This reference node exposes discovery and health only" } };
    }
  });
}
