import copy
import json
import unittest
from pathlib import Path
from gii.build import build_workflow_plan, validate_build_workflow

ROOT=Path(__file__).resolve().parents[1]
EXAMPLE=json.loads((ROOT/"examples/upbe-build-workflow-0.1.json").read_text(encoding="utf-8"))

class UPBEWorkflowTests(unittest.TestCase):
    def test_example_is_valid(self): self.assertEqual(validate_build_workflow(EXAMPLE),[])
    def test_parallel_layers_and_non_execution(self):
        plan=build_workflow_plan(EXAMPLE)
        self.assertEqual(plan["parallel_layers"][0],["architecture","research"])
        self.assertEqual(plan["parallel_layers"][1],["implementation","security_review"])
        self.assertTrue(plan["plan_only"]); self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["external_side_effects_performed"])
    def test_unknown_dependency_rejected(self):
        data=copy.deepcopy(EXAMPLE); data["stages"][0]["depends_on"]=["missing"]
        self.assertTrue(any("unknown stage" in e for e in validate_build_workflow(data)))
    def test_cycle_rejected(self):
        data=copy.deepcopy(EXAMPLE); data["stages"][0]["depends_on"]=["verification"]
        self.assertTrue(any("cycle" in e for e in validate_build_workflow(data)))
    def test_side_effect_and_review_gates(self):
        data=copy.deepcopy(EXAMPLE); data["stages"][0]["side_effect"]=True
        self.assertTrue(any("side_effect" in e for e in validate_build_workflow(data)))
        data=copy.deepcopy(EXAMPLE); data["stages"][0]["requires_human_review"]=False
        self.assertTrue(any("requires_human_review" in e for e in validate_build_workflow(data)))
    def test_budget_and_privacy(self):
        data=copy.deepcopy(EXAMPLE); data["budget"]["max_stages"]=2
        self.assertTrue(any("exceeds" in e for e in validate_build_workflow(data)))
        data=copy.deepcopy(EXAMPLE); data["privacy"]["private_data_shared_by_default"]=True
        self.assertTrue(any("private_data_shared_by_default" in e for e in validate_build_workflow(data)))
    def test_secret_fields_rejected(self):
        data=copy.deepcopy(EXAMPLE); data["metadata"]={"api_key":"not-stored"}
        self.assertTrue(any("secret fields" in e for e in validate_build_workflow(data)))
    def test_duplicate_ids_and_outputs_rejected(self):
        data=copy.deepcopy(EXAMPLE); data["stages"][1]["stage_id"]=data["stages"][0]["stage_id"]
        self.assertTrue(any("duplicate stage_id" in e for e in validate_build_workflow(data)))
        data=copy.deepcopy(EXAMPLE); data["stages"][1]["output_artifact_refs"]=data["stages"][0]["output_artifact_refs"]
        self.assertTrue(any("duplicate output artifact" in e for e in validate_build_workflow(data)))

if __name__=="__main__": unittest.main()
