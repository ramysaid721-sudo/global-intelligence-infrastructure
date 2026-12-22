import unittest
from copy import deepcopy
from pathlib import Path
import json

from gii.publication_planner import build_publication_plan


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "examples/gpp-project-manifest.json").read_text(encoding="utf-8"))
REQUEST = json.loads((ROOT / "examples/gpp-publication-request.json").read_text(encoding="utf-8"))


class GPPPublicationPlannerTests(unittest.TestCase):
    def test_publication_plan_validator_accepts_shared_example(self):
        from gii.publication import validate_publication_plan
        expected = json.loads((ROOT / "examples/gpp-publication-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_publication_plan(expected), [])

    def test_publication_plan_validator_rejects_authorized_or_effectful_plan(self):
        from gii.publication import validate_publication_plan
        plan = build_publication_plan(MANIFEST, REQUEST)
        plan["execution_authorized"] = True
        plan["external_side_effects_performed"] = True
        self.assertTrue(validate_publication_plan(plan))

    def test_validator_handles_wrong_types_without_raising(self):
        from gii.publication import validate_publication_plan
        plan = build_publication_plan(MANIFEST, REQUEST)
        plan["platform"] = []
        plan["operation"] = {}
        plan["visibility"] = []
        self.assertTrue(validate_publication_plan(plan))

    def test_matches_shared_publication_plan_example(self):
        expected = json.loads((ROOT / "examples/gpp-publication-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(build_publication_plan(MANIFEST, REQUEST), expected)

    def test_builds_plan_without_authorizing_execution(self):
        plan = build_publication_plan(MANIFEST, REQUEST)
        self.assertTrue(plan["plan_only"])
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["external_side_effects_performed"])
        self.assertEqual(plan["approval_status"], "pending")

    def test_preserves_publication_and_idempotency_identifiers(self):
        plan = build_publication_plan(MANIFEST, REQUEST)
        self.assertEqual(plan["publication_id"], REQUEST["publication_id"])
        self.assertEqual(plan["idempotency_key"], REQUEST["idempotency_key"])

    def test_includes_preflight_and_remote_verification_steps(self):
        actions = [step["action"] for step in build_publication_plan(MANIFEST, REQUEST)["steps"]]
        self.assertEqual(actions[0], "validate_contracts")
        self.assertIn("verify_artifact_bytes", actions)
        self.assertIn("resolve_owner_approval", actions)
        self.assertIn("verify_remote_state", actions)
        self.assertIn("append_audit_event", actions)

    def test_marks_only_requested_operation_as_side_effect(self):
        steps = build_publication_plan(MANIFEST, REQUEST)["steps"]
        side_effects = [step["action"] for step in steps if step["side_effect"]]
        self.assertEqual(side_effects, ["execute_create_repository"])

    def test_rejects_project_id_mismatch(self):
        request = deepcopy(REQUEST)
        request["project_id"] = "urn:gii:project:another"
        with self.assertRaises(ValueError):
            build_publication_plan(MANIFEST, request)

    def test_rejects_visibility_escalation(self):
        request = deepcopy(REQUEST)
        request["target"]["visibility"] = "public"
        with self.assertRaises(ValueError):
            build_publication_plan(MANIFEST, request)

    def test_rejects_public_release_without_explicit_policy(self):
        manifest = deepcopy(MANIFEST)
        manifest["visibility"] = "public"
        manifest["publication_policy"]["allow_public_release"] = False
        request = deepcopy(REQUEST)
        request["target"]["visibility"] = "public"
        with self.assertRaises(ValueError):
            build_publication_plan(manifest, request)

    def test_rejects_invalid_contracts(self):
        request = deepcopy(REQUEST)
        request["execution_authorized"] = True
        with self.assertRaises(ValueError):
            build_publication_plan(MANIFEST, request)


if __name__ == "__main__":
    unittest.main()
