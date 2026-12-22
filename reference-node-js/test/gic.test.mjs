import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { validateNodeManifest, validateTaskEnvelope, validateTaskResult, createReferenceNode } from "../src/gic.mjs";

const read = name => JSON.parse(readFileSync(new URL(`../../examples/${name}`, import.meta.url), "utf8"));
test("accepts shared GIC 1.0 node, task and result fixtures", () => {
  assert.deepEqual(validateNodeManifest(read("gic-node-manifest.json")), []);
  assert.deepEqual(validateTaskEnvelope(read("gic-task-envelope.json")), []);
  assert.deepEqual(validateTaskResult(read("gic-task-result.json")), []);
});
test("rejects malformed and unsafe structural inputs without throwing", () => {
  assert.ok(validateNodeManifest({ ...read("gic-node-manifest.json"), autonomy_level: [] }).length);
  assert.ok(validateTaskEnvelope({ ...read("gic-task-envelope.json"), created_at: "2026-12-22T11:00:00" }).length);
  assert.ok(validateTaskResult({ ...read("gic-task-result.json"), status: {} }).length);
});
test("reference node exposes discovery and health but never task execution", () => {
  const node = createReferenceNode(read("gic-node-manifest.json"));
  assert.equal(node.handle({ id: 7, method: "gii.node.health" }).result.status, "ready");
  assert.equal(node.handle({ id: 8, method: "gii.node.discover" }).result.manifest.name, "Example Research Agent");
  assert.equal(node.handle({ id: 9, method: "gii.task.execute" }).error.code, "METHOD_NOT_SUPPORTED");
});

test("timestamp validation rejects normalized impossible dates and non-ISO separators", () => {
  const task = read("gic-task-envelope.json");
  assert.ok(validateTaskEnvelope({ ...task, created_at: "2026-02-30T10:00:00Z" }).length);
  assert.ok(validateTaskEnvelope({ ...task, created_at: "2026-12-22 10:00:00Z" }).length);
});

test("discovery returns a snapshot rather than a mutable caller-owned manifest", () => {
  const manifest = read("gic-node-manifest.json");
  const node = createReferenceNode(manifest);
  manifest.name = "mutated after construction";
  const first = node.handle({ method: "gii.node.discover" }).result.manifest;
  first.name = "mutated response";
  assert.equal(node.handle({ method: "gii.node.discover" }).result.manifest.name, "Example Research Agent");
});

test("manifest rejects malformed declared data classes", () => {
  const manifest = read("gic-node-manifest.json");
  manifest.privacy.data_classes = "public";
  assert.ok(validateNodeManifest(manifest).length);
});
