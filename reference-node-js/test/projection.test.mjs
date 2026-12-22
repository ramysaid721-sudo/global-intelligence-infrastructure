import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { projectWorkflowToGic, validateProjectionContext } from "../src/projection.mjs";
import { validateTaskEnvelope } from "../src/gic.mjs";

const read = name => JSON.parse(readFileSync(
  new URL("../../examples/" + name, import.meta.url), "utf8"
));
const workflow = read("upbe-build-workflow-0.1.json");
const context = read("upbe-gic-projection-0.1.json");
const golden = read("upbe-gic-projection-0.1.golden.json");

test("shared projection example creates one valid GIC envelope per stage", () => {
  const result = projectWorkflowToGic(workflow, context);
  assert.deepEqual(result, golden);
  assert.equal(result.tasks.length, workflow.stages.length);
  assert.ok(result.tasks.every(task => task.gic_version === "1.0"));
  assert.deepEqual(result.parallel_layers[0], ["architecture", "research"]);
  assert.ok(result.tasks.every(task => validateTaskEnvelope(task).length === 0));
});

test("projection is strictly plan-only", () => {
  const result = projectWorkflowToGic(workflow, context);
  assert.equal(result.plan_only, true);
  assert.equal(result.execution_authorized, false);
  assert.equal(result.approval_status, "pending");
  assert.equal(result.consent_status, "unverified");
  assert.equal(result.external_side_effects_performed, false);
});

test("only references are projected, never task descriptions or criteria", () => {
  const result = projectWorkflowToGic(workflow, context);
  for (const task of result.tasks) {
    assert.equal(Object.hasOwn(task.input, "task"), false);
    assert.equal(Object.hasOwn(task.input, "acceptance_criteria"), false);
    assert.ok(Array.isArray(task.input.input_refs));
  }
});

test("explicit target restrictions and opaque consent reference are preserved", () => {
  const ctx = structuredClone(context);
  ctx.targets[0].node_id = "urn:gii:node:worker-a";
  ctx.targets[0].capability_version = "2.1";
  ctx.consent_grant_ref = "opaque:grant:123";
  const result = projectWorkflowToGic(workflow, ctx);
  const task = result.tasks.find(item => item.target.node_id === "urn:gii:node:worker-a");
  assert.equal(task.target.capability_version, "2.1");
  assert.equal(task.consent.grant_ref, "opaque:grant:123");
  assert.equal(result.consent_status, "unverified");
});

test("missing, duplicate, and unknown mappings are rejected", () => {
  let ctx = structuredClone(context);
  ctx.targets.pop();
  assert.ok(validateProjectionContext(ctx, workflow).some(e => e.includes("missing target")));
  ctx = structuredClone(context);
  ctx.targets.push(structuredClone(ctx.targets[0]));
  assert.ok(validateProjectionContext(ctx, workflow).some(e => e.includes("duplicate target")));
  ctx = structuredClone(context);
  ctx.targets[0].stage_id = "not-a-stage";
  assert.ok(validateProjectionContext(ctx, workflow).some(e => e.includes("unknown stage")));
});

test("timezone-naive timestamps and invalid timeout are rejected", () => {
  let ctx = structuredClone(context);
  ctx.issued_at = "2026-12-22T12:00:00";
  assert.ok(validateProjectionContext(ctx, workflow).length > 0);
  ctx = structuredClone(context);
  ctx.timeout_seconds = 0;
  assert.ok(validateProjectionContext(ctx, workflow).length > 0);
  ctx.timeout_seconds = 1.5;
  assert.ok(validateProjectionContext(ctx, workflow).length > 0);
});

test("identifiers and projection digest are deterministic", () => {
  const a = projectWorkflowToGic(workflow, context);
  const b = projectWorkflowToGic(structuredClone(workflow), structuredClone(context));
  assert.deepEqual(a, b);
  assert.match(a.projection_digest, /^[0-9a-f]{64}$/);
  assert.equal(new Set(a.tasks.map(t => t.task_id)).size, a.tasks.length);
  assert.equal(new Set(a.tasks.map(t => t.idempotency_key)).size, a.tasks.length);
  const golden = read("upbe-gic-projection-0.1.golden.json");
  assert.deepEqual(a, golden);
  const expected = readFileSync(new URL("../../examples/upbe-gic-projection-0.1.sha256", import.meta.url), "utf8").trim();
  assert.equal(a.projection_digest, expected);
});

test("target capability is mandatory and never inferred from role", () => {
  const ctx = structuredClone(context);
  ctx.targets[0].capability_id = "";
  assert.ok(validateProjectionContext(ctx, workflow).length > 0);
});

test("malformed workflow URI percent escapes are rejected", () => {
  const ctx = structuredClone(context);
  ctx.workflow_ref = "https://example.invalid/bad%ZZ";
  assert.ok(validateProjectionContext(ctx, workflow).some(e => e.includes("percent escape")));
  for (const invalid of ["https://", "https:/missing-authority/path"]) {
    ctx = structuredClone(context);
    ctx.workflow_ref = invalid;
    assert.ok(validateProjectionContext(ctx, workflow).some(e => e.includes("valid URI-reference")));
  }
});
