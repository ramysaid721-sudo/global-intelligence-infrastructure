/** Deterministic, plan-only UPBE 0.1 -> GIC 1.0 projection. */
import { createHash } from "node:crypto";
import { buildWorkflowPlan, validateBuildWorkflow, canonicalPlanJson } from "./upbe.mjs";
import { validateTaskEnvelope } from "./gic.mjs";

export const PROJECTION_VERSION = "0.1";
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const contextFields = new Set([
  "projection_version", "issued_at", "issuer_node_id", "workflow_ref",
  "targets", "data_class", "consent_grant_ref", "timeout_seconds",
]);
const targetFields = new Set(["stage_id", "capability_id", "node_id", "capability_version"]);

function digest(domain, ...parts) {
  return createHash("sha256")
    .update(canonicalPlanJson([domain, ...parts]), "utf8")
    .digest("hex");
}

export function validateProjectionContext(context, workflow) {
  const errors = [];
  if (!isObject(context)) return ["projection context must be an object"];
  for (const key of Object.keys(context).filter(key => !contextFields.has(key)).sort()) {
    errors.push("projection context contains unsupported field " + key);
  }
  if (context.projection_version !== PROJECTION_VERSION) {
    errors.push("projection_version must equal " + PROJECTION_VERSION);
  }
  for (const field of ["issued_at", "issuer_node_id", "workflow_ref", "data_class"]) {
    if (!nonempty(context[field])) errors.push(field + " must be a non-empty string");
  }
  if (nonempty(context.issued_at)) {
    const probe = {
      gic_version: "1.0", task_id: "probe", idempotency_key: "probe",
      created_at: context.issued_at, issuer: { node_id: "probe" },
      target: { capability_id: "probe" }, input: {},
    };
    for (const error of validateTaskEnvelope(probe)) {
      if (error.includes("created_at")) errors.push("issued_at: " + error);
    }
  }
  if (nonempty(context.workflow_ref)) {
    if (/[\u0000-\u0020\u007f]/u.test(context.workflow_ref)) {
      errors.push("workflow_ref must not contain whitespace or control characters");
    }
    if (/%(?![0-9a-fA-F]{2})/.test(context.workflow_ref)) {
      errors.push("workflow_ref contains an invalid percent escape");
    }
    try {
      const scheme = /^([a-zA-Z][a-zA-Z0-9+.-]*):/.exec(context.workflow_ref)?.[1]?.toLowerCase();
      if (scheme === "http" || scheme === "https") {
        const remainder = context.workflow_ref.slice(context.workflow_ref.indexOf(":") + 1);
        const authority = remainder.startsWith("//") ? remainder.slice(2).split(/[/?#]/, 1)[0] : "";
        if (!authority) throw new TypeError("HTTP(S) URI references require an authority host");
      }
      if (scheme) new URL(context.workflow_ref);
      else new URL(context.workflow_ref, "https://gii.invalid/");
    } catch {
      errors.push("workflow_ref must be a valid URI-reference");
    }
  }
  if (Object.hasOwn(context, "consent_grant_ref") && !nonempty(context.consent_grant_ref)) {
    errors.push("consent_grant_ref must be a non-empty string when present");
  }
  if (Object.hasOwn(context, "timeout_seconds") && (
    !Number.isSafeInteger(context.timeout_seconds)
    || context.timeout_seconds <= 0
  )) errors.push("timeout_seconds must be a positive safe integer");

  if (!isObject(workflow) || !Array.isArray(workflow.stages)) {
    errors.push("workflow must contain a stages list");
    return errors;
  }
  if (!Array.isArray(context.targets) || context.targets.length === 0) {
    errors.push("targets must be a non-empty list");
    return errors;
  }
  const stageIds = workflow.stages
    .filter(stage => isObject(stage) && nonempty(stage.stage_id))
    .map(stage => stage.stage_id);
  const seen = new Set();
  context.targets.forEach((target, index) => {
    const path = "targets[" + index + "]";
    if (!isObject(target)) {
      errors.push(path + " must be an object");
      return;
    }
    for (const key of Object.keys(target).filter(key => !targetFields.has(key)).sort()) {
      errors.push(path + " contains unsupported field " + key);
    }
    if (!nonempty(target.stage_id)) errors.push(path + ".stage_id must be a non-empty string");
    else {
      if (seen.has(target.stage_id)) errors.push("duplicate target mapping for stage " + target.stage_id);
      else {
        seen.add(target.stage_id);
        if (!stageIds.includes(target.stage_id)) errors.push("target mapping references unknown stage " + target.stage_id);
      }
    }
    if (!nonempty(target.capability_id)) errors.push(path + ".capability_id must be a non-empty string");
    for (const field of ["node_id", "capability_version"]) {
      if (Object.hasOwn(target, field) && !nonempty(target[field])) {
        errors.push(path + "." + field + " must be a non-empty string when present");
      }
    }
  });
  for (const stageId of stageIds) {
    if (!seen.has(stageId)) errors.push("missing target mapping for stage " + stageId);
  }
  return errors;
}

export function projectWorkflowToGic(workflow, context) {
  const workflowErrors = validateBuildWorkflow(workflow);
  if (workflowErrors.length) throw new TypeError("invalid UPBE workflow: " + workflowErrors.join("; "));
  const contextErrors = validateProjectionContext(context, workflow);
  if (contextErrors.length) throw new TypeError("invalid projection context: " + contextErrors.join("; "));

  const plan = buildWorkflowPlan(workflow);
  const targets = new Map(context.targets.map(target => [target.stage_id, target]));
  const tasks = plan.stages.map(stage => {
    const target = targets.get(stage.stage_id);
    const taskId = "urn:gii:task:upbe-gic:0.1:" + digest(
      "gii.upbe-gic.task-id.v0.1", workflow.build_id,
      stage.stage_id, workflow.idempotency_key,
    );
    const idempotencyKey = "gii-upbe-gic-v0.1-" + digest(
      "gii.upbe-gic.idempotency.v0.1", workflow.build_id,
      stage.stage_id, workflow.idempotency_key,
    );
    const stageRef = "urn:gii:upbe-stage-ref:0.1:" + digest(
      "gii.upbe-gic.stage-ref.v0.1", context.workflow_ref, stage.stage_id,
    );
    const envelope = {
      gic_version: "1.0",
      task_id: taskId,
      idempotency_key: idempotencyKey,
      created_at: context.issued_at,
      issuer: { node_id: context.issuer_node_id },
      target: {
        capability_id: target.capability_id,
        ...(Object.hasOwn(target, "node_id") ? { node_id: target.node_id } : {}),
        ...(Object.hasOwn(target, "capability_version") ? { capability_version: target.capability_version } : {}),
      },
      input: {
        workflow_ref: context.workflow_ref,
        stage_ref: stageRef,
        input_refs: [...stage.input_refs],
        output_artifact_refs: [...stage.output_artifact_refs],
      },
      constraints: {
        required_scopes: [...stage.required_scopes],
        data_class: context.data_class,
        ...(Object.hasOwn(context, "timeout_seconds") ? { timeout_seconds: context.timeout_seconds } : {}),
      },
      ...(Object.hasOwn(context, "consent_grant_ref")
        ? { consent: { grant_ref: context.consent_grant_ref } } : {}),
    };
    const gicErrors = validateTaskEnvelope(envelope);
    if (gicErrors.length) {
      throw new TypeError("projected GIC envelope for " + stage.stage_id + " is invalid: " + gicErrors.join("; "));
    }
    return envelope;
  });
  const projection = {
    projection_version: PROJECTION_VERSION,
    build_id: workflow.build_id,
    workflow_ref: context.workflow_ref,
    tasks,
    parallel_layers: plan.parallel_layers.map(layer => [...layer]),
    plan_only: true,
    execution_authorized: false,
    approval_status: "pending",
    consent_status: "unverified",
    external_side_effects_performed: false,
  };
  projection.projection_digest = createHash("sha256")
    .update(canonicalPlanJson(projection), "utf8")
    .digest("hex");
  return projection;
}
