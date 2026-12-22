import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { validatePublicationReceipt } from "../src/gpp.mjs";

const receipt = () => JSON.parse(readFileSync(new URL("../../examples/gpp-publication-receipt.json", import.meta.url), "utf8"));

test("accepts shared GPP publication receipt fixture", () => {
  assert.deepEqual(validatePublicationReceipt(receipt()), []);
});

test("failed receipt may omit remote revision and approval reference", () => {
  const value = receipt();
  delete value.repository_url;
  delete value.revision_id;
  delete value.approval_ref;
  value.status = "failed";
  assert.deepEqual(validatePublicationReceipt(value), []);
});

test("rejects successful receipt without approval and revision evidence", () => {
  const value = receipt();
  delete value.approval_ref;
  delete value.revision_id;
  assert.ok(validatePublicationReceipt(value).length);
});

test("rejects impossible calendar dates and missing artifact arrays", () => {
  const value = receipt();
  value.completed_at = "2026-02-30T12:30:00Z";
  assert.ok(validatePublicationReceipt(value).length);
  const missing = receipt();
  delete missing.artifacts;
  assert.ok(validatePublicationReceipt(missing).length);
});

test("rejects malformed timestamps and unsafe artifact paths", () => {
  const value = receipt();
  value.completed_at = "2026-12-22 12:30:00Z";
  value.artifacts[0].path = "../secret";
  assert.ok(validatePublicationReceipt(value).length);
});

test("rejects secret-bearing receipts and unknown status", () => {
  const value = receipt();
  value.metadata = { token: "private" };
  value.status = "published";
  assert.ok(validatePublicationReceipt(value).length);
});
