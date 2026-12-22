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

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "gii-reference-server", "version": "0.3.0"}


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
        else:
            raise LookupError(f"unknown tool: {name}")

        return {"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}],
                "structuredContent": data}

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        request_id = message.get("id")
        method = message.get("method")
        params = message.get("params", {})

        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32600, "message": "invalid request"}}
        if "id" in message and (
            request_id is None
            or isinstance(request_id, bool)
            or not isinstance(request_id, (str, int))
        ):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}

        # JSON-RPC notifications have no id and must never receive a response.
        if "id" not in message:
            return None
        if method == "notifications/initialized" or method.startswith("notifications/"):
            return None
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": request_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
        if method == "tools/call":
            try:
                result = self._tool_call(params.get("name"), params.get("arguments", {}))
                return {"jsonrpc": "2.0", "id": request_id, "result": result}
            except (KeyError, ValueError, TypeError, PermissionError, LookupError) as exc:
                return {"jsonrpc": "2.0", "id": request_id, "result": {
                    "isError": True, "content": [{"type": "text", "text": str(exc)}]}}
        return {"jsonrpc": "2.0", "id": request_id,
                "error": {"code": -32601, "message": f"method not found: {method}"}}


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
