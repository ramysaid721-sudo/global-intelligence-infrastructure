import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  validateBuildWorkflow,
  buildWorkflowPlan,
} from "../src/upbe.mjs";

const read = name => JSON.parse(
  readFileSync(new URL("../../examples/" + name, import.meta.url), "utf8")
);
const readWorkflow = () => read("upbe-build-workflow-0.1.json");

test("shared UPBE fixture matches the language-neutral golden plan", () => {
  const workflow = readWorkflow();
  assert.deepEqual(validateBuildWorkflow(workflow), []);
  const plan = buildWorkflowPlan(workflow);
  const golden = read("upbe-build-plan-0.1.json");
  assert.deepEqual(plan, golden);
  assert.deepEqual(plan.parallel_layers, [
    ["architecture", "research"],
    ["implementation", "security_review"],
    ["verification"],
    ["packaging"],
  ]);
  assert.equal(plan.plan_only, true);
  assert.equal(plan.execution_authorized, false);
  assert.equal(plan.external_side_effects_performed, false);
  assert.equal(plan.approval_status, "pending");
});

test("rejects consumer without producer dependency", () => {
  const workflow = readWorkflow();
  workflow.stages[2].depends_on = ["architecture"];
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("without depending on its producer research")
  ));
});

test("accepts the shared fixture's transitive producer dependencies", () => {
  assert.deepEqual(validateBuildWorkflow(readWorkflow()), []);
});

test("rejects unknown fields", () => {
  const workflow = readWorkflow();
  workflow.extra = true;
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("unsupported field extra")
  ));
});

test("rejects malformed enums, missing scopes, and budget values", () => {
  let workflow = readWorkflow();
  workflow.stages[0].role = [];
  workflow.budget.max_stages = true;
  assert.ok(validateBuildWorkflow(workflow).length > 0);

  workflow = readWorkflow();
  delete workflow.stages[0].required_scopes;
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("required_scopes")
  ));
});

test("rejects cycles, duplicate outputs, and secret fields", () => {
  let workflow = readWorkflow();
  workflow.stages[0].depends_on = ["verification"];
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("cycle")
  ));

  workflow = readWorkflow();
  workflow.stages[1].output_artifact_refs = [
    ...workflow.stages[0].output_artifact_refs,
  ];
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("duplicate output artifact")
  ));

  workflow = readWorkflow();
  workflow.metadata = { api_key: "x" };
  assert.ok(validateBuildWorkflow(workflow).some(error =>
    error.includes("secret fields")
  ));
});

test("planner preserves identifiers and rejects execution escalation", () => {
  const workflow = readWorkflow();
  const plan = buildWorkflowPlan(workflow);
  assert.equal(plan.build_id, workflow.build_id);
  assert.equal(plan.idempotency_key, workflow.idempotency_key);
  assert.throws(() => buildWorkflowPlan({
    ...workflow,
    execution_policy: {
      ...workflow.execution_policy,
      execution_authorized: true,
    },
  }));
});

test("plan digest is deterministic and SHA-256 sized", () => {
  const workflow = readWorkflow();
  const digest = buildPlanDigest(workflow);
  assert.equal(digest, buildPlanDigest(workflow));
  assert.match(digest, /^[0-9a-f]{64}$/);
  const expected = readFileSync(new URL("../../examples/upbe-build-plan-0.1.sha256", import.meta.url), "utf8").trim();
  assert.equal(digest, expected);
});

test("canonical plan JSON rejects floats and unpaired surrogates", () => {
  assert.throws(() => canonicalPlanJson({ unsafe: 1.5 }));
  assert.throws(() => canonicalPlanJson({ unsafe: "\ud800" }));
  assert.throws(() => canonicalPlanJson({ "é": 1 }));
  assert.throws(() => canonicalPlanJson(new Date()));
});
