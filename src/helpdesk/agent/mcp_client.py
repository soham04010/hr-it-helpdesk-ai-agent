"""Thin async MCP client calling the standalone FastMCP Postgres server via Streamable HTTP."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from helpdesk.config import get_settings

logger = logging.getLogger(__name__)


async def list_mcp_tools() -> list[dict[str, Any]]:
    """Fetch available tool definitions from the MCP server."""
    settings = get_settings()
    async with streamablehttp_client(settings.mcp_server_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            return [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "inputSchema": t.inputSchema,
                }
                for t in result.tools
            ]


async def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Invoke a single tool on the FastMCP server and return parsed JSON output."""
    settings = get_settings()
    async with streamablehttp_client(settings.mcp_server_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool(tool_name, arguments)
            if res.isError:
                err_text = " ".join(
                    getattr(block, "text", str(block)) for block in res.content
                )
                return {"error": err_text}

            for block in res.content:
                text = getattr(block, "text", None)
                if text:
                    try:
                        parsed = json.loads(text)
                        return parsed if isinstance(parsed, dict) else {"result": parsed}
                    except json.JSONDecodeError:
                        return {"result": text}
            return {"result": None}


async def check_mcp_health() -> dict[str, Any]:
    """Verify connectivity to the MCP server by listing registered tools."""
    try:
        tools = await list_mcp_tools()
        return {"connected": True, "tool_count": len(tools), "tools": [t["name"] for t in tools]}
    except Exception as exc:
        logger.warning("MCP health check failed: %s", exc)
        return {"connected": False, "error": str(exc)}
