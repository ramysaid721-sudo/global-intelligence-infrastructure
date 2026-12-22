"""Reference cryptographic consent envelopes.

This module provides HMAC-SHA256 integrity/authenticity for consent envelopes
when the signing key is held by a trusted owner-side service. It is NOT an
identity provider, key-management system, durable replay database, or
production authorization boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import secrets
from threading import Lock
from typing import Iterable

from .consent_store import SQLiteConsentStateStore


class ConsentVerificationError(PermissionError):
    """Raised when a signed consent envelope cannot authorize an operation."""


@dataclass(frozen=True)
class SignedConsent:
    owner_id: str
    subject_id: str
    scopes: tuple[str, ...]
    expires_at: str
    nonce: str
    signature: str


def _canonical_payload(
    owner_id: str,
    subject_id: str,
    scopes: Iterable[str],
    expires_at: str,
    nonce: str,
) -> bytes:
    payload = {
        "owner_id": owner_id,
        "subject_id": subject_id,
        "scopes": sorted(set(scopes)),
        "expires_at": expires_at,
        "nonce": nonce,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sign_consent(
    *,
    key: bytes,
    owner_id: str,
    subject_id: str,
    scopes: Iterable[str],
    expires_at: datetime,
    nonce: str | None = None,
) -> SignedConsent:
    """Create a signed envelope; caller must obtain owner approval out of band."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("HMAC key must contain at least 32 bytes")
    if not isinstance(owner_id, str) or not owner_id.strip():
        raise ValueError("owner_id must be a non-empty string")
    if not isinstance(subject_id, str) or not subject_id.strip():
        raise ValueError("subject_id must be a non-empty string")
    try:
        raw_scopes = tuple(scopes)
    except TypeError as exc:
        raise ValueError("scopes must be an iterable of strings") from exc
    if not raw_scopes or not all(isinstance(s, str) and s.strip() for s in raw_scopes):
        raise ValueError("at least one non-empty string scope is required")
    normalized_scopes = tuple(sorted(set(raw_scopes)))
    if not isinstance(expires_at, datetime) or expires_at.tzinfo is None or expires_at.utcoffset() is None:
        raise ValueError("expires_at must be a timezone-aware datetime")
    expiry = expires_at.astimezone(timezone.utc).isoformat()
    token_nonce = secrets.token_hex(16) if nonce is None else nonce
    if not isinstance(token_nonce, str) or not token_nonce.strip():
        raise ValueError("nonce must be a non-empty string")
    payload = _canonical_payload(owner_id, subject_id, normalized_scopes, expiry, token_nonce)
    signature = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return SignedConsent(owner_id, subject_id, normalized_scopes, expiry, token_nonce, signature)


class ConsentVerifier:
    """Verify signed consent against an already-authenticated owner identity.

    Replay tracking is in-memory and therefore resets on process restart. A
    production deployment must replace it with a durable atomic store.
    """

    def __init__(self, key: bytes, *, state_store: SQLiteConsentStateStore | None = None):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("HMAC key must contain at least 32 bytes")
        self._key = key
        self._state_store = state_store
        self._used_operations: set[tuple[str, str]] = set()
        self._replay_lock = Lock()

    def verify(
        self,
        envelope: SignedConsent,
        *,
        authenticated_owner_id: str,
        subject_id: str,
        scope: str,
        operation_id: str,
        now: datetime | None = None,
    ) -> None:
        if not isinstance(envelope, SignedConsent):
            raise ConsentVerificationError("invalid consent envelope")
        if not all(isinstance(v, str) and v.strip() for v in (
            envelope.owner_id, envelope.subject_id, envelope.expires_at,
            envelope.nonce, envelope.signature, authenticated_owner_id,
            subject_id, scope, operation_id
        )):
            raise ConsentVerificationError("consent and operation fields must be non-empty strings")
        if not isinstance(envelope.scopes, (tuple, list)) or not envelope.scopes or not all(
            isinstance(item, str) and item.strip() for item in envelope.scopes
        ):
            raise ConsentVerificationError("consent scopes must be non-empty strings")
        if not hmac.compare_digest(envelope.owner_id, authenticated_owner_id):
            raise ConsentVerificationError("authenticated owner mismatch")
        try:
            expiry = datetime.fromisoformat(envelope.expires_at)
        except (TypeError, ValueError) as exc:
            raise ConsentVerificationError("invalid consent expiry") from exc
        if expiry.tzinfo is None or expiry.utcoffset() is None:
            raise ConsentVerificationError("consent expiry must be timezone-aware")
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        if current.astimezone(timezone.utc) >= expiry.astimezone(timezone.utc):
            raise ConsentVerificationError("consent expired")
        if envelope.subject_id != subject_id:
            raise ConsentVerificationError("consent subject mismatch")
        if scope not in envelope.scopes:
            raise ConsentVerificationError("scope not granted")
        payload = _canonical_payload(
            envelope.owner_id, envelope.subject_id, envelope.scopes,
            envelope.expires_at, envelope.nonce,
        )
        expected = hmac.new(self._key, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, envelope.signature):
            raise ConsentVerificationError("invalid consent signature")
        # Operation IDs are owner-scoped, not nonce-scoped: issuing a fresh
        # envelope must not make the same operation executable a second time.
        if self._state_store is not None:
            result = self._state_store.reserve_if_active(
                owner_id=authenticated_owner_id,
                operation_id=operation_id,
                consent_nonce=envelope.nonce,
            )
            if result == "revoked":
                raise ConsentVerificationError("consent revoked")
            if result == "replayed":
                raise ConsentVerificationError("operation replay detected")
            if result != "reserved":
                raise ConsentVerificationError("consent state reservation failed")
            return
        replay_key = (authenticated_owner_id, operation_id)
        # Atomic only within this process; production needs a durable store.
        with self._replay_lock:
            if replay_key in self._used_operations:
                raise ConsentVerificationError("operation replay detected")
            self._used_operations.add(replay_key)
