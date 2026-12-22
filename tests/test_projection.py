import copy
import json
import unittest
from pathlib import Path

from gii.contracts import validate_task_envelope
from gii.projection import (
    project_workflow_to_gic, validate_projection_context,
)

ROOT = Path(__file__).resolve().parents[1]
read = lambda name: json.loads((ROOT / name).read_text(encoding="utf-8"))
WORKFLOW = read("examples/upbe-build-workflow-0.1.json")
CONTEXT = read("examples/upbe-gic-projection-0.1.json")
GOLDEN = read("examples/upbe-gic-projection-0.1.golden.json")


class ProjectionTests(unittest.TestCase):
    def test_shared_example_projects_valid_gic_envelopes(self):
        result = project_workflow_to_gic(WORKFLOW, CONTEXT)
        self.assertEqual(result, GOLDEN)
        self.assertEqual(len(result["tasks"]), len(WORKFLOW["stages"]))
        self.assertTrue(all(task["gic_version"] == "1.0" for task in result["tasks"]))
        self.assertEqual(result["parallel_layers"][0], ["architecture", "research"])
        self.assertTrue(all(validate_task_envelope(task) == [] for task in result["tasks"]))

    def test_projection_is_plan_only_and_never_authorizes(self):
        result = project_workflow_to_gic(WORKFLOW, CONTEXT)
        self.assertTrue(result["plan_only"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["approval_status"], "pending")
        self.assertEqual(result["consent_status"], "unverified")
        self.assertFalse(result["external_side_effects_performed"])

    def test_references_only_no_task_text_is_inlined(self):
        result = project_workflow_to_gic(WORKFLOW, CONTEXT)
        expected_refs = [stage["input_refs"] for stage in WORKFLOW["stages"]]
        for task in result["tasks"]:
            self.assertNotIn("task", task["input"])
            self.assertNotIn("acceptance_criteria", task["input"])
            self.assertIn(task["input"]["input_refs"], expected_refs)

    def test_scopes_and_consent_are_copied_but_not_verified(self):
        context = copy.deepcopy(CONTEXT)
        context["consent_grant_ref"] = "opaque:grant:123"
        result = project_workflow_to_gic(WORKFLOW, context)
        by_stage = {t["input"]["stage_ref"]: t for t in result["tasks"]}
        self.assertTrue(all(t["consent"]["grant_ref"] == "opaque:grant:123" for t in by_stage.values()))
        by_capability = {t["target"]["capability_id"]: t for t in result["tasks"]}
        for target in context["targets"]:
            stage = next(s for s in WORKFLOW["stages"] if s["stage_id"] == target["stage_id"])
            self.assertEqual(by_capability[target["capability_id"]]["constraints"]["required_scopes"], stage["required_scopes"])
        self.assertEqual(result["consent_status"], "unverified")

    def test_optional_target_restrictions_are_preserved(self):
        context = copy.deepcopy(CONTEXT)
        context["targets"][0]["node_id"] = "urn:gii:node:worker-a"
        context["targets"][0]["capability_version"] = "2.1"
        result = project_workflow_to_gic(WORKFLOW, context)
        research = next(t for t in result["tasks"] if t["target"]["capability_id"] ==
                        context["targets"][0]["capability_id"])
        self.assertEqual(research["target"]["node_id"], "urn:gii:node:worker-a")
        self.assertEqual(research["target"]["capability_version"], "2.1")

    def test_missing_duplicate_unknown_targets_rejected(self):
        context = copy.deepcopy(CONTEXT)
        context["targets"].pop()
        self.assertTrue(any("missing target" in e for e in validate_projection_context(context, WORKFLOW)))
        context = copy.deepcopy(CONTEXT)
        context["targets"].append(copy.deepcopy(context["targets"][0]))
        self.assertTrue(any("duplicate target" in e for e in validate_projection_context(context, WORKFLOW)))
        context = copy.deepcopy(CONTEXT)
        context["targets"][0]["stage_id"] = "not-a-stage"
        self.assertTrue(any("unknown stage" in e for e in validate_projection_context(context, WORKFLOW)))

    def test_malformed_timestamps_and_nonpositive_timeout_rejected(self):
        for value in ("2026-12-22T12:00:00", "not-a-time"):
            context = copy.deepcopy(CONTEXT)
            context["issued_at"] = value
            self.assertTrue(validate_projection_context(context, WORKFLOW))
        context = copy.deepcopy(CONTEXT)
        context["timeout_seconds"] = 0
        self.assertTrue(validate_projection_context(context, WORKFLOW))
        context["timeout_seconds"] = 1.5
        self.assertTrue(validate_projection_context(context, WORKFLOW))

    def test_malformed_workflow_reference_rejected(self):
        context = copy.deepcopy(CONTEXT)
        context["workflow_ref"] = "https://example.invalid/bad%ZZ"
        self.assertTrue(any(
            "percent escape" in error
            for error in validate_projection_context(context, WORKFLOW)
        ))
        for invalid in ("https://", "https:/missing-authority/path"):
            context = copy.deepcopy(CONTEXT)
            context["workflow_ref"] = invalid
            self.assertTrue(any(
                "valid URI-reference" in error
                for error in validate_projection_context(context, WORKFLOW)
            ))

    def test_deterministic_ids_and_digest(self):
        first = project_workflow_to_gic(WORKFLOW, CONTEXT)
        second = project_workflow_to_gic(copy.deepcopy(WORKFLOW), copy.deepcopy(CONTEXT))
        self.assertEqual(first, second)
        self.assertEqual(len(first["projection_digest"]), 64)
        self.assertEqual(len({t["task_id"] for t in first["tasks"]}), len(first["tasks"]))
        self.assertEqual(len({t["idempotency_key"] for t in first["tasks"]}), len(first["tasks"]))
        golden = read("examples/upbe-gic-projection-0.1.golden.json")
        self.assertEqual(first, golden)
        expected = (ROOT / "examples/upbe-gic-projection-0.1.sha256").read_text(encoding="ascii").strip()
        self.assertEqual(first["projection_digest"], expected)

    def test_explicit_mapping_never_inferred_from_role(self):
        context = copy.deepcopy(CONTEXT)
        context["targets"][0]["capability_id"] = ""
        self.assertTrue(validate_projection_context(context, WORKFLOW))

        context = copy.deepcopy(CONTEXT)
        context["workflow_ref"] = "https://example.invalid/bad%ZZ"
        self.assertTrue(any("percent escape" in error for error in validate_projection_context(context, WORKFLOW)))


if __name__ == "__main__":
    unittest.main()
