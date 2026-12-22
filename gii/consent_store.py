"""SQLite-backed consent replay and revocation state.

This is a durable single-host reference store. SQLite transactions and a
UNIQUE constraint coordinate multiple connections/processes sharing one local
database file. It is not a distributed database or a complete authorization
service.
"""
from __future__ import annotations

from pathlib import Path
from contextlib import closing
import sqlite3
from typing import Literal


ReservationResult = Literal["reserved", "replayed", "revoked"]


class SQLiteConsentStateStore:
    """Persist consent revocations and owner-scoped operation reservations.

    Use a local filesystem with reliable SQLite locking. Do not place this
    database on an arbitrary network filesystem. Protect the database and its
    WAL/SHM files with operating-system permissions and encrypted storage.
    """

    def __init__(self, database_path: str | Path, *, timeout: float = 10.0):
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("a file-backed database is required for durable state")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.timeout = timeout
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=self.timeout,
            isolation_level=None,
        )
        connection.execute(f"PRAGMA busy_timeout = {int(self.timeout * 1000)}")
        connection.execute("PRAGMA synchronous = FULL")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS revoked_consents (
                    nonce TEXT PRIMARY KEY,
                    revoked_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS operation_reservations (
                    owner_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    consent_nonce TEXT NOT NULL,
                    reserved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                    PRIMARY KEY (owner_id, operation_id)
                )
                """
            )

    def revoke_consent(self, nonce: str, *, revoked_at: str) -> None:
        if not isinstance(nonce, str) or not nonce.strip():
            raise ValueError("nonce must be a non-empty string")
        if not isinstance(revoked_at, str) or not revoked_at.strip():
            raise ValueError("revoked_at must be a non-empty string")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT OR IGNORE INTO revoked_consents(nonce, revoked_at) VALUES (?, ?)",
                (nonce, revoked_at),
            )
            connection.commit()

    def is_revoked(self, nonce: str) -> bool:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT 1 FROM revoked_consents WHERE nonce = ?",
                (nonce,),
            ).fetchone()
        return row is not None

    def reserve_if_active(
        self,
        *,
        owner_id: str,
        operation_id: str,
        consent_nonce: str,
    ) -> ReservationResult:
        """Atomically reject revoked consent or reserve a unique operation."""
        for name, value in (
            ("owner_id", owner_id),
            ("operation_id", operation_id),
            ("consent_nonce", consent_nonce),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            revoked = connection.execute(
                "SELECT 1 FROM revoked_consents WHERE nonce = ?",
                (consent_nonce,),
            ).fetchone()
            if revoked is not None:
                connection.rollback()
                return "revoked"
            try:
                connection.execute(
                    """
                    INSERT INTO operation_reservations
                        (owner_id, operation_id, consent_nonce)
                    VALUES (?, ?, ?)
                    """,
                    (owner_id, operation_id, consent_nonce),
                )
            except sqlite3.IntegrityError:
                connection.rollback()
                return "replayed"
            connection.commit()
            return "reserved"
