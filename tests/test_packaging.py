import tempfile
import unittest
from pathlib import Path

from gii.packaging import build_artifact_records, verify_artifact_records, assemble_project_manifest, build_project_manifest


class GPPArtifactPackagingTests(unittest.TestCase):
    def test_builds_sha256_and_size_for_selected_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_bytes(b"hello")
            records = build_artifact_records(root, ["README.md"])
            self.assertEqual(records[0]["size_bytes"], 5)
            self.assertEqual(len(records[0]["sha256"]), 64)
            self.assertEqual(records[0]["media_type"], "text/markdown")

    def test_verifies_unchanged_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_bytes(b"abc")
            records = build_artifact_records(root, ["a.txt"])
            self.assertEqual(verify_artifact_records(root, records), [])

    def test_detects_modified_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "a.txt"
            path.write_bytes(b"abc")
            records = build_artifact_records(root, ["a.txt"])
            path.write_bytes(b"changed")
            self.assertTrue(verify_artifact_records(root, records))

    def test_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, ["../outside.txt"])

    def test_rejects_absolute_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, ["/etc/passwd"])

    def test_rejects_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("x")
            with self.assertRaises(ValueError):
                build_artifact_records(root, ["a.txt", "a.txt"])

    def test_rejects_a_single_string_instead_of_path_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, "README.md")

    def test_rejects_unsupported_path_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, ["bad?name"])
    def test_rejects_non_string_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, [None])

    def test_rejects_missing_project_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(Path(tmp) / "missing", ["a.txt"])

    def test_rejects_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, ["missing.txt"])

    def test_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            outside = Path(tmp) / "outside.txt"
            outside.write_text("secret")
            (root / "escape.txt").symlink_to(outside)
            with self.assertRaises(ValueError):
                build_artifact_records(root, ["escape.txt"])


    def test_assembles_manifest_from_metadata_and_artifact_records(self):
        metadata = {
            "project_id": "urn:gii:project:test",
            "title": "Test project",
            "description": "Manifest assembly test",
            "license": "Apache-2.0",
            "visibility": "private",
            "created_by_node_id": "urn:gii:node:test",
            "publication_policy": {"human_approval_required": True, "allow_public_release": False},
        }
        artifact = {"path": "README.md", "media_type": "text/markdown", "sha256": "a" * 64, "size_bytes": 5}
        manifest = assemble_project_manifest(metadata, [artifact])
        self.assertEqual(manifest["artifacts"], [artifact])
        self.assertEqual(manifest["provenance"]["created_by_node_id"], metadata["created_by_node_id"])

    def test_builds_manifest_from_real_file_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_bytes(b"hello")
            metadata = {
                "project_id": "urn:gii:project:built",
                "title": "Built project",
                "description": "Created from files",
                "license": "Apache-2.0",
                "visibility": "private",
                "created_by_node_id": "urn:gii:node:builder",
                "publication_policy": {"human_approval_required": True, "allow_public_release": False},
            }
            manifest = build_project_manifest(root, metadata, ["README.md"])
            self.assertEqual(verify_artifact_records(root, manifest["artifacts"]), [])
            self.assertEqual(manifest["artifacts"][0]["size_bytes"], 5)

    def test_manifest_builder_rejects_public_without_explicit_permission(self):
        metadata = {
            "project_id": "urn:gii:project:public",
            "title": "Public project",
            "description": "Must require public release permission",
            "license": "Apache-2.0",
            "visibility": "public",
            "created_by_node_id": "urn:gii:node:builder",
            "publication_policy": {"human_approval_required": True, "allow_public_release": False},
        }
        artifact = {"path": "README.md", "media_type": "text/markdown", "sha256": "a" * 64, "size_bytes": 5}
        with self.assertRaises(ValueError):
            assemble_project_manifest(metadata, [artifact])

    def test_manifest_builder_rejects_empty_artifact_list(self):
        with self.assertRaises(ValueError):
            assemble_project_manifest({}, [])


if __name__ == "__main__":
    unittest.main()
