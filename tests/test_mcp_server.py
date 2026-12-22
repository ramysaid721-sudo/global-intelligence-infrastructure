import unittest
from datetime import datetime, timedelta, timezone

from gii.mcp_server import GIIStdioServer


class MCPServerTests(unittest.TestCase):
    def legacy_initialize_params(self, protocol_version="2025-03-26"):
        return {
            "protocolVersion": protocol_version,
            "capabilities": {},
            "clientInfo": {"name": "GII tests", "version": "1.0"},
        }

    def setUp(self):
        self.server = GIIStdioServer()
        self.server.handle({
            "jsonrpc": "2.0", "id": "legacy-init", "method": "initialize",
            "params": self.legacy_initialize_params(),
        })
        self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(self, name, arguments=None, request_id=1):
        return self.server.handle({
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        })["result"]

    def modern_request(self, method, params=None, request_id=10, version="2026-07-28"):
        payload = dict(params or {})
        payload["_meta"] = {
            "io.modelcontextprotocol/protocolVersion": version,
            "io.modelcontextprotocol/clientCapabilities": {},
            "io.modelcontextprotocol/clientInfo": {"name": "GII tests", "version": "1.0"},
        }
        return self.server.handle({"jsonrpc": "2.0", "id": request_id, "method": method, "params": payload})

    def test_modern_stateless_requests_work_without_legacy_handshake(self):
        server = GIIStdioServer()
        params = {"_meta": {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": {"name": "GII tests", "version": "1.0"},
            "io.modelcontextprotocol/clientCapabilities": {},
        }}
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": params})
        self.assertEqual(response["result"]["supportedVersions"][0], "2026-07-28")

    def test_legacy_requests_require_initialize_handshake(self):
        server = GIIStdioServer()
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(response["error"]["code"], -32600)

    def test_legacy_handshake_cannot_be_bypassed_with_request_metadata(self):
        server = GIIStdioServer()
        server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                       "params": self.legacy_initialize_params()})
        response = server.handle({
            "jsonrpc": "2.0", "id": 2, "method": "tools/list",
            "params": {"_meta": {"progressToken": "test-token"}},
        })
        self.assertEqual(response["error"]["code"], -32600)

    def test_legacy_request_metadata_is_allowed_after_handshake(self):
        server = GIIStdioServer()
        server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": self.legacy_initialize_params(),
        })
        server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
        response = server.handle({
            "jsonrpc": "2.0", "id": 2, "method": "tools/list",
            "params": {"_meta": {"progressToken": "legacy-progress-token"}},
        })
        self.assertIn("tools", response["result"])

    def test_legacy_requests_wait_for_initialized_notification(self):
        server = GIIStdioServer()
        server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                       "params": self.legacy_initialize_params()})
        blocked = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(blocked["error"]["code"], -32600)
        server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
        allowed = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        self.assertIn("tools", allowed["result"])

    def test_modern_server_discover_advertises_protocol_and_capabilities(self):
        result = self.modern_request("server/discover")["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertIn("2026-07-28", result["supportedVersions"])
        self.assertIn("tools", result["capabilities"])
        self.assertGreater(result["ttlMs"], 0)
        self.assertEqual(result["cacheScope"], "public")
        self.assertEqual(result["_meta"]["io.modelcontextprotocol/serverInfo"]["version"], "0.4.0")

    def test_modern_tools_list_has_cache_hints_and_result_type(self):
        result = self.modern_request("tools/list")["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["cacheScope"], "public")
        self.assertEqual(result["_meta"]["io.modelcontextprotocol/serverInfo"]["name"], "gii-reference-server")
        self.assertTrue(result["tools"])

    def test_modern_tools_call_uses_current_parameter_shape(self):
        response = self.modern_request("tools/call", {"name": "gii.status", "arguments": {}})
        self.assertEqual(response["result"]["resultType"], "complete")
        self.assertFalse(response["result"]["isError"] if "isError" in response["result"] else False)
        self.assertEqual(response["result"]["structuredContent"]["production_ready"], False)
        self.assertEqual(response["result"]["_meta"]["io.modelcontextprotocol/serverInfo"]["version"], "0.4.0")

    def test_modern_request_without_client_info_is_rejected(self):
        response = self.server.handle({"jsonrpc": "2.0", "id": 11, "method": "tools/list", "params": {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {},
            }}})
        self.assertEqual(response["error"]["code"], -32602)
        self.assertIn("clientInfo", response["error"]["message"])
        discovery = self.server.handle({"jsonrpc": "2.0", "id": 12, "method": "server/discover", "params": {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {},
            }}})
        self.assertEqual(discovery["error"]["code"], -32602)
        self.assertIn("clientInfo", discovery["error"]["message"])

    def test_modern_request_without_client_capabilities_is_rejected(self):
        response = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {
            "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_legacy_initialize_requires_capabilities_and_client_info(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 5, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_legacy_initialize_supports_latest_pre_stateless_revision(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 6, "method": "initialize",
            "params": self.legacy_initialize_params("2025-11-25"),
        })
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")

    def test_legacy_initialize_rejects_modern_protocol_version(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 3, "method": "initialize",
            "params": self.legacy_initialize_params("2026-07-28"),
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_legacy_protocol_version_cannot_be_negotiated_per_request(self):
        response = self.server.handle({
            "jsonrpc": "2.0", "id": 4, "method": "tools/list",
            "params": {"_meta": {
                "io.modelcontextprotocol/protocolVersion": "2025-03-26",
                "io.modelcontextprotocol/clientCapabilities": {},
            }},
        })
        self.assertEqual(response["error"]["code"], -32022)

    def test_modern_request_rejects_non_object_client_capabilities(self):
        response = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": [],
            }}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_unsupported_protocol_version_returns_standard_error(self):
        response = self.modern_request("tools/list", version="1900-01-01")
        self.assertEqual(response["error"]["code"], -32022)
        self.assertIn("supported", response["error"]["data"])

    def test_modern_ping_is_not_advertised_or_supported(self):
        response = self.modern_request("ping")
        self.assertEqual(response["error"]["code"], -32601)

    def test_unknown_modern_tool_uses_invalid_params_error(self):
        response = self.modern_request("tools/call", {"name": "not.a.tool", "arguments": {}})
        self.assertEqual(response["error"]["code"], -32602)
    def test_initialize_advertises_tools_capability(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": self.legacy_initialize_params(),
        })["result"]
        self.assertIn("tools", result["capabilities"])

    def test_tools_list_contains_gii_tools(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/list",
        })["result"]
        names = {tool["name"] for tool in result["tools"]}
        self.assertIn("gii.task.authorize", names)
        self.assertIn("gii.audit.verify", names)
        self.assertIn("gii.gpp.project.validate", names)
        self.assertIn("gii.gpp.publication.validate", names)
        self.assertIn("gii.gpp.receipt.validate", names)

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
