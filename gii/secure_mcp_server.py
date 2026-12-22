"""Read-only MCP entrypoint for untrusted clients.

The underlying reference server has owner-id fields but no authenticated identity
boundary. This wrapper exposes status, audit verification, stateless GPP validation,
and non-executable GPP publication planning only.
"""
from __future__ import annotations

import json
import sys
from typing import Any

from .mcp_server import GIIStdioServer

SAFE_TOOL_NAMES = frozenset({"gii.status", "gii.audit.verify", "gii.gpp.project.validate", "gii.gpp.publication.validate", "gii.gpp.receipt.validate", "gii.gpp.publication.plan", "gii.gpp.publication.plan.validate"})


class SecureGIIStdioServer:
    """MCP facade that exposes only read-only tools to external clients."""

    def __init__(self, engine=None):
        self._server = GIIStdioServer(engine=engine)

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        # Enforce the allowlist BEFORE dispatch; post-dispatch filtering is too late.
        if isinstance(message, dict) and message.get("method") == "tools/call":
            params = message.get("params", {})
            name = params.get("name") if isinstance(params, dict) else None
            if name not in SAFE_TOOL_NAMES:
                # Block both requests and notifications before the underlying
                # handler can dispatch a mutating operation. Notifications have
                # no response by JSON-RPC definition.
                if "id" not in message:
                    return None
                return {
                    "jsonrpc": "2.0",
                    "id": message.get("id"),
                    "error": {
                        "code": -32601,
                        "message": "Tool not available in the read-only security profile",
                    },
                }

        response = self._server.handle(message)
        if not isinstance(response, dict) or "result" not in response:
            return response

        method = message.get("method") if isinstance(message, dict) else None
        result = response.get("result")
        if not isinstance(result, dict):
            return response

        if method == "tools/list":
            safe_result = dict(result)
            tools = result.get("tools", [])
            safe_result["tools"] = [
                tool for tool in tools
                if isinstance(tool, dict) and tool.get("name") in SAFE_TOOL_NAMES
            ]
            response = dict(response)
            response["result"] = safe_result
        elif method == "server/discover":
            safe_result = dict(result)
            safe_result["instructions"] = (
                "Read-only GII profile: exposes status, audit verification, stateless GPP validation, non-executable GPP publication planning, and publication-plan safety validation only. "
                "Task creation, consent-grant creation, publication, authorization, and execution "
                "are disabled because this adapter does not authenticate client identity."
            )
            response = dict(response)
            response["result"] = safe_result

        return response


def main() -> None:
    server = SecureGIIStdioServer()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise ValueError("JSON-RPC message must be an object")
            response = server.handle(message)
        except Exception as exc:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"parse or dispatch error: {exc}"},
            }
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
