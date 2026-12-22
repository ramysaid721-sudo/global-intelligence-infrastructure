import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gii.consent_store import SQLiteConsentStateStore


class SQLiteConsentStateStoreTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.path = Path(self.tempdir.name) / "consent-state.sqlite3"
        self.store = SQLiteConsentStateStore(self.path)

    def test_reservation_persists_after_reopen(self):
        self.assertEqual(
            self.store.reserve_if_active(
                owner_id="owner", operation_id="op-1", consent_nonce="nonce-1"
            ),
            "reserved",
        )
        reopened = SQLiteConsentStateStore(self.path)
        self.assertEqual(
            reopened.reserve_if_active(
                owner_id="owner", operation_id="op-1", consent_nonce="nonce-2"
            ),
            "replayed",
        )

    def test_revocation_persists_and_blocks_reservation(self):
        self.store.revoke_consent("nonce-revoked", revoked_at="2030-01-01T00:00:00Z")
        reopened = SQLiteConsentStateStore(self.path)
        self.assertTrue(reopened.is_revoked("nonce-revoked"))
        self.assertEqual(
            reopened.reserve_if_active(
                owner_id="owner", operation_id="op-2", consent_nonce="nonce-revoked"
            ),
            "revoked",
        )

    def test_revocation_is_monotonic(self):
        self.store.revoke_consent("nonce-1", revoked_at="2030-01-01T00:00:00Z")
        self.store.revoke_consent("nonce-1", revoked_at="2030-01-02T00:00:00Z")
        self.assertTrue(self.store.is_revoked("nonce-1"))

    def test_concurrent_reservation_across_store_instances_is_unique(self):
        stores = [SQLiteConsentStateStore(self.path) for _ in range(8)]

        def reserve(index):
            return stores[index % len(stores)].reserve_if_active(
                owner_id="owner", operation_id="shared-operation", consent_nonce="nonce"
            )

        with ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(reserve, range(64)))
        self.assertEqual(results.count("reserved"), 1)
        self.assertEqual(results.count("replayed"), 63)

    def test_operation_ids_are_scoped_by_owner(self):
        self.assertEqual(
            self.store.reserve_if_active(
                owner_id="owner-a", operation_id="same-id", consent_nonce="nonce-a"
            ),
            "reserved",
        )
        self.assertEqual(
            self.store.reserve_if_active(
                owner_id="owner-b", operation_id="same-id", consent_nonce="nonce-b"
            ),
            "reserved",
        )

    def test_operation_lifecycle_and_result_reference_persist(self):
        self.store.reserve_if_active(
            owner_id="owner", operation_id="op-lifecycle", consent_nonce="nonce"
        )
        self.store.transition_operation(
            owner_id="owner", operation_id="op-lifecycle", new_status="running"
        )
        self.store.transition_operation(
            owner_id="owner", operation_id="op-lifecycle",
            new_status="completed", result_ref="result://record-1"
        )
        reopened = SQLiteConsentStateStore(self.path)
        state = reopened.get_operation(owner_id="owner", operation_id="op-lifecycle")
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["result_ref"], "result://record-1")

    def test_terminal_operation_cannot_be_restarted(self):
        self.store.reserve_if_active(
            owner_id="owner", operation_id="op-terminal", consent_nonce="nonce"
        )
        self.store.transition_operation(
            owner_id="owner", operation_id="op-terminal", new_status="failed"
        )
        with self.assertRaises(ValueError):
            self.store.transition_operation(
                owner_id="owner", operation_id="op-terminal", new_status="running"
            )

    def test_transition_requires_existing_reservation(self):
        with self.assertRaises(KeyError):
            self.store.transition_operation(
                owner_id="owner", operation_id="missing", new_status="running"
            )

    def test_memory_database_is_rejected(self):
        with self.assertRaises(ValueError):
            SQLiteConsentStateStore(":memory:")

    def test_empty_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.reserve_if_active(
                owner_id=" ", operation_id="op", consent_nonce="nonce"
            )


if __name__ == "__main__":
    unittest.main()
