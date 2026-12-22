import copy,json,unittest
from pathlib import Path
from gii.build import build_workflow_plan,validate_build_workflow
ROOT=Path(__file__).resolve().parents[1]
EXAMPLE=json.loads((ROOT/"examples/upbe-build-workflow-0.1.json").read_text(encoding="utf-8"))
class UPBEWorkflowTests(unittest.TestCase):
 def test_example_valid(self): self.assertEqual(validate_build_workflow(EXAMPLE),[])
 def test_parallel_plan_is_non_executable(self):
  p=build_workflow_plan(EXAMPLE);self.assertEqual(p["parallel_layers"][0],["architecture","research"]);self.assertEqual(p["parallel_layers"][1],["implementation","security_review"]);self.assertTrue(p["plan_only"]);self.assertFalse(p["execution_authorized"]);self.assertFalse(p["external_side_effects_performed"])
 def test_unknown_dependency(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["depends_on"]=["missing"];self.assertTrue(any("unknown stage" in x for x in validate_build_workflow(d)))
 def test_cycle(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["depends_on"]=["verification"];self.assertTrue(any("cycle" in x for x in validate_build_workflow(d)))
 def test_side_effect_and_review(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["side_effect"]=True;self.assertTrue(validate_build_workflow(d))
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["requires_human_review"]=False;self.assertTrue(validate_build_workflow(d))
 def test_budget_and_privacy(self):
  d=copy.deepcopy(EXAMPLE);d["budget"]["max_stages"]=2;self.assertTrue(any("exceeds" in x for x in validate_build_workflow(d)))
  d=copy.deepcopy(EXAMPLE);d["privacy"]["private_data_shared_by_default"]=True;self.assertTrue(validate_build_workflow(d))
 def test_secret_keys(self):
  d=copy.deepcopy(EXAMPLE);d["metadata"]={"api_key":"x"};self.assertTrue(any("secret fields" in x for x in validate_build_workflow(d)))
 def test_duplicate_ids_and_outputs(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][1]["stage_id"]=d["stages"][0]["stage_id"];self.assertTrue(any("duplicate stage_id" in x for x in validate_build_workflow(d)))
  d=copy.deepcopy(EXAMPLE);d["stages"][1]["output_artifact_refs"]=d["stages"][0]["output_artifact_refs"];self.assertTrue(any("duplicate output artifact" in x for x in validate_build_workflow(d)))
 def test_artifact_consumer_requires_producer_ancestor(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][2]["depends_on"]=["architecture"];self.assertTrue(any("without depending on its producer research" in x for x in validate_build_workflow(d)))
 def test_unknown_fields_rejected(self):
  d=copy.deepcopy(EXAMPLE);d["extra"]=True;self.assertTrue(any("unsupported field extra" in x for x in validate_build_workflow(d)))
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["extra"]=True;self.assertTrue(any("unsupported field extra" in x for x in validate_build_workflow(d)))
 def test_malformed_enums_do_not_raise(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][0]["role"]=[];self.assertTrue(validate_build_workflow(d))
  d=copy.deepcopy(EXAMPLE);d["privacy"]["input_mode"]=[];self.assertTrue(validate_build_workflow(d))
 def test_boolean_budget_is_rejected(self):
  d=copy.deepcopy(EXAMPLE);d["budget"]["max_stages"]=True;self.assertTrue(any("non-negative integer" in x for x in validate_build_workflow(d)))
 def test_shared_plan_golden_vector(self):
  golden=json.loads((ROOT/"examples/upbe-build-plan-0.1.json").read_text(encoding="utf-8"))
  self.assertEqual(build_workflow_plan(EXAMPLE),golden)
 def test_missing_required_scopes_is_rejected(self):
  d=copy.deepcopy(EXAMPLE);d["stages"][0].pop("required_scopes")
  self.assertTrue(any("required_scopes" in x for x in validate_build_workflow(d)))
if __name__=="__main__":unittest.main()
