import unittest
from datetime import datetime, timedelta, timezone
from gii.core import (AuthorizationError, ConsentGrant, EvidenceRecord, GIIEngine,
                      MemoryVault, Task, TaskState)

def grant(owner="alice", scopes=None, budget=10, expiry=None):
    return ConsentGrant(owner_id=owner, subject_id=owner, scopes=scopes or ["research:execute", "memory:read", "memory:write"],
                        expires_at=expiry or datetime.now(timezone.utc) + timedelta(hours=1),
                        cumulative_budget=budget)

class ConsentTests(unittest.TestCase):
    def test_scope_required(self):
        with self.assertRaises(AuthorizationError): grant(scopes=["memory:read"]).authorize("alice", "compute:execute")
    def test_expiry(self):
        with self.assertRaises(AuthorizationError): grant(expiry=datetime.now(timezone.utc) - timedelta(seconds=1)).authorize("alice", "memory:read")
    def test_revocation(self):
        g = grant(); g.revoke()
        with self.assertRaises(AuthorizationError): g.authorize("alice", "memory:read")
    def test_subject_mismatch(self):
        with self.assertRaises(AuthorizationError): grant().authorize("bob", "memory:read")
    def test_cumulative_budget(self):
        g = grant(budget=2); g.authorize("alice", "memory:read", 2)
        with self.assertRaises(AuthorizationError): g.authorize("alice", "memory:read", 1)
    def test_negative_units(self):
        with self.assertRaises(ValueError): grant().authorize("alice", "memory:read", -1)
    def test_non_integer_units_are_rejected(self):
        for invalid in (True, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    grant().authorize("alice", "memory:read", invalid)

class TaskTests(unittest.TestCase):
    def test_authorization_gate(self):
        engine = GIIEngine(); task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        with self.assertRaises(AuthorizationError): task.transition(TaskState.RUNNING)
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        engine.add_grant(grant()); engine.authorize_task(task.task_id, next(iter(engine.grants)))
        self.assertEqual(task.state, TaskState.AUTHORIZED)
        engine.start_task(task.task_id)
        self.assertEqual(task.state, TaskState.RUNNING)

    def test_authorized_transition_requires_engine(self):
        task = Task("alice", "r", "d", "research:execute")
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        with self.assertRaises(AuthorizationError):
            task.transition(TaskState.AUTHORIZED)

    def test_verification_recording_and_sharing_require_engine(self):
        task = Task("alice", "r", "d", "research:execute", state=TaskState.RUNNING)
        with self.assertRaises(AuthorizationError):
            task.transition(TaskState.VERIFIED)

        recorded = Task("alice", "r", "d", "research:execute", state=TaskState.VERIFIED)
        with self.assertRaises(AuthorizationError):
            recorded.transition(TaskState.RECORDED)

        shared = Task("alice", "r", "d", "research:execute", state=TaskState.RECORDED)
        with self.assertRaises(AuthorizationError):
            shared.transition(TaskState.SHARED)

        failed = Task("alice", "r", "d", "research:execute", state=TaskState.RUNNING)
        with self.assertRaises(AuthorizationError):
            failed.transition(TaskState.FAILED)

    def test_authorize_wrong_state_does_not_consume_budget(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        g = grant(budget=1); engine.add_grant(g)
        with self.assertRaises(ValueError):
            engine.authorize_task(task.task_id, g.grant_id)
        self.assertEqual(g.consumed, 0)

    def test_revoked_grant_blocks_start(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        g = grant(); engine.add_grant(g)
        engine.authorize_task(task.task_id, g.grant_id)
        g.revoke()
        with self.assertRaises(AuthorizationError):
            engine.start_task(task.task_id)
        self.assertEqual(task.state, TaskState.AUTHORIZED)

    def test_expired_grant_blocks_start(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        g = grant(); engine.add_grant(g)
        engine.authorize_task(task.task_id, g.grant_id)
        g.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        with self.assertRaises(AuthorizationError):
            engine.start_task(task.task_id)
        self.assertEqual(task.state, TaskState.AUTHORIZED)
    def test_owner_mismatch(self):
        engine = GIIEngine(); task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        g = grant(owner="bob"); engine.add_grant(g)
        with self.assertRaises(AuthorizationError): engine.authorize_task(task.task_id, g.grant_id)
    def test_terminal_state(self):
        engine = GIIEngine()
        t = engine.create_task(Task("alice", "r", "d", "research:execute"))
        engine.reject_task(t.task_id, "not in scope")
        with self.assertRaises(ValueError):
            t.transition(TaskState.PLANNED)

    def test_verified_evidence_drives_record_and_consent_gated_share(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        execution_grant = grant(); engine.add_grant(execution_grant)
        engine.authorize_task(task.task_id, execution_grant.grant_id)
        engine.start_task(task.task_id)
        evidence = EvidenceRecord("result", "observation", ["source://paper"], "independent review",
                                  verification_status="verified")
        engine.verify_task(task.task_id, evidence)
        self.assertEqual(task.state, TaskState.VERIFIED)
        self.assertTrue(engine.verify_evidence_integrity(evidence.record_id))
        engine.record_task(task.task_id)
        self.assertEqual(task.state, TaskState.RECORDED)
        share_grant = grant(scopes=["task:share"], budget=1); engine.add_grant(share_grant)
        engine.share_task(task.task_id, share_grant.grant_id)
        self.assertEqual(task.state, TaskState.SHARED)
        self.assertEqual(share_grant.consumed, 1)
        self.assertTrue(engine.verify_audit())

    def test_unverified_evidence_cannot_verify_task(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        execution_grant = grant(); engine.add_grant(execution_grant)
        engine.authorize_task(task.task_id, execution_grant.grant_id); engine.start_task(task.task_id)
        evidence = EvidenceRecord("result", "observation", ["source://paper"], "review")
        with self.assertRaises(AuthorizationError):
            engine.verify_task(task.task_id, evidence)
        self.assertEqual(task.state, TaskState.RUNNING)

    def test_changed_evidence_blocks_recording(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        execution_grant = grant(); engine.add_grant(execution_grant)
        engine.authorize_task(task.task_id, execution_grant.grant_id); engine.start_task(task.task_id)
        evidence = EvidenceRecord("result", "observation", ["source://paper"], "review",
                                  verification_status="verified")
        engine.verify_task(task.task_id, evidence)
        evidence.claim = "altered after verification"
        self.assertFalse(engine.verify_evidence_integrity(evidence.record_id))
        with self.assertRaises(AuthorizationError):
            engine.record_task(task.task_id)

    def test_share_requires_separate_consent_scope(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        execution_grant = grant(); engine.add_grant(execution_grant)
        engine.authorize_task(task.task_id, execution_grant.grant_id); engine.start_task(task.task_id)
        evidence = EvidenceRecord("result", "observation", ["source://paper"], "review",
                                  verification_status="verified")
        engine.verify_task(task.task_id, evidence); engine.record_task(task.task_id)
        wrong_scope = grant(scopes=["research:execute"]); engine.add_grant(wrong_scope)
        with self.assertRaises(AuthorizationError):
            engine.share_task(task.task_id, wrong_scope.grant_id)
        self.assertEqual(task.state, TaskState.RECORDED)
        self.assertEqual(wrong_scope.consumed, 0)

    def test_failure_transition_is_engine_only_and_audited(self):
        engine = GIIEngine()
        task = engine.create_task(Task("alice", "r", "d", "research:execute"))
        task.transition(TaskState.CLASSIFIED); task.transition(TaskState.PLANNED)
        execution_grant = grant(); engine.add_grant(execution_grant)
        engine.authorize_task(task.task_id, execution_grant.grant_id); engine.start_task(task.task_id)
        with self.assertRaises(AuthorizationError):
            task.transition(TaskState.FAILED)
        engine.fail_task(task.task_id, "worker crashed")
        self.assertEqual(task.state, TaskState.FAILED)
        self.assertNotIn("worker crashed", str(engine.audit))
        self.assertTrue(engine.verify_audit())

    def test_cancel_and_reject_transitions_are_engine_only(self):
        engine = GIIEngine()
        cancelled = engine.create_task(Task("alice", "c", "d", "research:execute"))
        rejected = engine.create_task(Task("alice", "r", "d", "research:execute"))
        with self.assertRaises(AuthorizationError):
            cancelled.transition(TaskState.CANCELLED)
        with self.assertRaises(AuthorizationError):
            rejected.transition(TaskState.REJECTED)
        engine.cancel_task(cancelled.task_id)
        engine.reject_task(rejected.task_id, "out of scope")
        self.assertEqual(cancelled.state, TaskState.CANCELLED)
        self.assertEqual(rejected.state, TaskState.REJECTED)

class MemoryTests(unittest.TestCase):
    def test_owner_isolation(self):
        vault = MemoryVault(); ga = grant("alice"); gb = grant("bob")
        vault.put("alice", "secret", "A", ga)
        self.assertIsNone(vault.get("bob", "secret", gb))
    def test_cross_owner_write_denied(self):
        with self.assertRaises(AuthorizationError): MemoryVault().put("bob", "x", "secret", grant("alice"))
    def test_proposal_requires_acceptance(self):
        vault = MemoryVault(); g = grant(); pid = vault.propose("alice", "goal", "new")
        self.assertIsNone(vault.get("alice", "goal", g)); vault.accept("alice", pid, g)
        self.assertEqual(vault.get("alice", "goal", g), "new")
    def test_cross_owner_proposal_accept_denied(self):
        vault = MemoryVault()
        pid = vault.propose("alice", "x", "v")
        with self.assertRaises(AuthorizationError):
            vault.accept("bob", pid, grant("bob"))
        self.assertIsNone(vault.get("alice", "x", grant("alice")))

class AuditTests(unittest.TestCase):
    def test_audit_chain_verifies(self):
        engine = GIIEngine()
        engine.add_grant(grant())
        engine.create_task(Task("alice", "r", "d", "research:execute"))
        self.assertTrue(engine.verify_audit())

    def test_audit_chain_detects_tampering(self):
        engine = GIIEngine()
        engine.add_grant(grant())
        engine.audit[0]["event"] = "forged"
        self.assertFalse(engine.verify_audit())

class EvidenceTests(unittest.TestCase):
    def test_digest_stable(self):
        e = EvidenceRecord("claim", "hypothesis", ["source"], "review")
        self.assertEqual(e.digest(), e.digest())
    def test_claim_types_are_explicit(self):
        e = EvidenceRecord("claim", "hypothesis", [], "analysis")
        self.assertEqual(e.verification_status, "unverified")

if __name__ == "__main__": unittest.main()
