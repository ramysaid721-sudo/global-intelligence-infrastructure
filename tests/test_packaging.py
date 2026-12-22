import tempfile
import unittest
from pathlib import Path

from gii.packaging import build_artifact_records, verify_artifact_records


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

    def test_rejects_nul_and_unsupported_path_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_artifact_records(tmp, ["bad\\x00name"])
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


if __name__ == "__main__":
    unittest.main()
