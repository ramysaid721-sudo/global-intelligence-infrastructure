import unittest
import json
from pathlib import Path

from gii.core import GIIEngine
from gii.secure_mcp_server import SAFE_TOOL_NAMES, SecureGIIStdioServer


class SecureMCPServerTests(unittest.TestCase):
    def setUp(self):
        self.engine = GIIEngine()
        self.server = SecureGIIStdioServer(engine=self.engine)
        self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "security-tests", "version": "1.0"},
            },
        })
        self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def test_only_read_only_tools_are_advertised(self):
        response = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertEqual(names, set(SAFE_TOOL_NAMES))

    def test_blocked_tool_notification_does_not_receive_response(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "method": "tools/call",
            "params": {"name": "gii.task.create", "arguments": {}},
        })
        self.assertIsNone(response)
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.audit, [])

    def test_task_creation_is_blocked(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {
                "name": "gii.task.create",
                "arguments": {
                    "owner_id": "unverified-owner",
                    "title": "Unauthorized task",
                    "description": "should be blocked",
                    "required_scope": "research:execute",
                },
            },
        })
        self.assertEqual(response["error"]["code"], -32601)
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.audit, [])

    def test_grant_creation_is_blocked(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "gii.grant.create", "arguments": {}},
        })
        self.assertEqual(response["error"]["code"], -32601)
        self.assertEqual(self.engine.grants, {})
        self.assertEqual(self.engine.audit, [])

    def test_modern_mutating_call_is_blocked_before_dispatch(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {
                "name": "gii.task.create",
                "arguments": {
                    "owner_id": "unverified-owner",
                    "title": "Modern unauthorized task",
                    "description": "must not be dispatched",
                    "required_scope": "research:execute",
                },
                "_meta": {
                    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                    "io.modelcontextprotocol/clientCapabilities": {},
                    "io.modelcontextprotocol/clientInfo": {
                        "name": "security-tests", "version": "1.0",
                    },
                },
            },
        })
        self.assertEqual(response["error"]["code"], -32601)
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.audit, [])

    def test_status_remains_available(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "gii.status", "arguments": {}},
        })
        self.assertFalse(response["result"]["isError"] if "isError" in response["result"] else False)
        self.assertFalse(response["result"]["structuredContent"]["production_ready"])

    def test_modern_discovery_explains_read_only_profile(self):
        server = SecureGIIStdioServer()
        response = server.handle({
            "jsonrpc": "2.0", "id": 6, "method": "server/discover",
            "params": {"_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {},
                "io.modelcontextprotocol/clientInfo": {
                    "name": "security-tests", "version": "1.0",
                },
            }},
        })
        self.assertIn("Read-only", response["result"]["instructions"])


    def _fixture(self, name):
        path = Path(__file__).parents[1] / "examples" / name
        return json.loads(path.read_text(encoding="utf-8"))

    def test_gpp_validation_tools_are_advertised_in_secure_profile(self):
        response = self.server.handle({"jsonrpc": "2.0", "id": 20, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertTrue({
            "gii.gpp.project.validate",
            "gii.gpp.publication.validate",
            "gii.gpp.receipt.validate",
            "gii.gpp.publication.plan",
        }.issubset(names))

    def test_gpp_project_validation_is_stateless_and_read_only(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 21, "method": "tools/call",
            "params": {"name": "gii.gpp.project.validate", "arguments": {
                "manifest": self._fixture("gpp-project-manifest.json")
            }},
        })
        self.assertTrue(response["result"]["structuredContent"]["valid"])
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.grants, {})
        self.assertEqual(self.engine.audit, [])

    def test_gpp_publication_and_receipt_validation_are_stateless(self):
        request = self.server.handle({
            "jsonrpc": "2.0", "id": 22, "method": "tools/call",
            "params": {"name": "gii.gpp.publication.validate", "arguments": {
                "request": self._fixture("gpp-publication-request.json")
            }},
        })
        receipt = self.server.handle({
            "jsonrpc": "2.0", "id": 23, "method": "tools/call",
            "params": {"name": "gii.gpp.receipt.validate", "arguments": {
                "receipt": self._fixture("gpp-publication-receipt.json")
            }},
        })
        self.assertTrue(request["result"]["structuredContent"]["valid"])
        self.assertTrue(receipt["result"]["structuredContent"]["valid"])
        self.assertEqual(self.engine.audit, [])

    def test_secure_profile_still_blocks_publication_side_effects(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 24, "method": "tools/call",
            "params": {"name": "gii.gpp.publish", "arguments": {}},
        })
        self.assertEqual(response["error"]["code"], -32601)
        self.assertEqual(self.engine.audit, [])


    def test_gpp_publication_planner_is_read_only_and_non_executable(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 23, "method": "tools/call",
            "params": {"name": "gii.gpp.publication.plan", "arguments": {
                "manifest": self._fixture("gpp-project-manifest.json"),
                "request": self._fixture("gpp-publication-request.json"),
            }},
        })
        plan = response["result"]["structuredContent"]
        self.assertTrue(plan["plan_only"])
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["external_side_effects_performed"])
        self.assertEqual(plan["approval_status"], "pending")
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.grants, {})
        self.assertEqual(self.engine.audit, [])

    def test_gpp_publication_planner_rejects_project_mismatch(self):
        request = self._fixture("gpp-publication-request.json")
        request["project_id"] = "another-project"
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 25, "method": "tools/call",
            "params": {"name": "gii.gpp.publication.plan", "arguments": {
                "manifest": self._fixture("gpp-project-manifest.json"),
                "request": request,
            }},
        })
        result = response["result"]["structuredContent"]
        self.assertFalse(result["valid"])
        self.assertFalse(result["execution_authorized"])


if __name__ == "__main__":
    unittest.main()

    def test_gpp_publication_planner_is_read_only_and_non_executable(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 23, "method": "tools/call",
            "params": {"name": "gii.gpp.publication.plan", "arguments": {
                "manifest": self._fixture("gpp-project-manifest.json"),
                "request": self._fixture("gpp-publication-request.json"),
            }},
        })
        plan = response["result"]["structuredContent"]
        self.assertTrue(plan["plan_only"])
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["external_side_effects_performed"])
        self.assertEqual(plan["approval_status"], "pending")
        self.assertEqual(self.engine.tasks, {})
        self.assertEqual(self.engine.grants, {})
        self.assertEqual(self.engine.audit, [])

    def test_gpp_publication_planner_rejects_project_mismatch(self):
        request = self._fixture("gpp-publication-request.json")
        request["project_id"] = "another-project"
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 24, "method": "tools/call",
            "params": {"name": "gii.gpp.publication.plan", "arguments": {
                "manifest": self._fixture("gpp-project-manifest.json"),
                "request": request,
            }},
        })
        result = response["result"]["structuredContent"]
        self.assertFalse(result["valid"])
        self.assertFalse(result["execution_authorized"])
