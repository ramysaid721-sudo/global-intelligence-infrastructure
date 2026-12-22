import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import unittest

from gii.registry import LocalCapabilityRegistry, SafePlanner


ROOT = Path(__file__).parents[1]
MANIFEST_BYTES = (ROOT / "examples" / "gic-node-manifest.json").read_bytes()
MANIFEST = json.loads(MANIFEST_BYTES.decode("utf-8"))
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


def make_entry(**overrides):
    value = {
        "gic_version": "1.0",
        "registry_entry_id": "registry-entry-test-001",
        "node_id": MANIFEST["node_id"],
        "manifest_uri": "https://example.org/gii/manifest.json",
        "manifest_digest": hashlib.sha256(MANIFEST_BYTES).hexdigest(),
        "published_at": "2026-12-22T11:00:00Z",
        "expires_at": "2027-01-22T11:00:00Z",
        "status": "active",
    }
    value.update(overrides)
    return value


class LocalCapabilityRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = LocalCapabilityRegistry()

    def test_registers_digest_bound_manifest_and_discovers_capability(self):
        result = self.registry.register(make_entry(), MANIFEST_BYTES, NOW)
        self.assertTrue(result["ok"])
        found = self.registry.search({"capability_id": "research.literature_search", "protocol_id": "https-json"}, NOW)
        self.assertEqual(len(found), 1)
        self.assertIn("publisher-unauthenticated", found[0]["trust_level"])

    def test_rejects_digest_mismatch(self):
        result = self.registry.register(make_entry(), b"{}", NOW)
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"], ["manifest digest mismatch"])

    def test_parses_the_exact_bytes_and_rejects_invalid_json(self):
        raw = b"{not-json}"
        entry = make_entry(manifest_digest=hashlib.sha256(raw).hexdigest())
        self.assertFalse(self.registry.register(entry, raw, NOW)["ok"])

    def test_rejects_node_id_mismatch_even_when_digest_matches(self):
        other = dict(MANIFEST, node_id="urn:gii:node:other")
        raw = json.dumps(other).encode("utf-8")
        entry = make_entry(manifest_digest=hashlib.sha256(raw).hexdigest())
        result = self.registry.register(entry, raw, NOW)
        self.assertEqual(result["errors"], ["registry node_id does not match manifest node_id"])

    def test_rejects_expired_and_not_yet_published_entries(self):
        expired = make_entry(expires_at="2026-12-22T11:59:00Z")
        future = make_entry(published_at="2026-12-23T00:00:00Z", registry_entry_id="future")
        self.assertFalse(self.registry.register(expired, MANIFEST_BYTES, NOW)["ok"])
        self.assertFalse(self.registry.register(future, MANIFEST_BYTES, NOW)["ok"])

    def test_rejects_duplicate_ids_and_supports_withdrawal(self):
        entry = make_entry()
        self.assertTrue(self.registry.register(entry, MANIFEST_BYTES, NOW)["ok"])
        self.assertFalse(self.registry.register(entry, MANIFEST_BYTES, NOW)["ok"])
        self.assertTrue(self.registry.withdraw(entry["registry_entry_id"])["ok"])
        self.assertEqual(self.registry.search({}, NOW), [])

    def test_malformed_search_query_fails_closed(self):
        self.assertEqual(self.registry.search(None, NOW), [])
        self.assertEqual(self.registry.search("not-an-object", NOW), [])


class SafePlannerTests(unittest.TestCase):
    def setUp(self):
        self.registry = LocalCapabilityRegistry()
        self.registry.register(make_entry(), MANIFEST_BYTES, NOW)
        self.planner = SafePlanner(self.registry)
        self.request = {
            "plan_id": "plan-001",
            "task_id": "task-001",
            "idempotency_key": "operation-001",
            "goal": "Find relevant literature",
            "capability_id": "research.literature_search",
            "protocol_id": "https-json",
            "required_scopes": ["research:read"],
            "data_class": "public",
            "input_ref": "vault://owner/item-001",
            "timeout_seconds": 45,
        }

    def test_proposes_without_authorizing_and_preserves_identifiers(self):
        plan = self.planner.plan(self.request, NOW)
        self.assertEqual(plan["status"], "proposed")
        self.assertEqual(plan["task_id"], "task-001")
        self.assertEqual(plan["idempotency_key"], "operation-001")
        self.assertFalse(plan["execution_authorized"])
        self.assertTrue(plan["approval_required"])
        self.assertEqual(plan["consent_status"], "unverified")
        self.assertEqual(plan["steps"][0]["input_ref"], "vault://owner/item-001")
        self.assertNotIn("input", plan["steps"][0])

    def test_rejects_candidates_missing_scopes_or_data_class(self):
        request = dict(self.request, required_scopes=["research:write"])
        self.assertEqual(self.planner.plan(request, NOW)["status"], "no_candidate")
        request = dict(self.request, data_class="secret")
        self.assertEqual(self.planner.plan(request, NOW)["status"], "no_candidate")

    def test_rejects_invalid_requests_and_non_finite_timeouts(self):
        self.assertEqual(self.planner.plan({"task_id": "x"}, NOW)["status"], "invalid")
        request = dict(self.request, timeout_seconds=float("inf"))
        self.assertEqual(self.planner.plan(request, NOW)["status"], "invalid")
        request = dict(self.request, timeout_seconds=10 ** 1000)
        self.assertEqual(self.planner.plan(request, NOW)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
