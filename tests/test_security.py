import unittest
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from gii.consent_store import SQLiteConsentStateStore
from gii.security import (
    ConsentVerificationError,
    ConsentVerifier,
    sign_consent,
)


class SignedConsentTests(unittest.TestCase):
    def setUp(self):
        self.key = b"k" * 32
        self.now = datetime(2030, 1, 1, tzinfo=timezone.utc)
        self.envelope = sign_consent(
            key=self.key,
            owner_id="owner-1",
            subject_id="agent-1",
            scopes=["research:read", "research:execute"],
            expires_at=self.now + timedelta(hours=1),
            nonce="nonce-unique-1",
        )
        self.verifier = ConsentVerifier(self.key)

    def test_valid_consent_is_accepted(self):
        self.verifier.verify(
            self.envelope,
            authenticated_owner_id="owner-1",
            subject_id="agent-1",
            scope="research:read",
            operation_id="op-1",
            now=self.now,
        )

    def test_owner_must_match_authenticated_identity(self):
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(
                self.envelope,
                authenticated_owner_id="attacker",
                subject_id="agent-1",
                scope="research:read",
                operation_id="op-1",
                now=self.now,
            )

    def test_subject_and_scope_are_bound(self):
        for subject, scope in [("agent-2", "research:read"), ("agent-1", "admin")]:
            with self.subTest(subject=subject, scope=scope):
                with self.assertRaises(ConsentVerificationError):
                    self.verifier.verify(
                        self.envelope,
                        authenticated_owner_id="owner-1",
                        subject_id=subject,
                        scope=scope,
                        operation_id="op-1",
                        now=self.now,
                    )

    def test_expired_consent_is_rejected(self):
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(
                self.envelope,
                authenticated_owner_id="owner-1",
                subject_id="agent-1",
                scope="research:read",
                operation_id="op-1",
                now=self.now + timedelta(hours=1),
            )

    def test_tampered_envelope_is_rejected(self):
        tampered = replace(self.envelope, scopes=("admin",))
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(
                tampered,
                authenticated_owner_id="owner-1",
                subject_id="agent-1",
                scope="admin",
                operation_id="op-1",
                now=self.now,
            )

    def test_same_operation_cannot_be_replayed(self):
        kwargs = dict(
            authenticated_owner_id="owner-1",
            subject_id="agent-1",
            scope="research:read",
            operation_id="op-1",
            now=self.now,
        )
        self.verifier.verify(self.envelope, **kwargs)
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(self.envelope, **kwargs)

    def test_fresh_nonce_does_not_bypass_operation_replay_guard(self):
        self.verifier.verify(
            self.envelope,
            authenticated_owner_id="owner-1",
            subject_id="agent-1",
            scope="research:read",
            operation_id="op-fixed",
            now=self.now,
        )
        fresh_envelope = sign_consent(
            key=self.key,
            owner_id="owner-1",
            subject_id="agent-1",
            scopes=["research:read"],
            expires_at=self.now + timedelta(hours=1),
            nonce="fresh-nonce",
        )
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(
                fresh_envelope,
                authenticated_owner_id="owner-1",
                subject_id="agent-1",
                scope="research:read",
                operation_id="op-fixed",
                now=self.now,
            )

    def test_concurrent_duplicate_operation_is_reserved_once(self):
        verifier = ConsentVerifier(self.key)

        def attempt(_):
            try:
                verifier.verify(
                    self.envelope,
                    authenticated_owner_id="owner-1",
                    subject_id="agent-1",
                    scope="research:read",
                    operation_id="concurrent-op",
                    now=self.now,
                )
                return "allowed"
            except ConsentVerificationError:
                return "denied"

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(40)))
        self.assertEqual(results.count("allowed"), 1)
        self.assertEqual(results.count("denied"), 39)

    def test_sqlite_store_persists_replay_guard_across_verifier_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.sqlite3"
            first = ConsentVerifier(self.key, state_store=SQLiteConsentStateStore(path))
            kwargs = dict(
                authenticated_owner_id="owner-1", subject_id="agent-1",
                scope="research:read", operation_id="durable-op", now=self.now,
            )
            first.verify(self.envelope, **kwargs)
            second = ConsentVerifier(self.key, state_store=SQLiteConsentStateStore(path))
            with self.assertRaises(ConsentVerificationError):
                second.verify(self.envelope, **kwargs)

    def test_sqlite_store_rejects_revoked_consent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteConsentStateStore(Path(directory) / "state.sqlite3")
            store.revoke_consent(self.envelope.nonce, revoked_at=self.now.isoformat())
            verifier = ConsentVerifier(self.key, state_store=store)
            with self.assertRaises(ConsentVerificationError):
                verifier.verify(
                    self.envelope, authenticated_owner_id="owner-1",
                    subject_id="agent-1", scope="research:read",
                    operation_id="revoked-op", now=self.now,
                )

    def test_different_operations_can_use_same_grant(self):
        for operation_id in ("op-1", "op-2"):
            self.verifier.verify(
                self.envelope,
                authenticated_owner_id="owner-1",
                subject_id="agent-1",
                scope="research:read",
                operation_id=operation_id,
                now=self.now,
            )

    def test_short_key_is_rejected(self):
        with self.assertRaises(ValueError):
            ConsentVerifier(b"short")

    def test_non_string_scopes_are_rejected(self):
        with self.assertRaises(ValueError):
            sign_consent(
                key=self.key,
                owner_id="owner-1",
                subject_id="agent-1",
                scopes=["research:read", 7],
                expires_at=self.now + timedelta(hours=1),
            )

    def test_malformed_signed_envelope_is_rejected_cleanly(self):
        malformed = replace(self.envelope, signature=None)
        with self.assertRaises(ConsentVerificationError):
            self.verifier.verify(
                malformed,
                authenticated_owner_id="owner-1",
                subject_id="agent-1",
                scope="research:read",
                operation_id="op-malformed",
                now=self.now,
            )

    def test_naive_expiry_is_rejected(self):
        with self.assertRaises(ValueError):
            sign_consent(
                key=self.key,
                owner_id="owner-1",
                subject_id="agent-1",
                scopes=["research:read"],
                expires_at=datetime(2030, 1, 2),
            )


if __name__ == "__main__":
    unittest.main()
