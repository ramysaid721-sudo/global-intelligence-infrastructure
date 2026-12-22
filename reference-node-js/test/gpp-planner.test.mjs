import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { buildPublicationPlan, validatePublicationPlan } from "../src/gpp.mjs";

const read = name => JSON.parse(readFileSync(new URL("../../examples/" + name, import.meta.url), "utf8"));

test("validates the shared publication plan fixture", () => {
  assert.deepEqual(validatePublicationPlan(read("gpp-publication-plan.json")), []);
});

test("rejects publication plans that claim execution or contain secrets", () => {
  const plan = read("gpp-publication-plan.json");
  plan.execution_authorized = true;
  plan.metadata = { access_token: "never-store" };
  assert.ok(validatePublicationPlan(plan).length);
});

test("returns validation errors for malformed enum field types", () => {
  const plan = read("gpp-publication-plan.json");
  plan.platform = [];
  plan.operation = {};
  plan.visibility = [];
  assert.ok(validatePublicationPlan(plan).length);
});

test("represents parallel preflight work and explicit approval dependency", () => {
  const plan = buildPublicationPlan(read("gpp-project-manifest.json"), read("gpp-publication-request.json"));
  const steps = Object.fromEntries(plan.steps.map(step => [step.step_id, step]));
  assert.deepEqual(steps["03"].depends_on, ["01"]);
  assert.deepEqual(steps["04"].depends_on, ["01"]);
  assert.deepEqual(steps["06"].depends_on, ["02", "03", "04", "05"]);
  assert.equal(steps["06"].requires_human_approval, true);
});

test("rejects cyclic dependencies and missing approval dependency", () => {
  const plan = read("gpp-publication-plan.json");
  plan.steps[0].depends_on = ["09"];
  assert.ok(validatePublicationPlan(plan).length);
  const duplicateDependency = read("gpp-publication-plan.json");
  duplicateDependency.steps[5].depends_on = ["02", "02", "03", "04", "05"];
  assert.ok(validatePublicationPlan(duplicateDependency).length);
  const noApprovalDependency = read("gpp-publication-plan.json");
  noApprovalDependency.steps[5].depends_on = ["02", "04", "05"];
  assert.ok(validatePublicationPlan(noApprovalDependency).length);
});

test("matches the shared GPP publication plan fixture exactly", () => {
  const plan = buildPublicationPlan(read("gpp-project-manifest.json"), read("gpp-publication-request.json"));
  assert.deepEqual(plan, read("gpp-publication-plan.json"));
});

test("builds a non-executable plan from shared GPP fixtures", () => {
  const plan = buildPublicationPlan(read("gpp-project-manifest.json"), read("gpp-publication-request.json"));
  assert.equal(plan.plan_only, true);
  assert.equal(plan.execution_authorized, false);
  assert.equal(plan.external_side_effects_performed, false);
  assert.equal(plan.approval_status, "pending");
  assert.equal(plan.artifact_count, 2);
  assert.equal(plan.namespace, "example-owner");
  assert.deepEqual(plan.options, {});
  assert.deepEqual(plan.steps.map(step => step.action), [
    "validate_contracts", "verify_artifact_bytes", "resolve_owner_approval",
    "authenticate_authorized_actor", "verify_target_access_and_scopes",
    "execute_create_repository", "verify_remote_state",
    "emit_publication_receipt", "append_audit_event"
  ]);
});

test("rejects project ID mismatch and visibility escalation", () => {
  const manifest = read("gpp-project-manifest.json");
  const request = read("gpp-publication-request.json");
  assert.throws(() => buildPublicationPlan(manifest, { ...request, project_id: "other" }));
  assert.throws(() => buildPublicationPlan(manifest, { ...request, target: { ...request.target, visibility: "public" } }));
});

test("rejects invalid proposals and public release without permission", () => {
  const manifest = read("gpp-project-manifest.json");
  const request = read("gpp-publication-request.json");
  assert.throws(() => buildPublicationPlan(manifest, { ...request, execution_authorized: true }));
  const publicManifest = { ...manifest, visibility: "public", publication_policy: { ...manifest.publication_policy, allow_public_release: false } };
  const publicRequest = { ...request, target: { ...request.target, visibility: "public" } };
  assert.throws(() => buildPublicationPlan(publicManifest, publicRequest));
});
