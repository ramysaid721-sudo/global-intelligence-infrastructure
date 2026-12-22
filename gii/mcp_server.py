"""Minimal dependency-free MCP stdio server for the GII reference core.

This is a local integration adapter, not a production authentication boundary.
State is in-memory and is lost when the process exits.
"""
from __future__ import annotations

from datetime import datetime
import json
import sys
from typing import Any

from .core import ConsentGrant, GIIEngine, Task, TaskState
from .publication import validate_project_manifest, validate_publication_request, validate_publication_receipt, validate_publication_plan
from .publication_planner import build_publication_plan

MODERN_PROTOCOL_VERSION = "2026-07-28"
LEGACY_PROTOCOL_VERSION = "2025-11-25"
LEGACY_COMPATIBLE_VERSIONS = [LEGACY_PROTOCOL_VERSION, "2025-03-26"]
SUPPORTED_PROTOCOL_VERSIONS = [MODERN_PROTOCOL_VERSION, *LEGACY_COMPATIBLE_VERSIONS]
SERVER_INFO = {"name": "gii-reference-server", "version": "0.4.0"}
META_PROTOCOL_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CLIENT_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
META_CLIENT_INFO = "io.modelcontextprotocol/clientInfo"
META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"


def _schema(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


TOOLS = [
    {
        "name": "gii.status",
        "description": "Return the local reference server status and in-memory object counts.",
        "inputSchema": _schema({}, []),
    },

    {
        "name": "gii.gpp.project.validate",
        "description": "Stateless structural validation of a GPP 1.0 project manifest. Does not publish or authorize anything.",
        "inputSchema": _schema({"manifest": {"type": "object"}}, ["manifest"]),
    },
    {
        "name": "gii.gpp.publication.validate",
        "description": "Stateless structural validation of a pending GPP 1.0 publication proposal. Does not execute platform actions.",
        "inputSchema": _schema({"request": {"type": "object"}}, ["request"]),
    },
    {
        "name": "gii.gpp.publication.plan",
        "description": "Create a stateless, non-executable GPP publication plan. Never contacts a platform or performs side effects.",
        "inputSchema": _schema({"manifest": {"type": "object"}, "request": {"type": "object"}}, ["manifest", "request"]),
    },
    {
        "name": "gii.gpp.publication.plan.validate",
        "description": "Validate the safety invariants of a non-executable GPP publication plan.",
        "inputSchema": _schema({"plan": {"type": "object"}}, ["plan"]),
    },
    {
        "name": "gii.gpp.receipt.validate",
        "description": "Stateless structural validation of a GPP 1.0 platform publication receipt. Does not prove the remote action occurred.",
        "inputSchema": _schema({"receipt": {"type": "object"}}, ["receipt"]),
    },
    {
        "name": "gii.grant.create",
        "description": "Create an explicit consent grant for a subject and scoped operations.",
        "inputSchema": _schema(
            {
                "owner_id": {"type": "string", "minLength": 1},
                "subject_id": {"type": "string", "minLength": 1},
                "scopes": {"type": "array", "items": {"type": "string", "minLength": 1}, "minItems": 1},
                "expires_at": {"type": "string", "description": "ISO-8601 timestamp with timezone, e.g. 2027-01-01T12:00:00Z"},
                "cumulative_budget": {"type": ["integer", "null"], "minimum": 0},
            },
            ["owner_id", "subject_id", "scopes", "expires_at"],
        ),
    },
    {
        "name": "gii.task.create",
        "description": "Create a task in DISCOVERED state. This does not authorize or execute it.",
        "inputSchema": _schema(
            {
                "owner_id": {"type": "string", "minLength": 1},
                "title": {"type": "string", "minLength": 1},
                "description": {"type": "string"},
                "required_scope": {"type": "string", "minLength": 1},
            },
            ["owner_id", "title", "description", "required_scope"],
        ),
    },
    {
        "name": "gii.task.plan",
        "description": "Move a discovered task through CLASSIFIED to PLANNED. No execution occurs.",
        "inputSchema": _schema({"task_id": {"type": "string", "minLength": 1}}, ["task_id"]),
    },
    {
        "name": "gii.task.authorize",
        "description": "Authorize a PLANNED task using an existing consent grant. Consumes the requested budget.",
        "inputSchema": _schema(
            {
                "task_id": {"type": "string", "minLength": 1},
                "grant_id": {"type": "string", "minLength": 1},
                "units": {"type": "integer", "minimum": 0, "default": 1},
            },
            ["task_id", "grant_id"],
        ),
    },
    {
        "name": "gii.task.start",
        "description": "Start an AUTHORIZED task after revalidating grant expiry and revocation.",
        "inputSchema": _schema({"task_id": {"type": "string", "minLength": 1}}, ["task_id"]),
    },
    {
        "name": "gii.audit.verify",
        "description": "Verify the in-memory audit hash chain. This is not immutable storage.",
        "inputSchema": _schema({}, []),
    },
]


class GIIStdioServer:
    """Small MCP JSON-RPC server intended for local developer integrations."""

    def __init__(self, engine: GIIEngine | None = None):
        self.engine = engine or GIIEngine()
        self.legacy_initialized = False
        self.legacy_ready = False

    @staticmethod
    def _modern_result(data: dict[str, Any], *, cacheable: bool = False) -> dict[str, Any]:
        result = dict(data)
        result["resultType"] = "complete"
        result["_meta"] = {META_SERVER_INFO: SERVER_INFO}
        if cacheable:
            result["ttlMs"] = 30_000
            result["cacheScope"] = "public"
        return result

    @staticmethod
    def _rpc_error(request_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        error = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    @staticmethod
    def _validate_tool_arguments(name: str, args: Any) -> None:
        """Enforce the advertised tool input schemas at the server boundary."""
        tool = next((item for item in TOOLS if item["name"] == name), None)
        if tool is None:
            raise LookupError(f"unknown tool: {name}")
        if not isinstance(args, dict):
            raise ValueError("tool arguments must be an object")

        schema = tool["inputSchema"]
        properties = schema["properties"]
        missing = [key for key in schema["required"] if key not in args]
        if missing:
            raise ValueError("missing required argument(s): " + ", ".join(missing))
        unknown = sorted(set(args) - set(properties))
        if unknown:
            raise ValueError("unknown argument(s): " + ", ".join(unknown))

        for key, value in args.items():
            rule = properties[key]
            expected = rule["type"]
            expected_types = expected if isinstance(expected, list) else [expected]
            checks = {
                "string": lambda v: isinstance(v, str),
                "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
                "array": lambda v: isinstance(v, list),
                "object": lambda v: isinstance(v, dict),
                "null": lambda v: v is None,
            }
            if not any(checks[t](value) for t in expected_types):
                raise ValueError(f"argument '{key}' must be of type " + " or ".join(expected_types))
            if isinstance(value, str) and len(value) < rule.get("minLength", 0):
                raise ValueError(f"argument '{key}' is shorter than minLength")
            if isinstance(value, list):
                if len(value) < rule.get("minItems", 0):
                    raise ValueError(f"argument '{key}' has too few items")
                item_type = rule.get("items", {}).get("type")
                if item_type == "string" and not all(isinstance(item, str) for item in value):
                    raise ValueError(f"all items in '{key}' must be strings")
                if item_type == "string" and any(not item for item in value):
                    raise ValueError(f"items in '{key}' must not be empty")
            if isinstance(value, int) and not isinstance(value, bool):
                if value < rule.get("minimum", value):
                    raise ValueError(f"argument '{key}' is below its minimum")

    def _tool_call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self._validate_tool_arguments(name, args)

        if name == "gii.status":
            data = {
                "server": SERVER_INFO["name"],
                "version": SERVER_INFO["version"],
                "storage": "in-memory",
                "production_ready": False,
                "grants": len(self.engine.grants),
                "tasks": len(self.engine.tasks),
                "audit_records": len(self.engine.audit),
            }
        elif name == "gii.grant.create":
            expiry_text = args["expires_at"]
            if not isinstance(expiry_text, str):
                raise ValueError("expires_at must be an ISO-8601 string")
            expiry = datetime.fromisoformat(expiry_text.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                raise ValueError("expires_at must include a timezone")
            scopes = args["scopes"]
            if not isinstance(scopes, list) or not scopes or not all(isinstance(x, str) and x for x in scopes):
                raise ValueError("scopes must be a non-empty array of non-empty strings")
            budget = args.get("cumulative_budget")
            if budget is not None and (not isinstance(budget, int) or isinstance(budget, bool) or budget < 0):
                raise ValueError("cumulative_budget must be a non-negative integer or null")
            grant = ConsentGrant(
                owner_id=args["owner_id"],
                subject_id=args["subject_id"],
                scopes=scopes,
                expires_at=expiry,
                cumulative_budget=budget,
            )
            self.engine.add_grant(grant)
            data = {"grant_id": grant.grant_id, "owner_id": grant.owner_id,
                    "subject_id": grant.subject_id, "scopes": grant.scopes,
                    "expires_at": grant.expires_at.isoformat(),
                    "cumulative_budget": grant.cumulative_budget}
        elif name == "gii.task.create":
            task = Task(
                owner_id=args["owner_id"],
                title=args["title"],
                description=args["description"],
                required_scope=args["required_scope"],
            )
            self.engine.create_task(task)
            data = {"task_id": task.task_id, "state": task.state.value, "owner_id": task.owner_id}
        elif name == "gii.task.plan":
            task = self.engine.plan_task(args["task_id"])
            data = {"task_id": task.task_id, "state": task.state.value}
        elif name == "gii.task.authorize":
            units = args.get("units", 1)
            if not isinstance(units, int) or isinstance(units, bool) or units < 0:
                raise ValueError("units must be a non-negative integer")
            self.engine.authorize_task(args["task_id"], args["grant_id"], units=units)
            task = self.engine.tasks[args["task_id"]]
            data = {"task_id": task.task_id, "state": task.state.value, "grant_id": task.grant_id}
        elif name == "gii.task.start":
            self.engine.start_task(args["task_id"])
            task = self.engine.tasks[args["task_id"]]
            data = {"task_id": task.task_id, "state": task.state.value}
        elif name == "gii.audit.verify":
            data = {"valid": self.engine.verify_audit(), "records": len(self.engine.audit)}
        elif name == "gii.gpp.project.validate":
            errors = validate_project_manifest(args["manifest"])
            data = {"valid": not errors, "gpp_version": "1.0", "errors": errors}
        elif name == "gii.gpp.publication.validate":
            errors = validate_publication_request(args["request"])
            data = {"valid": not errors, "gpp_version": "1.0", "errors": errors}
        elif name == "gii.gpp.publication.plan":
            try:
                plan = build_publication_plan(args["manifest"], args["request"])
                data = {"valid": True, "plan": plan, "errors": []}
            except ValueError as exc:
                data = {"valid": False, "plan": None, "plan_only": True, "execution_authorized": False, "errors": [str(exc)]}
        elif name == "gii.gpp.publication.plan.validate":
            errors = validate_publication_plan(args["plan"])
            data = {"valid": not errors, "errors": errors, "execution_authorized": False}
        elif name == "gii.gpp.receipt.validate":
            errors = validate_publication_receipt(args["receipt"])
            data = {"valid": not errors, "gpp_version": "1.0", "errors": errors}
        else:
            raise LookupError(f"unknown tool: {name}")

        return {"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}],
                "structuredContent": data}

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return self._rpc_error(None, -32600, "Invalid request")
        request_id = message.get("id")
        method = message.get("method")
        params = message.get("params", {})
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not isinstance(params, dict):
            return self._rpc_error(request_id, -32600, "Invalid request")
        if "id" in message and (request_id is None or isinstance(request_id, bool) or not isinstance(request_id, (str, int))):
            return self._rpc_error(None, -32600, "Invalid request")
        if "id" not in message:
            if method == "notifications/initialized" and self.legacy_initialized:
                self.legacy_ready = True
            return None
        if method.startswith("notifications/"):
            return None

        request_meta = params.get("_meta")
        if request_meta is not None and not isinstance(request_meta, dict):
            return self._rpc_error(request_id, -32602, "Request _meta must be an object")
        requested_version = request_meta.get(META_PROTOCOL_VERSION) if isinstance(request_meta, dict) else None
        modern = requested_version == MODERN_PROTOCOL_VERSION
        if requested_version is not None and requested_version != MODERN_PROTOCOL_VERSION:
            return self._rpc_error(request_id, -32022, "Unsupported protocol version", {
                "supported": SUPPORTED_PROTOCOL_VERSIONS, "requested": requested_version,
            })

        if method == "server/discover":
            if not isinstance(request_meta, dict):
                return self._rpc_error(request_id, -32602, "Missing required request _meta")
            if requested_version != MODERN_PROTOCOL_VERSION:
                return self._rpc_error(request_id, -32022, "Unsupported protocol version", {"supported": SUPPORTED_PROTOCOL_VERSIONS, "requested": requested_version})
            if not isinstance(request_meta.get(META_CLIENT_CAPABILITIES), dict):
                return self._rpc_error(request_id, -32602, "Missing clientCapabilities in request _meta")
            client_info = request_meta.get(META_CLIENT_INFO)
            if not isinstance(client_info, dict) or not all(
                isinstance(client_info.get(key), str) and client_info[key].strip()
                for key in ("name", "version")
            ):
                return self._rpc_error(request_id, -32602, "Missing clientInfo with non-empty name and version in request _meta")
            result = {"resultType": "complete", "supportedVersions": SUPPORTED_PROTOCOL_VERSIONS,
                "capabilities": {"tools": {}},
                "instructions": "GII exposes consent-gated reference tools. It does not execute arbitrary code or provide production security.",
                "_meta": {META_SERVER_INFO: SERVER_INFO}, "ttlMs": 30_000, "cacheScope": "public"}
            return {"jsonrpc": "2.0", "id": request_id, "result": result}

        if modern and not isinstance(request_meta.get(META_CLIENT_CAPABILITIES), dict):
            return self._rpc_error(request_id, -32602, "Missing clientCapabilities in request _meta")
        if modern:
            client_info = request_meta.get(META_CLIENT_INFO)
            if not isinstance(client_info, dict) or not all(
                isinstance(client_info.get(key), str) and client_info[key].strip()
                for key in ("name", "version")
            ):
                return self._rpc_error(request_id, -32602, "Missing clientInfo with non-empty name and version in request _meta")
        if not modern and method != "initialize" and not self.legacy_ready:
            return self._rpc_error(request_id, -32600, "Legacy initialize handshake and initialized notification required")
        if method == "initialize":
            if request_meta is not None:
                return self._rpc_error(request_id, -32601, "initialize is not part of the stateless protocol")
            requested = params.get("protocolVersion")
            client_capabilities = params.get("capabilities")
            client_info = params.get("clientInfo")
            if not isinstance(requested, str) or requested not in LEGACY_COMPATIBLE_VERSIONS:
                return self._rpc_error(request_id, -32602, "Unsupported or missing legacy protocol version", {
                    "supported": LEGACY_COMPATIBLE_VERSIONS, "requested": requested,
                })
            if not isinstance(client_capabilities, dict):
                return self._rpc_error(request_id, -32602, "initialize requires an object 'capabilities'")
            if not isinstance(client_info, dict) or not all(
                isinstance(client_info.get(key), str) and client_info[key].strip()
                for key in ("name", "version")
            ):
                return self._rpc_error(request_id, -32602, "initialize requires clientInfo with non-empty name and version")
            self.legacy_initialized = True
            self.legacy_ready = False
            return {"jsonrpc": "2.0", "id": request_id, "result": {"protocolVersion": requested,
                "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO}}
        if method == "ping":
            if modern:
                return self._rpc_error(request_id, -32601, "ping is not part of the stateless protocol")
            return {"jsonrpc": "2.0", "id": request_id, "result": {}}
        if method == "tools/list":
            result = self._modern_result({"tools": TOOLS}, cacheable=True) if modern else {"tools": TOOLS}
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        if method == "tools/call":
            if modern:
                if not isinstance(params.get("name"), str):
                    return self._rpc_error(request_id, -32602, "tools/call requires a string name")
                arguments = params.get("arguments", {})
                if not isinstance(arguments, dict):
                    return self._rpc_error(request_id, -32602, "tools/call arguments must be an object")
                tool_name = params["name"]
                if tool_name not in {tool["name"] for tool in TOOLS}:
                    return self._rpc_error(request_id, -32602, "Unknown tool: " + tool_name)
            else:
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
            try:
                result = self._tool_call(tool_name, arguments)
                if modern:
                    result = self._modern_result(result)
                return {"jsonrpc": "2.0", "id": request_id, "result": result}
            except (KeyError, ValueError, TypeError, PermissionError, LookupError) as exc:
                error_result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
                if modern:
                    error_result = self._modern_result(error_result)
                return {"jsonrpc": "2.0", "id": request_id, "result": error_result}
        return self._rpc_error(request_id, -32601, "Method not found: " + method)

def main() -> None:
    server = GIIStdioServer()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise ValueError("JSON-RPC message must be an object")
            response = server.handle(message)
        except Exception as exc:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": f"parse or dispatch error: {exc}"}}
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
