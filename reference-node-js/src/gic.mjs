/** GIC 1.0 structural validators and a read-only reference node. */
export const GIC_VERSION = "1.0";
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const stringList = value => Array.isArray(value) && value.every(nonempty);
const timestamp = value => {
  if (!nonempty(value)) return false;
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/.exec(value);
  if (!match) return false;
  const [, ys, mos, ds, hs, mis, ss, , , ohs, oms] = match;
  const y = Number(ys), mo = Number(mos), d = Number(ds);
  const h = Number(hs), mi = Number(mis), s = Number(ss);
  const date = new Date(0);
  date.setUTCFullYear(y, mo - 1, d);
  date.setUTCHours(0, 0, 0, 0);
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== mo - 1 || date.getUTCDate() !== d) return false;
  if (h > 23 || mi > 59 || s > 59) return false;
  if (ohs !== undefined && (Number(ohs) > 23 || Number(oms) > 59)) return false;
  return !Number.isNaN(Date.parse(value));
};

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
  else {
    if (typeof d.privacy.private_memory_shared_by_default !== "boolean") e.push("privacy.private_memory_shared_by_default must be boolean");
    if (d.privacy.data_classes !== undefined && !stringList(d.privacy.data_classes)) e.push("privacy.data_classes must be a list of non-empty strings");
  }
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
export function createReferenceNode(manifest, options = {}) {
  const errors = validateNodeManifest(manifest);
  if (errors.length) throw new TypeError(errors.join("; "));
  if (!isObject(options)) throw new TypeError("options must be an object");
  const registry = options.registry;
  const manifestSnapshot = structuredClone(manifest);
  return Object.freeze({
    handle(request) {
      if (!isObject(request) || typeof request.method !== "string") return { id: request?.id ?? null, error: { code: "INVALID_REQUEST", message: "A JSON object with a method is required" } };
      if (request.method === "gii.node.discover") return { id: request.id ?? null, result: { gic_version: GIC_VERSION, manifest: structuredClone(manifestSnapshot) } };
      if (request.method === "gii.node.health") return { id: request.id ?? null, result: { status: "ready", mode: "read-only-discovery" } };
      if (request.method === "gii.registry.search" && registry && typeof registry.search === "function") return { id: request.id ?? null, result: { entries: registry.search(request.params ?? {}) } };
      return { id: request.id ?? null, error: { code: "METHOD_NOT_SUPPORTED", message: "This reference node exposes read-only health, node discovery, and optional registry search" } };
    }
  });
}

import { createHash } from "node:crypto";

const registryStatuses = new Set(["active", "withdrawn"]);

/** Validate a registry pointer. This does not authenticate its publisher. */
export function validateRegistryEntry(d) {
  const e = [];
  if (!isObject(d)) return ["registry entry must be an object"];
  if (d.gic_version !== GIC_VERSION) e.push("gic_version must equal 1.0");
  for (const k of ["registry_entry_id", "node_id", "manifest_uri"]) if (!nonempty(d[k])) e.push(`${k} must be a non-empty string`);
  if (nonempty(d.manifest_uri)) {
    try { const u = new URL(d.manifest_uri); if (!["https:", "http:"].includes(u.protocol)) e.push("manifest_uri must use HTTP(S)"); }
    catch { e.push("manifest_uri must be a valid absolute URI"); }
  }
  if (typeof d.manifest_digest !== "string" || !/^[a-f0-9]{64}$/.test(d.manifest_digest)) e.push("manifest_digest must be 64 lowercase hexadecimal characters");
  for (const k of ["published_at", "expires_at"]) if (!timestamp(d[k])) e.push(`${k} must be an ISO-8601 timestamp with timezone`);
  if (!registryStatuses.has(d.status)) e.push("status must be active or withdrawn");
  if (timestamp(d.published_at) && timestamp(d.expires_at) && Date.parse(d.expires_at) <= Date.parse(d.published_at)) e.push("expires_at must be later than published_at");
  return e;
}

/**
 * Process-local discovery registry for tests and local prototypes.
 * manifestBytes must be the exact UTF-8 JSON bytes whose digest is in the entry; the registry parses those same bytes.
 * This registry is neither authenticated nor persistent nor distributed.
 */
export function createLocalRegistry() {
  const records = new Map();
  return Object.freeze({
    register(entry, manifestBytes, now = Date.now()) {
      const errors = validateRegistryEntry(entry);
      if (errors.length) return { ok: false, errors };
      if (entry.status !== "active") return { ok: false, errors: ["only active entries can be registered"] };
      if (Date.parse(entry.published_at) > now) return { ok: false, errors: ["registry entry is not yet published"] };
      if (Date.parse(entry.expires_at) <= now) return { ok: false, errors: ["registry entry is expired"] };
      if (typeof manifestBytes !== "string" && !Buffer.isBuffer(manifestBytes)) return { ok: false, errors: ["manifestBytes must be UTF-8 text or Buffer"] };
      const raw = Buffer.isBuffer(manifestBytes) ? Buffer.from(manifestBytes) : Buffer.from(manifestBytes, "utf8");
      const actual = createHash("sha256").update(raw).digest("hex");
      if (actual !== entry.manifest_digest) return { ok: false, errors: ["manifest digest mismatch"] };
      let manifest;
      try { manifest = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(raw)); }
      catch { return { ok: false, errors: ["manifest bytes are not valid UTF-8 JSON"] }; }
      if (!isObject(manifest) || validateNodeManifest(manifest).length) return { ok: false, errors: ["manifest is structurally invalid"] };
      if (manifest.node_id !== entry.node_id) return { ok: false, errors: ["registry node_id does not match manifest node_id"] };
      const key = entry.registry_entry_id;
      if (records.has(key)) return { ok: false, errors: ["registry_entry_id already exists"] };
      records.set(key, { entry: structuredClone(entry), manifest });
      return { ok: true, registry_entry_id: key };
    },
    withdraw(registryEntryId) {
      const record = records.get(registryEntryId);
      if (!record) return { ok: false, error: "not found" };
      record.entry.status = "withdrawn";
      return { ok: true };
    },
    search(query = {}, now = Date.now()) {
      if (!isObject(query)) return [];
      const matches = [];
      for (const { entry, manifest } of records.values()) {
        if (entry.status !== "active" || Date.parse(entry.expires_at) <= now) continue;
        if (query.node_id && entry.node_id !== query.node_id) continue;
        if (query.capability_id && !manifest.capabilities.some(c => c.id === query.capability_id && (!query.capability_version || c.version === query.capability_version))) continue;
        if (query.protocol_id && !manifest.protocols.some(p => p.id === query.protocol_id && (!query.protocol_version || p.version === query.protocol_version))) continue;
        matches.push({ entry: structuredClone(entry), manifest: structuredClone(manifest), trust_level: "self-declared; digest-checked; publisher-unauthenticated" });
      }
      return matches;
    }
  });
}


/**
 * Build a plan-only planner over a registry-like object exposing search().
 * It never creates grants, dispatches tasks, or treats registry claims as trusted.
 */
export function createSafePlanner(registry) {
  if (!registry || typeof registry.search !== "function") {
    throw new TypeError("registry.search(query, now) is required");
  }
  return Object.freeze({
    plan(request, now = Date.now()) {
      if (!isObject(request)) return { status: "invalid", errors: ["plan request must be an object"] };
      const errors = [];
      for (const field of ["plan_id", "task_id", "idempotency_key", "goal", "capability_id"]) {
        if (!nonempty(request[field])) errors.push(field + " must be a non-empty string");
      }
      const scopes = request.required_scopes === undefined ? [] : request.required_scopes;
      if (!stringList(scopes)) errors.push("required_scopes must be a list of non-empty strings");
      if (request.timeout_seconds !== undefined &&
          (typeof request.timeout_seconds !== "number" || !Number.isFinite(request.timeout_seconds) || request.timeout_seconds <= 0)) {
        errors.push("timeout_seconds must be a positive finite number");
      }
      if (request.data_class !== undefined && !nonempty(request.data_class)) {
        errors.push("data_class must be a non-empty string when present");
      }
      if (request.input_ref !== undefined && !nonempty(request.input_ref)) {
        errors.push("input_ref must be a non-empty string when present");
      }
      if (errors.length) return { status: "invalid", errors };

      const found = registry.search({
        capability_id: request.capability_id,
        capability_version: request.capability_version,
        protocol_id: request.protocol_id,
        protocol_version: request.protocol_version
      }, now);
      const candidates = found.filter(({ manifest }) => {
        const capability = manifest.capabilities.find(c =>
          c.id === request.capability_id &&
          (!request.capability_version || c.version === request.capability_version));
        if (!capability) return false;
        const declaredScopes = capability.scopes ?? [];
        if (!scopes.every(scope => declaredScopes.includes(scope))) return false;
        if (request.data_class &&
            !(Array.isArray(manifest.privacy?.data_classes) ? manifest.privacy.data_classes : []).includes(request.data_class)) return false;
        return true;
      }).sort((a, b) => a.entry.node_id.localeCompare(b.entry.node_id));

      if (!candidates.length) {
        return { status: "no_candidate", plan_id: request.plan_id, task_id: request.task_id,
          reason: "No active, unexpired registry candidate satisfies capability, protocol, scopes, and data-class constraints." };
      }

      const selected = candidates[0];
      const capability = selected.manifest.capabilities.find(c => c.id === request.capability_id &&
        (!request.capability_version || c.version === request.capability_version));
      const protocol = selected.manifest.protocols.find(p =>
        (!request.protocol_id || p.id === request.protocol_id) &&
        (!request.protocol_version || p.version === request.protocol_version));
      return {
        status: "proposed",
        plan_id: request.plan_id,
        task_id: request.task_id,
        idempotency_key: request.idempotency_key,
        created_at: new Date(now).toISOString(),
        execution_authorized: false,
        consent_status: "unverified",
        approval_required: true,
        steps: [{
          step_id: request.plan_id + ":step:1",
          task_id: request.task_id,
          target: { node_id: selected.entry.node_id, capability_id: capability.id, capability_version: capability.version },
          protocol: protocol ? { id: protocol.id, version: protocol.version } : null,
          dependencies: [],
          input_ref: request.input_ref ?? null,
          required_scopes: [...scopes],
          data_class: request.data_class ?? null,
          timeout_seconds: request.timeout_seconds ?? null,
          consent_grant_ref: null,
          expected_evidence: [],
          rationale: "Selected by declared compatibility only; node identity and capability claims remain unverified."
        }],
        alternatives: candidates.slice(1).map(x => ({
          node_id: x.entry.node_id,
          registry_entry_id: x.entry.registry_entry_id,
          trust_level: x.trust_level
        }))
      };
    }
  });
}
