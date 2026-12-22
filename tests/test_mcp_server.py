import unittest
from datetime import datetime, timedelta, timezone

from gii.mcp_server import GIIStdioServer


class MCPServerTests(unittest.TestCase):
    def setUp(self):
        self.server = GIIStdioServer()

    def call(self, name, arguments=None, request_id=1):
        return self.server.handle({
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        })["result"]

    def test_initialize_advertises_tools_capability(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })["result"]
        self.assertIn("tools", result["capabilities"])

    def test_tools_list_contains_gii_tools(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/list",
        })["result"]
        names = {tool["name"] for tool in result["tools"]}
        self.assertIn("gii.task.authorize", names)
        self.assertIn("gii.audit.verify", names)

    def test_task_requires_grant_before_start(self):
        task = self.call("gii.task.create", {
            "owner_id": "alice", "title": "Research", "description": "d",
            "required_scope": "research:execute",
        })["structuredContent"]
        self.call("gii.task.plan", {"task_id": task["task_id"]})
        result = self.call("gii.task.start", {"task_id": task["task_id"]})
        self.assertTrue(result["isError"])

    def test_full_consent_gated_task_lifecycle(self):
        task = self.call("gii.task.create", {
            "owner_id": "alice", "title": "Research", "description": "d",
            "required_scope": "research:execute",
        })["structuredContent"]
        self.call("gii.task.plan", {"task_id": task["task_id"]})
        grant = self.call("gii.grant.create", {
            "owner_id": "alice", "subject_id": "alice",
            "scopes": ["research:execute"],
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "cumulative_budget": 2,
        })["structuredContent"]
        authorized = self.call("gii.task.authorize", {
            "task_id": task["task_id"], "grant_id": grant["grant_id"], "units": 1,
        })["structuredContent"]
        self.assertEqual(authorized["state"], "AUTHORIZED")
        started = self.call("gii.task.start", {"task_id": task["task_id"]})["structuredContent"]
        self.assertEqual(started["state"], "RUNNING")
        audit = self.call("gii.audit.verify")["structuredContent"]
        self.assertTrue(audit["valid"])

    def test_timezone_is_required_for_grant(self):
        result = self.call("gii.grant.create", {
            "owner_id": "alice", "subject_id": "alice",
            "scopes": ["research:execute"], "expires_at": "2030-01-01T00:00:00",
        })
        self.assertTrue(result["isError"])

    def test_tool_schema_rejects_unknown_arguments(self):
        result = self.call("gii.status", {"unexpected": True})
        self.assertTrue(result["isError"])
        self.assertIn("unknown argument", result["content"][0]["text"])

    def test_tool_schema_rejects_missing_required_arguments(self):
        result = self.call("gii.task.create", {"owner_id": "alice"})
        self.assertTrue(result["isError"])
        self.assertIn("missing required", result["content"][0]["text"])

    def test_tool_schema_rejects_boolean_as_integer(self):
        result = self.call("gii.task.authorize", {
            "task_id": "task", "grant_id": "grant", "units": True,
        })
        self.assertTrue(result["isError"])
        self.assertIn("must be of type integer", result["content"][0]["text"])

    def test_invalid_jsonrpc_params_return_invalid_request(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 7, "method": "tools/list", "params": [],
        })
        self.assertEqual(result["error"]["code"], -32600)

    def test_unknown_tool_returns_tool_error(self):
        result = self.call("gii.not-a-tool")
        self.assertTrue(result["isError"])

    def test_notifications_do_not_return_response(self):
        self.assertIsNone(self.server.handle({
            "jsonrpc": "2.0", "method": "notifications/initialized",
        }))

    def test_any_jsonrpc_notification_without_id_gets_no_response(self):
        self.assertIsNone(self.server.handle({
            "jsonrpc": "2.0", "method": "tools/list",
        }))

    def test_wrong_jsonrpc_version_is_rejected(self):
        result = self.server.handle({
            "jsonrpc": "1.0", "id": 1, "method": "ping",
        })
        self.assertEqual(result["error"]["code"], -32600)

    def test_null_and_boolean_request_ids_are_rejected(self):
        for invalid_id in (None, True):
            with self.subTest(invalid_id=invalid_id):
                result = self.server.handle({
                    "jsonrpc": "2.0", "id": invalid_id, "method": "ping",
                })
                self.assertEqual(result["error"]["code"], -32600)


if __name__ == "__main__":
    unittest.main()
