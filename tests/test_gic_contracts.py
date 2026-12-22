import unittest
import json
from pathlib import Path

from gii.contracts import (
    validate_node_manifest,
    validate_task_envelope,
    validate_task_result,
    validate_registry_entry,
    require_valid,
)


class GICContractTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "gic_version": "1.0",
            "node_id": "urn:gii:node:example",
            "name": "Example Research Agent",
            "version": "1.2.0",
            "implementation": {"language": "python"},
            "capabilities": [{
                "id": "research.summarize",
                "version": "1.0",
                "description": "Summarize supplied research sources",
                "scopes": ["research:read"],
            }],
            "protocols": [{"id": "mcp", "version": "supported-subset"}],
            "autonomy_level": "A2",
            "privacy": {"private_memory_shared_by_default": False},
        }
        self.task = {
            "gic_version": "1.0",
            "task_id": "task-001",
            "idempotency_key": "op-001",
            "created_at": "2026-12-22T10:00:00Z",
            "issuer": {"node_id": "urn:gii:node:planner"},
            "target": {"capability_id": "research.summarize"},
            "input": {"question": "Summarize these sources", "sources": ["https://example.org"]},
            "constraints": {"required_scopes": ["research:read"], "timeout_seconds": 60},
            "consent": {"grant_ref": "grant-reference-only"},
        }
        self.result = {
            "gic_version": "1.0",
            "task_id": "task-001",
            "worker_node_id": "urn:gii:node:worker",
            "status": "succeeded",
            "completed_at": "2026-12-22T10:01:00Z",
            "output": {"summary": "Example result"},
            "evidence": [{"claim": "A result", "source": "https://example.org", "method": "source review"}],
            "provenance": {"tools": ["reader"], "model_ids": ["model-ref"]},
        }

    def test_valid_manifest(self):
        self.assertEqual(validate_node_manifest(self.manifest), [])

    def test_manifest_rejects_unknown_version(self):
        self.manifest["gic_version"] = "2.0"
        self.assertTrue(validate_node_manifest(self.manifest))

    def test_manifest_rejects_empty_capabilities(self):
        self.manifest["capabilities"] = []
        self.assertTrue(validate_node_manifest(self.manifest))

    def test_manifest_rejects_duplicate_capability_ids(self):
        self.manifest["capabilities"].append(dict(self.manifest["capabilities"][0]))
        self.assertTrue(any("duplicate capability" in e for e in validate_node_manifest(self.manifest)))

    def test_manifest_requires_private_memory_default(self):
        self.manifest["privacy"] = {}
        self.assertTrue(validate_node_manifest(self.manifest))

    def test_manifest_rejects_malformed_data_classes(self):
        self.manifest["privacy"]["data_classes"] = "public"
        self.assertTrue(validate_node_manifest(self.manifest))

    def test_valid_task_envelope(self):
        self.assertEqual(validate_task_envelope(self.task), [])

    def test_task_requires_timezone(self):
        self.task["created_at"] = "2026-12-22T10:00:00"
        self.assertTrue(any("timezone" in e for e in validate_task_envelope(self.task)))

    def test_task_rejects_invalid_timeout(self):
        self.task["constraints"]["timeout_seconds"] = -1
        self.assertTrue(validate_task_envelope(self.task))

    def test_task_rejects_non_object_input(self):
        self.task["input"] = []
        self.assertTrue(validate_task_envelope(self.task))

    def test_valid_task_result(self):
        self.assertEqual(validate_task_result(self.result), [])

    def test_result_requires_evidence_fields(self):
        self.result["evidence"] = [{"claim": "x"}]
        self.assertTrue(validate_task_result(self.result))

    def test_result_rejects_unknown_status(self):
        self.result["status"] = "maybe"
        self.assertTrue(validate_task_result(self.result))

    def test_manifest_rejects_unhashable_autonomy_without_crashing(self):
        self.manifest["autonomy_level"] = []
        self.assertTrue(validate_node_manifest(self.manifest))

    def test_result_rejects_unhashable_status_without_crashing(self):
        self.result["status"] = {}
        self.assertTrue(validate_task_result(self.result))

    def test_require_valid_raises_all_errors(self):
        with self.assertRaises(ValueError):
            require_valid(validate_task_envelope, {"gic_version": "0"})



class GICRegistryEntryTests(unittest.TestCase):
    def setUp(self):
        self.entry = {
            "gic_version": "1.0",
            "registry_entry_id": "entry-001",
            "node_id": "urn:gii:node:example",
            "manifest_uri": "https://example.org/manifest.json",
            "manifest_digest": "a" * 64,
            "published_at": "2026-12-22T10:00:00Z",
            "expires_at": "2027-01-22T10:00:00Z",
            "status": "active",
        }

    def test_valid_registry_entry(self):
        self.assertEqual(validate_registry_entry(self.entry), [])

    def test_shared_registry_fixture_matches_gic_contract(self):
        fixture = json.loads((Path(__file__).parents[1] / "examples" / "gic-registry-entry.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_registry_entry(fixture), [])

    def test_rejects_malformed_digest(self):
        self.entry["manifest_digest"] = "xyz"
        self.assertTrue(validate_registry_entry(self.entry))

    def test_rejects_non_http_manifest_uri(self):
        self.entry["manifest_uri"] = "file:///etc/passwd"
        self.assertTrue(validate_registry_entry(self.entry))

    def test_rejects_invalid_uri_port(self):
        self.entry["manifest_uri"] = "https://example.org:invalid/manifest.json"
        self.assertTrue(validate_registry_entry(self.entry))

    def test_rejects_expiry_before_publication(self):
        self.entry["expires_at"] = "2026-12-21T10:00:00Z"
        self.assertTrue(validate_registry_entry(self.entry))

    def test_rejects_unknown_status(self):
        self.entry["status"] = "trusted"
        self.assertTrue(validate_registry_entry(self.entry))


class GICTimestampParityTests(unittest.TestCase):
    def test_rejects_space_separator_instead_of_iso_t(self):
        task = {
            "gic_version": "1.0", "task_id": "t", "idempotency_key": "k",
            "created_at": "2026-12-22 10:00:00Z",
            "issuer": {"node_id": "n"}, "target": {"capability_id": "c"},
            "input": {},
        }
        self.assertTrue(validate_task_envelope(task))

    def test_rejects_impossible_calendar_date(self):
        task = {
            "gic_version": "1.0", "task_id": "t", "idempotency_key": "k",
            "created_at": "2026-02-30T10:00:00Z",
            "issuer": {"node_id": "n"}, "target": {"capability_id": "c"},
            "input": {},
        }
        self.assertTrue(validate_task_envelope(task))


if __name__ == "__main__":
    unittest.main()
