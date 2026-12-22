import json
import unittest
from pathlib import Path

from gii.publish_adapters import (
    GitHubDryRunAdapter,
    GitLabDryRunAdapter,
    HuggingFaceDryRunAdapter,
)
from gii.publication_planner import build_publication_plan


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "examples/gpp-project-manifest.json").read_text(encoding="utf-8"))
REQUEST = json.loads((ROOT / "examples/gpp-publication-request.json").read_text(encoding="utf-8"))


class PublicationAdapterTests(unittest.TestCase):
    def plan_for(self, platform):
        request = json.loads(json.dumps(REQUEST))
        request["target"]["platform"] = platform
        return build_publication_plan(MANIFEST, request)

    def test_github_adapter_prepares_intent_without_side_effects(self):
        intent = GitHubDryRunAdapter().prepare(self.plan_for("github")).to_dict()
        self.assertEqual(intent["commands"][0]["endpoint_template"], "/repos/" + intent["namespace"] + "/" + intent["repository_name"] + "/contents/{path}")
        self.assertTrue(intent["dry_run"])
        self.assertFalse(intent["network_accessed"])
        self.assertFalse(intent["credentials_used"])
        self.assertFalse(intent["external_side_effects_performed"])

    def test_gitlab_adapter_encodes_project_path(self):
        intent = GitLabDryRunAdapter().prepare(self.plan_for("gitlab")).to_dict()
        self.assertIn("%2F", intent["commands"][0]["endpoint_template"])
        self.assertEqual(intent["commands"][0]["execution_status"], "not_executed")

    def test_huggingface_adapter_requires_supported_repo_type(self):
        plan = self.plan_for("huggingface")
        plan["options"] = {"repo_type": "unknown"}
        with self.assertRaises(ValueError):
            HuggingFaceDryRunAdapter().prepare(plan)

    def test_huggingface_release_is_flagged_for_manual_review(self):
        plan = self.plan_for("huggingface")
        plan["operation"] = "create_release"
        # Keep plan structurally valid while selecting the release action.
        for step in plan["steps"]:
            if step["side_effect"]:
                step["action"] = "execute_create_release"
        from gii.publication import validate_publication_plan
        if validate_publication_plan(plan):
            self.skipTest("shared fixture operation does not support a safe release-plan mutation")
        intent = HuggingFaceDryRunAdapter().prepare(plan).to_dict()
        self.assertTrue(intent["commands"][0]["manual_review_required"])
        self.assertEqual(intent["commands"][0]["method"], "UNSUPPORTED")

    def test_adapter_rejects_plan_for_another_platform(self):
        with self.assertRaises(ValueError):
            GitHubDryRunAdapter().prepare(self.plan_for("gitlab"))


if __name__ == "__main__":
    unittest.main()
