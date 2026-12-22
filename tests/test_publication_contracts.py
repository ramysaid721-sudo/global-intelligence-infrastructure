import json
import unittest
from pathlib import Path

from gii.publication import validate_project_manifest, validate_publication_request


class GPPProjectManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "gpp_version": "1.0",
            "project_id": "urn:gii:project:demo",
            "title": "Demo project",
            "description": "A demonstrator",
            "license": "Apache-2.0",
            "visibility": "private",
            "created_by_node_id": "urn:gii:node:builder",
            "artifacts": [{
                "path": "src/main.py",
                "media_type": "text/x-python",
                "sha256": "a" * 64,
                "size_bytes": 123
            }],
            "provenance": {
                "created_by_node_id": "urn:gii:node:builder",
                "model_ids": ["model-a"],
                "source_task_ids": ["task-a"]
            },
            "publication_policy": {
                "human_approval_required": True,
                "allow_public_release": False
            }
        }

    def test_valid_project_manifest(self):
        self.assertEqual(validate_project_manifest(self.manifest), [])

    def test_shared_project_manifest_example(self):
        path = Path(__file__).parents[1] / "examples" / "gpp-project-manifest.json"
        self.assertEqual(validate_project_manifest(json.loads(path.read_text())), [])

    def test_rejects_unknown_contract_version(self):
        self.manifest["gpp_version"] = "2.0"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_empty_artifacts(self):
        self.manifest["artifacts"] = []
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_absolute_artifact_path(self):
        self.manifest["artifacts"][0]["path"] = "/etc/passwd"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_parent_directory_traversal(self):
        self.manifest["artifacts"][0]["path"] = "src/../../secret.txt"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_duplicate_artifact_paths(self):
        self.manifest["artifacts"].append(dict(self.manifest["artifacts"][0]))
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_malformed_digest(self):
        self.manifest["artifacts"][0]["sha256"] = "xyz"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_unsafe_integer_size(self):
        self.manifest["artifacts"][0]["size_bytes"] = 9007199254740992
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_boolean_size(self):
        self.manifest["artifacts"][0]["size_bytes"] = True
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_secret_fields_in_project_manifest(self):
        self.manifest["metadata"] = {"api_key": "not-allowed"}
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_public_visibility_without_public_release_permission(self):
        self.manifest["visibility"] = "public"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_rejects_provenance_creator_mismatch(self):
        self.manifest["provenance"]["created_by_node_id"] = "urn:gii:node:other"
        self.assertTrue(validate_project_manifest(self.manifest))

    def test_requires_human_approval_policy(self):
        self.manifest["publication_policy"]["human_approval_required"] = False
        self.assertTrue(validate_project_manifest(self.manifest))


class GPPPublicationRequestTests(unittest.TestCase):
    def setUp(self):
        self.request = {
            "gpp_version": "1.0",
            "publication_id": "pub-001",
            "idempotency_key": "publish-001",
            "project_id": "urn:gii:project:demo",
            "requested_by_node_id": "urn:gii:node:builder",
            "target": {
                "platform": "github",
                "operation": "create_repository",
                "repository_name": "demo-project",
                "visibility": "private"
            },
            "approval": {"required": True, "status": "pending"},
            "execution_authorized": False
        }

    def test_valid_publication_proposal(self):
        self.assertEqual(validate_publication_request(self.request), [])

    def test_shared_publication_request_example(self):
        path = Path(__file__).parents[1] / "examples" / "gpp-publication-request.json"
        self.assertEqual(validate_publication_request(json.loads(path.read_text())), [])

    def test_rejects_unknown_platform(self):
        self.request["target"]["platform"] = "unknown"
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_unknown_operation(self):
        self.request["target"]["operation"] = "merge_main"
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_approval_not_pending(self):
        self.request["approval"]["status"] = "approved"
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_execution_authorized_proposal(self):
        self.request["execution_authorized"] = True
        self.assertTrue(validate_publication_request(self.request))


    def test_rejects_directory_and_windows_separator_paths(self):
        for bad_path in ("folder/", "folder\\secret.txt"):
            manifest = deepcopy(self.manifest)
            manifest["artifacts"][0]["path"] = bad_path
            self.assertTrue(validate_project_manifest(manifest))

    def test_requires_operation_specific_target_options(self):
        cases = [
            ("create_branch", {"branch_name": "feature"}),
            ("commit_files", {"branch_name": "feature", "commit_message": "Add files"}),
            ("open_pull_request", {"head_branch": "feature", "base_branch": "main", "title": "Improve project"}),
            ("create_release", {"tag_name": "v1.0.0", "release_title": "First release"}),
            ("update_existing_project", {"branch_name": "feature", "commit_message": "Update project"}),
        ]
        for operation, options in cases:
            request = deepcopy(self.request)
            request["target"]["operation"] = operation
            self.assertTrue(validate_publication_request(request))
            request["target"]["options"] = options
            self.assertEqual(validate_publication_request(request), [])

    def test_requires_target_namespace(self):
        request = deepcopy(self.request)
        del request["target"]["namespace"]
        self.assertTrue(validate_publication_request(request))

    def test_rejects_embedded_credentials(self):
        self.request["access_token"] = "never-store-this"
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_nested_access_tokens(self):
        self.request["target"]["token"] = "hidden"
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_nested_secret_fields(self):
        self.request["target"]["credentials"] = {"token": "hidden"}
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_unhashable_target_enums_without_crashing(self):
        self.request["target"]["platform"] = []
        self.assertTrue(validate_publication_request(self.request))

    def test_rejects_missing_idempotency_key(self):
        del self.request["idempotency_key"]
        self.assertTrue(validate_publication_request(self.request))


if __name__ == "__main__":
    unittest.main()
