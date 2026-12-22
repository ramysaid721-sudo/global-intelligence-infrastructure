import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { createLocalRegistry, validateRegistryEntry } from "../src/gic.mjs";

const bytes = readFileSync(new URL("../../examples/gic-node-manifest.json", import.meta.url));
const manifest = JSON.parse(bytes.toString("utf8"));
const digest = createHash("sha256").update(bytes).digest("hex");
const now = Date.parse("2026-12-22T12:00:00Z");
const entry = () => ({
  gic_version: "1.0",
  registry_entry_id: "entry-001",
  node_id: manifest.node_id,
  manifest_uri: "https://example.org/gii/manifest.json",
  manifest_digest: digest,
  published_at: "2026-12-22T11:00:00Z",
  expires_at: "2027-01-22T11:00:00Z",
  status: "active"
});

test("validates registry entry structure and timestamps", () => {
  assert.deepEqual(validateRegistryEntry(entry()), []);
  assert.ok(validateRegistryEntry({ ...entry(), manifest_digest: "bad" }).length);
  assert.ok(validateRegistryEntry({ ...entry(), expires_at: "2026-12-21T00:00:00Z" }).length);
});

test("accepts the shared GIC registry fixture", () => {
  const fixture = JSON.parse(readFileSync(new URL("../../examples/gic-registry-entry.json", import.meta.url), "utf8"));
  assert.deepEqual(validateRegistryEntry(fixture), []);
});

test("registers only a matching, structurally valid manifest and exact-byte digest", () => {
  const registry = createLocalRegistry();
  assert.equal(registry.register(entry(), bytes, now).ok, true);
  const wrong = { ...entry(), registry_entry_id: "entry-002", manifest_digest: "0".repeat(64) };
  assert.deepEqual(registry.register(wrong, bytes, now).errors, ["manifest digest mismatch"]);
});

test("rejects node identity mismatch and expired entries", () => {
  const registry = createLocalRegistry();
  const mismatchedBytes = Buffer.from(JSON.stringify({ ...manifest, node_id: "urn:other" }));
  const mismatchedEntry = { ...entry(), manifest_digest: createHash("sha256").update(mismatchedBytes).digest("hex") };
  assert.deepEqual(registry.register(mismatchedEntry, mismatchedBytes, now).errors, ["registry node_id does not match manifest node_id"]);
  assert.equal(registry.register({ ...entry(), expires_at: "2026-12-22T11:59:00Z" }, bytes, now).ok, false);
});

test("search filters capabilities and protocols without upgrading trust", () => {
  const registry = createLocalRegistry();
  assert.equal(registry.register(entry(), bytes, now).ok, true);
  const found = registry.search({ capability_id: "research.literature_search", protocol_id: "https-json" }, now);
  assert.equal(found.length, 1);
  assert.match(found[0].trust_level, /publisher-unauthenticated/);
  assert.equal(registry.search({ capability_id: "compute.gpu" }, now).length, 0);
});

test("withdrawal and expiry remove entries from active discovery", () => {
  const registry = createLocalRegistry();
  registry.register(entry(), bytes, now);
  assert.equal(registry.withdraw("entry-001").ok, true);
  assert.equal(registry.search({}, now).length, 0);
});

test("registry entry identifiers cannot be overwritten", () => {
  const registry = createLocalRegistry();
  assert.equal(registry.register(entry(), bytes, now).ok, true);
  assert.equal(registry.register(entry(), bytes, now).ok, false);
});

test("parses the exact bytes it hashes and rejects invalid JSON", () => {
  const registry = createLocalRegistry();
  const badBytes = Buffer.from("{not-json}");
  const badEntry = { ...entry(), registry_entry_id: "entry-invalid", manifest_digest: createHash("sha256").update(badBytes).digest("hex") };
  assert.equal(registry.register(badEntry, badBytes, now).ok, false);
});

test("rejects future publication and safely handles malformed search queries", () => {
  const registry = createLocalRegistry();
  assert.equal(registry.register({ ...entry(), published_at: "2026-12-23T00:00:00Z" }, manifest, bytes, now).ok, false);
  registry.register(entry(), manifest, bytes, now);
  assert.deepEqual(registry.search(null, now), []);
});

test("rejects future publication and safely handles malformed search queries", () => {
  const registry = createLocalRegistry();
  assert.equal(registry.register({ ...entry(), published_at: "2026-12-23T00:00:00Z" }, manifest, bytes, now).ok, false);
  registry.register(entry(), manifest, bytes, now);
  assert.deepEqual(registry.search(null, now), []);
});
