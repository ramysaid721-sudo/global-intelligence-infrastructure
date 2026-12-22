import copy
import json
import unittest
from pathlib import Path

from gii.build import (\n    build_plan_digest, build_workflow_plan, canonical_plan_json,\n    validate_build_workflow,\n)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads(
    (ROOT / "examples/upbe-build-workflow-0.1.json").read_text(
        encoding="utf-8"
    )
)


class UPBEWorkflowTests(unittest.TestCase):
    def test_example_valid(self):
        self.assertEqual(validate_build_workflow(EXAMPLE), [])

    def test_parallel_plan_is_non_executable(self):
        plan = build_workflow_plan(EXAMPLE)
        self.assertEqual(
            plan["parallel_layers"][0], ["architecture", "research"]
        )
        self.assertEqual(
            plan["parallel_layers"][1],
            ["implementation", "security_review"],
        )
        self.assertTrue(plan["plan_only"])
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["external_side_effects_performed"])

    def test_unknown_dependency(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["depends_on"] = ["missing"]
        self.assertTrue(any(
            "unknown stage" in error
            for error in validate_build_workflow(data)
        ))

    def test_cycle(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["depends_on"] = ["verification"]
        self.assertTrue(any(
            "cycle" in error for error in validate_build_workflow(data)
        ))

    def test_side_effect_and_review_gates(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["side_effect"] = True
        self.assertTrue(validate_build_workflow(data))

        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["requires_human_review"] = False
        self.assertTrue(validate_build_workflow(data))

    def test_budget_and_privacy(self):
        data = copy.deepcopy(EXAMPLE)
        data["budget"]["max_stages"] = 2
        self.assertTrue(any(
            "exceeds" in error for error in validate_build_workflow(data)
        ))

        data = copy.deepcopy(EXAMPLE)
        data["privacy"]["private_data_shared_by_default"] = True
        self.assertTrue(validate_build_workflow(data))

    def test_secret_keys(self):
        data = copy.deepcopy(EXAMPLE)
        data["metadata"] = {"api_key": "x"}
        self.assertTrue(any(
            "secret fields" in error
            for error in validate_build_workflow(data)
        ))

    def test_duplicate_ids_and_outputs(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][1]["stage_id"] = data["stages"][0]["stage_id"]
        self.assertTrue(any(
            "duplicate stage_id" in error
            for error in validate_build_workflow(data)
        ))

        data = copy.deepcopy(EXAMPLE)
        data["stages"][1]["output_artifact_refs"] = (
            data["stages"][0]["output_artifact_refs"]
        )
        self.assertTrue(any(
            "duplicate output artifact" in error
            for error in validate_build_workflow(data)
        ))

    def test_artifact_consumer_requires_producer_ancestor(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][2]["depends_on"] = ["architecture"]
        self.assertTrue(any(
            "without depending on its producer research" in error
            for error in validate_build_workflow(data)
        ))

    def test_unknown_fields_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["extra"] = True
        self.assertTrue(any(
            "unsupported field extra" in error
            for error in validate_build_workflow(data)
        ))

        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["extra"] = True
        self.assertTrue(any(
            "unsupported field extra" in error
            for error in validate_build_workflow(data)
        ))

        data = copy.deepcopy(EXAMPLE)
        data[17] = "non-string Python mapping key"
        self.assertTrue(any(
            "unsupported field 17" in error
            for error in validate_build_workflow(data)
        ))

    def test_malformed_enums_do_not_raise(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][0]["role"] = []
        self.assertTrue(validate_build_workflow(data))

        data = copy.deepcopy(EXAMPLE)
        data["privacy"]["input_mode"] = []
        self.assertTrue(validate_build_workflow(data))

    def test_boolean_budget_is_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["budget"]["max_stages"] = True
        self.assertTrue(any(
            "non-negative integer" in error
            for error in validate_build_workflow(data)
        ))

    def test_shared_plan_golden_vector(self):
        golden = json.loads(
            (ROOT / "examples/upbe-build-plan-0.1.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(build_workflow_plan(EXAMPLE), golden)

    def test_plan_digest_is_deterministic_and_64_hex(self):
        digest = build_plan_digest(EXAMPLE)
        self.assertEqual(digest, build_plan_digest(copy.deepcopy(EXAMPLE)))
        self.assertEqual(len(digest), 64)
        self.assertTrue(all(char in "0123456789abcdef" for char in digest))
        expected = (ROOT / "examples/upbe-build-plan-0.1.sha256").read_text(encoding="ascii").strip()
        self.assertEqual(digest, expected)

    def test_canonical_json_rejects_floats_and_surrogates(self):
        with self.assertRaises(ValueError):
            canonical_plan_json({"unsafe": 1.5})
        with self.assertRaises(ValueError):
            canonical_plan_json({"unsafe": "\ud800"})
        with self.assertRaises(ValueError):
            canonical_plan_json({"é": 1})

    def test_missing_required_scopes_is_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["stages"][0].pop("required_scopes")
        self.assertTrue(any(
            "required_scopes" in error
            for error in validate_build_workflow(data)
        ))


if __name__ == "__main__":
    unittest.main()
