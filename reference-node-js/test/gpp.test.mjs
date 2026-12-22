import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { assembleProjectManifest, validateProjectManifest, validatePublicationRequest } from "../src/gpp.mjs";

const read = name => JSON.parse(readFileSync(new URL("../../examples/" + name, import.meta.url), "utf8"));

test("accepts shared GPP project manifest and publication proposal", () => {
  assert.deepEqual(validateProjectManifest(read("gpp-project-manifest.json")), []);
  assert.deepEqual(validatePublicationRequest(read("gpp-publication-request.json")), []);
});

test("assembles a project manifest from metadata and artifact records", () => {
  const manifest = read("gpp-project-manifest.json");
  const metadata = {
    project_id: manifest.project_id, title: manifest.title, description: manifest.description,
    license: manifest.license, visibility: manifest.visibility,
    created_by_node_id: manifest.created_by_node_id, provenance: manifest.provenance,
    publication_policy: manifest.publication_policy
  };
  assert.deepEqual(assembleProjectManifest(metadata, manifest.artifacts), manifest);
});

test("rejects invalid project metadata or empty artifact lists during assembly", () => {
  assert.throws(() => assembleProjectManifest({}, []));
  assert.throws(() => assembleProjectManifest({ project_id: "bad" }, [{ path: "../secret" }]));
});

test("rejects parent traversal, absolute paths, and duplicate artifacts", () => {
  const manifest = read("gpp-project-manifest.json");
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [{ ...manifest.artifacts[0], path: "../secret" }] }).length);
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [{ ...manifest.artifacts[0], path: "/etc/passwd" }] }).length);
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [manifest.artifacts[0], manifest.artifacts[0]] }).length);
});

test("rejects directory-style and Windows-separator artifact paths", () => {
  const manifest = read("gpp-project-manifest.json");
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [{ ...manifest.artifacts[0], path: "folder\\secret.txt" }] }).length);
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [{ ...manifest.artifacts[0], path: "folder\\\\secret.txt" }] }).length);
});

test("rejects invalid digest, size, and creator provenance mismatch", () => {
  const manifest = read("gpp-project-manifest.json");
  assert.ok(validateProjectManifest({ ...manifest, artifacts: [{ ...manifest.artifacts[0], sha256: "bad", size_bytes: true }] }).length);
  assert.ok(validateProjectManifest({ ...manifest, provenance: { ...manifest.provenance, created_by_node_id: "other" } }).length);
});

test("rejects secret-bearing project manifest metadata", () => {
  const manifest = read("gpp-project-manifest.json");
  assert.ok(validateProjectManifest({ ...manifest, metadata: { api_key: "not-allowed" } }).length);
});

test("requires public release permission for public projects", () => {
  const manifest = read("gpp-project-manifest.json");
  assert.ok(validateProjectManifest({ ...manifest, visibility: "public", publication_policy: { ...manifest.publication_policy, allow_public_release: false } }).length);
});

test("rejects unsupported platforms and publication operations", () => {
  const request = read("gpp-publication-request.json");
  assert.ok(validatePublicationRequest({ ...request, target: { ...request.target, platform: "unknown" } }).length);
  assert.ok(validatePublicationRequest({ ...request, target: { ...request.target, operation: "delete_repository" } }).length);
});

test("requires target namespace and operation-specific options", () => {
  const request = read("gpp-publication-request.json");
  assert.ok(validatePublicationRequest({ ...request, target: { ...request.target, namespace: undefined } }).length);
  assert.ok(validatePublicationRequest({ ...request, target: { ...request.target, operation: "open_pull_request" } }).length);
  assert.deepEqual(validatePublicationRequest({ ...request, target: { ...request.target, operation: "open_pull_request", options: { head_branch: "feature", base_branch: "main", title: "Improve project" } } }), []);
});

test("requires operation-specific fields for every non-create operation", () => {
  const request = read("gpp-publication-request.json");
  const cases = [
    ["create_branch", { branch_name: "feature" }],
    ["commit_files", { branch_name: "feature", commit_message: "Add files" }],
    ["open_pull_request", { head_branch: "feature", base_branch: "main", title: "Improve project" }],
    ["create_release", { tag_name: "v1.0.0", release_title: "First release" }],
    ["update_existing_project", { branch_name: "feature", commit_message: "Update project" }]
  ];
  for (const [operation, options] of cases) {
    assert.deepEqual(validatePublicationRequest({ ...request, target: { ...request.target, operation, options } }), []);
  }
});

test("publication proposal must remain pending and unauthorized", () => {
  const request = read("gpp-publication-request.json");
  assert.ok(validatePublicationRequest({ ...request, approval: { required: true, status: "approved" } }).length);
  assert.ok(validatePublicationRequest({ ...request, execution_authorized: true }).length);
});

test("rejects nested secrets and malformed non-object inputs without throwing", () => {
  const request = read("gpp-publication-request.json");
  assert.ok(validatePublicationRequest({ ...request, target: { ...request.target, nested: { token: "secret" } } }).length);
  assert.ok(validatePublicationRequest(null).length);
  assert.ok(validateProjectManifest([]).length);
});
