"""Small, dependency-free GII reference core. Not a production security boundary."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
import json
import secrets
from typing import Any

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

class AuthorizationError(PermissionError):
    pass

class TaskState(str, Enum):
    DISCOVERED = "DISCOVERED"
    CLASSIFIED = "CLASSIFIED"
    PLANNED = "PLANNED"
    AUTHORIZED = "AUTHORIZED"
    RUNNING = "RUNNING"
    VERIFIED = "VERIFIED"
    RECORDED = "RECORDED"
    SHARED = "SHARED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

_ALLOWED = {
    TaskState.DISCOVERED: {TaskState.CLASSIFIED, TaskState.REJECTED, TaskState.CANCELLED},
    TaskState.CLASSIFIED: {TaskState.PLANNED, TaskState.REJECTED, TaskState.CANCELLED},
    TaskState.PLANNED: {TaskState.AUTHORIZED, TaskState.REJECTED, TaskState.CANCELLED},
    TaskState.AUTHORIZED: {TaskState.RUNNING, TaskState.CANCELLED},
    TaskState.RUNNING: {TaskState.VERIFIED, TaskState.FAILED, TaskState.CANCELLED},
    TaskState.VERIFIED: {TaskState.RECORDED, TaskState.FAILED},
    TaskState.RECORDED: {TaskState.SHARED},
    TaskState.SHARED: set(), TaskState.REJECTED: set(), TaskState.FAILED: set(), TaskState.CANCELLED: set(),
}
_ENGINE_TOKEN = object()

@dataclass
class ConsentGrant:
    owner_id: str
    subject_id: str
    scopes: list[str]
    expires_at: datetime
    grant_id: str = field(default_factory=lambda: secrets.token_hex(16))
    cumulative_budget: int | None = None
    consumed: int = 0
    revoked: bool = False
    def authorize(self, subject_id: str, scope: str, units: int = 1, now: datetime | None = None) -> None:
        now = now or utcnow()
        if self.revoked: raise AuthorizationError("grant revoked")
        if now >= self.expires_at: raise AuthorizationError("grant expired")
        if subject_id != self.subject_id: raise AuthorizationError("subject mismatch")
        if scope not in self.scopes: raise AuthorizationError("scope not granted")
        if not isinstance(units, int) or isinstance(units, bool):
            raise TypeError("units must be an integer")
        if units < 0:
            raise ValueError("units must be non-negative")
        if self.cumulative_budget is not None and self.consumed + units > self.cumulative_budget:
            raise AuthorizationError("cumulative budget exceeded")
        self.consumed += units
    def revoke(self) -> None:
        self.revoked = True

@dataclass
class Task:
    owner_id: str
    title: str
    description: str
    required_scope: str
    task_id: str = field(default_factory=lambda: secrets.token_hex(12))
    state: TaskState = TaskState.DISCOVERED
    grant_id: str | None = None
    history: list[str] = field(default_factory=list)
    def transition(self, new_state: TaskState, *, _authority: object | None = None) -> None:
        engine_managed = {
            TaskState.AUTHORIZED, TaskState.RUNNING, TaskState.VERIFIED,
            TaskState.RECORDED, TaskState.SHARED, TaskState.REJECTED,
            TaskState.FAILED, TaskState.CANCELLED,
        }
        if new_state in engine_managed and _authority is not _ENGINE_TOKEN:
            raise AuthorizationError("this transition must be performed by GIIEngine")
        if new_state not in _ALLOWED[self.state]:
            raise ValueError(f"invalid transition: {self.state} -> {new_state}")
        self.state = new_state
        self.history.append(f"{utcnow().isoformat()}:{new_state.value}")

@dataclass
class EvidenceRecord:
    claim: str
    claim_type: str
    sources: list[str]
    method: str
    limitations: list[str] = field(default_factory=list)
    verification_status: str = "unverified"
    record_id: str = field(default_factory=lambda: secrets.token_hex(12))
    created_at: str = field(default_factory=lambda: utcnow().isoformat())
    def digest(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode()).hexdigest()

class MemoryVault:
    """In-process owner partitioning example; not durable or production-secure."""
    def __init__(self):
        self._records: dict[str, dict[str, Any]] = {}
        self._proposals: dict[str, dict[str, Any]] = {}
    def put(self, owner_id: str, key: str, value: Any, grant: ConsentGrant) -> None:
        if grant.owner_id != owner_id: raise AuthorizationError("owner mismatch")
        grant.authorize(subject_id=owner_id, scope="memory:write")
        self._records.setdefault(owner_id, {})[key] = value
    def get(self, owner_id: str, key: str, grant: ConsentGrant) -> Any:
        if grant.owner_id != owner_id: raise AuthorizationError("owner mismatch")
        grant.authorize(subject_id=owner_id, scope="memory:read")
        return self._records.get(owner_id, {}).get(key)
    def propose(self, owner_id: str, key: str, value: Any) -> str:
        proposal_id = secrets.token_hex(12)
        self._proposals[proposal_id] = {"owner": owner_id, "key": key, "value": value}
        return proposal_id
    def accept(self, owner_id: str, proposal_id: str, grant: ConsentGrant) -> None:
        proposal = self._proposals.get(proposal_id)
        if not proposal or proposal["owner"] != owner_id or grant.owner_id != owner_id:
            raise AuthorizationError("proposal owner mismatch")
        grant.authorize(subject_id=owner_id, scope="memory:write")
        self._records.setdefault(owner_id, {})[proposal["key"]] = proposal["value"]
        del self._proposals[proposal_id]

class GIIEngine:
    def __init__(self):
        self.grants: dict[str, ConsentGrant] = {}
        self.tasks: dict[str, Task] = {}
        self.audit: list[dict[str, str]] = []
        self.evidence_records: dict[str, EvidenceRecord] = {}
        self.evidence_digests: dict[str, str] = {}
        self.task_evidence: dict[str, list[str]] = {}
    def add_grant(self, grant: ConsentGrant) -> None:
        self.grants[grant.grant_id] = grant
        self._audit("grant_created", grant.grant_id)
    def create_task(self, task: Task) -> Task:
        self.tasks[task.task_id] = task
        self._audit("task_created", task.task_id)
        return task
    def plan_task(self, task_id: str) -> Task:
        task = self.tasks[task_id]
        task.transition(TaskState.CLASSIFIED)
        task.transition(TaskState.PLANNED)
        self._audit("task_planned", task_id)
        return task

    def authorize_task(self, task_id: str, grant_id: str, units: int = 1) -> None:
        task = self.tasks[task_id]
        grant = self.grants[grant_id]
        if task.state != TaskState.PLANNED:
            raise ValueError("task must be PLANNED before authorization")
        if grant.owner_id != task.owner_id: raise AuthorizationError("grant owner mismatch")
        grant.authorize(subject_id=task.owner_id, scope=task.required_scope, units=units)
        task.grant_id = grant_id
        task.transition(TaskState.AUTHORIZED, _authority=_ENGINE_TOKEN)
        self._audit("task_authorized", task_id)
    def start_task(self, task_id: str) -> None:
        task = self.tasks[task_id]
        if task.state != TaskState.AUTHORIZED or not task.grant_id:
            raise ValueError("task must be AUTHORIZED before it can start")
        grant = self.grants[task.grant_id]
        if grant.owner_id != task.owner_id: raise AuthorizationError("grant owner mismatch")
        # Revalidate at execution time so expiry/revocation after planning blocks start.
        grant.authorize(subject_id=task.owner_id, scope=task.required_scope, units=0)
        task.transition(TaskState.RUNNING, _authority=_ENGINE_TOKEN)
        self._audit("task_started", task_id)
    def verify_task(self, task_id: str, evidence: EvidenceRecord) -> None:
        task = self.tasks[task_id]
        if task.state != TaskState.RUNNING:
            raise ValueError("task must be RUNNING before verification")
        if not isinstance(evidence, EvidenceRecord):
            raise TypeError("evidence must be an EvidenceRecord")
        if not evidence.claim.strip() or not evidence.claim_type.strip() or not evidence.method.strip():
            raise ValueError("evidence claim, claim_type, and method must be non-empty")
        if not evidence.sources or not all(isinstance(source, str) and source.strip() for source in evidence.sources):
            raise ValueError("verified evidence must include non-empty sources")
        if evidence.verification_status != "verified":
            raise AuthorizationError("evidence must be explicitly marked verified")
        if evidence.record_id in self.evidence_records:
            raise ValueError("evidence record already exists")
        digest = evidence.digest()
        self.evidence_records[evidence.record_id] = evidence
        self.evidence_digests[evidence.record_id] = digest
        self.task_evidence.setdefault(task_id, []).append(evidence.record_id)
        task.transition(TaskState.VERIFIED, _authority=_ENGINE_TOKEN)
        self._audit("task_verified", task_id)

    def verify_evidence_integrity(self, evidence_id: str) -> bool:
        evidence = self.evidence_records.get(evidence_id)
        expected = self.evidence_digests.get(evidence_id)
        return evidence is not None and expected is not None and evidence.digest() == expected

    def record_task(self, task_id: str) -> None:
        task = self.tasks[task_id]
        if task.state != TaskState.VERIFIED:
            raise ValueError("task must be VERIFIED before recording")
        evidence_ids = self.task_evidence.get(task_id, [])
        if not evidence_ids or not all(self.verify_evidence_integrity(item) for item in evidence_ids):
            raise AuthorizationError("task evidence is missing or has changed")
        task.transition(TaskState.RECORDED, _authority=_ENGINE_TOKEN)
        self._audit("task_recorded", task_id)

    def share_task(self, task_id: str, grant_id: str) -> None:
        task = self.tasks[task_id]
        if task.state != TaskState.RECORDED:
            raise ValueError("task must be RECORDED before sharing")
        grant = self.grants[grant_id]
        if grant.owner_id != task.owner_id:
            raise AuthorizationError("grant owner mismatch")
        grant.authorize(subject_id=task.owner_id, scope="task:share", units=1)
        task.transition(TaskState.SHARED, _authority=_ENGINE_TOKEN)
        self._audit("task_shared", task_id)

    def fail_task(self, task_id: str, reason: str) -> None:
        task = self.tasks[task_id]
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("failure reason must be non-empty")
        task.transition(TaskState.FAILED, _authority=_ENGINE_TOKEN)
        reason_digest = sha256(reason.strip().encode()).hexdigest()
        self._audit("task_failed", f"{task_id}:{reason_digest}")

    def cancel_task(self, task_id: str) -> None:
        task = self.tasks[task_id]
        task.transition(TaskState.CANCELLED, _authority=_ENGINE_TOKEN)
        self._audit("task_cancelled", task_id)

    def reject_task(self, task_id: str, reason: str) -> None:
        task = self.tasks[task_id]
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("rejection reason must be non-empty")
        task.transition(TaskState.REJECTED, _authority=_ENGINE_TOKEN)
        reason_digest = sha256(reason.strip().encode()).hexdigest()
        self._audit("task_rejected", f"{task_id}:{reason_digest}")
    def _audit(self, event: str, ref: str) -> None:
        previous = self.audit[-1]["hash"] if self.audit else "0" * 64
        timestamp = utcnow().isoformat()
        digest = sha256(f"{previous}|{timestamp}|{event}|{ref}".encode()).hexdigest()
        self.audit.append({"timestamp": timestamp, "event": event, "ref": ref,
                           "previous_hash": previous, "hash": digest})

    def verify_audit(self) -> bool:
        """Check the in-memory hash chain for accidental or unauthorized edits."""
        previous = "0" * 64
        for record in self.audit:
            if record.get("previous_hash") != previous:
                return False
            expected = sha256(
                f"{previous}|{record.get('timestamp')}|{record.get('event')}|{record.get('ref')}".encode()
            ).hexdigest()
            if record.get("hash") != expected:
                return False
            previous = expected
        return True
