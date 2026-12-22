import unittest

from gii.publication import validate_publication_receipt


class GPPPublicationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.receipt = {
            "gpp_version": "1.0",
            "publication_id": "pub-001",
            "idempotency_key": "publish-001",
            "platform": "github",
            "operation": "create_repository",
            "status": "succeeded",
            "actor_id": "github-app-installation:demo",
            "completed_at": "2026-12-22T12:30:00Z",
            "repository_url": "https://github.com/example/project",
            "revision_id": "a" * 40,
            "approval_ref": "approval-001",
            "artifacts": [{"path": "README.md", "sha256": "b" * 64}]
        }

    def test_valid_success_receipt(self):
        self.assertEqual(validate_publication_receipt(self.receipt), [])

    def test_failed_receipt_does_not_require_remote_revision(self):
        failed = {key: value for key, value in self.receipt.items() if key not in {"repository_url", "revision_id", "approval_ref"}}
        failed["status"] = "failed"
        self.assertEqual(validate_publication_receipt(failed), [])

    def test_success_requires_approval_and_revision_references(self):
        del self.receipt["approval_ref"]
        del self.receipt["revision_id"]
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_rejects_impossible_calendar_timestamp(self):
        self.receipt["completed_at"] = "2026-02-30T12:30:00Z"
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_requires_artifact_list(self):
        del self.receipt["artifacts"]
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_rejects_invalid_timestamp(self):
        self.receipt["completed_at"] = "2026-12-22 12:30:00Z"
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_rejects_unsafe_artifact_path(self):
        self.receipt["artifacts"][0]["path"] = "../private"
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_rejects_unknown_status(self):
        self.receipt["status"] = "published-ish"
        self.assertTrue(validate_publication_receipt(self.receipt))

    def test_rejects_secret_fields(self):
        self.receipt["metadata"] = {"token": "do-not-store"}
        self.assertTrue(validate_publication_receipt(self.receipt))


if __name__ == "__main__":
    unittest.main()
