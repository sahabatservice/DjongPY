"""Stateless HTTP Model Context Protocol (MCP) server and `/__djong/llms.txt` generator."""

from __future__ import annotations

import inspect
import json
from typing import Any


def build_llms_txt(app: Any) -> str:
    """Generates a concise LLM-friendly manifest of routes and RPC actions."""
    lines = [
        f"# {app.name}",
        "",
        "## RPC Actions (POST /__djong/rpc/<name>)",
    ]
    if not app.actions:
        lines.append("- (none registered)")
    else:
        for name, action in app.actions.items():
            desc = getattr(action["schema"], "description", "") or "Registered RPC action"
            lines.append(f"- `{name}`: {desc}")

    lines.extend(["", "## HTTP Routes"])
    for route in app.router.routes:
        lines.append(f"- `{route.method} {route.pattern}`")
    return "\n".join(lines) + "\n"


def mount_mcp(app: Any) -> None:
    """Mounts `/__djong/mcp` (JSON-RPC 2.0) and `/__djong/llms.txt` on `app`."""

    def llms_handler(ctx: Any) -> None:
        """Responds with the plain-text `/__djong/llms.txt` application manifest."""
        ctx.text(build_llms_txt(app))

    async def mcp_handler(ctx: Any) -> None:
        """Handles MCP JSON-RPC 2.0 requests (`initialize`, `tools/list`, `tools/call`)."""
        payload = ctx.body if isinstance(ctx.body, dict) else {}
        req_id = payload.get("id")
        method = payload.get("method", "")
        params = payload.get("params") or {}

        if method == "initialize":
            ctx.json(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "serverInfo": {"name": app.name, "version": "0.1.0"},
                        "capabilities": {"tools": {}},
                    },
                }
            )
            return

        if method == "tools/list":
            tools = []
            for name, entry in app.actions.items():
                schema = entry["schema"]
                input_schema = schema.to_json_schema() if schema else {"type": "object", "properties": {}}
                tools.append(
                    {
                        "name": name,
                        "description": getattr(schema, "description", "") or f"Invoke {name} RPC action",
                        "inputSchema": input_schema,
                    }
                )
            ctx.json({"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}})
            return

        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments") or {}
            action = app.actions.get(tool_name)
            if not action:
                ctx.json(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                    },
                    404,
                )
                return
            try:
                parsed = action["schema"].parse(arguments) if action["schema"] else arguments
                result = action["handler"](parsed, ctx)
                if inspect.isawaitable(result):
                    result = await result
                ctx.json(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(result)}],
                            "structuredContent": result,
                        },
                    }
                )
            except Exception as exc:
                ctx.json(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32000, "message": str(exc)},
                    },
                    400,
                )
            return

        ctx.json(
            {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}},
            404,
        )

    app.get("/__djong/llms.txt", llms_handler)
    app.post("/__djong/mcp", mcp_handler)
