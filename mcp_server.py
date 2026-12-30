"""MCP server exposing the shared tools over stdio.

Run with:
    python mcp_server.py

Connect from an MCP client (for example Claude Desktop, OpenCode or Claude Code)
using a stdio server entry pointing to this file.
"""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from tools import execute_tool

mcp = FastMCP("antonio-mcp-tools")


@mcp.tool()
def calculate(expression: str) -> str:
    """Evaluate a safe arithmetic expression such as '(12 + 8) * 3 / 4'."""
    return json.dumps(execute_tool("calculate", {"expression": expression}), ensure_ascii=False)


@mcp.tool()
def lookup_http_status(code: int) -> str:
    """Return the reason phrase and category for an HTTP status code (100-599)."""
    return json.dumps(execute_tool("lookup_http_status", {"code": code}), ensure_ascii=False)


@mcp.tool()
def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between m/km/cm/ft/mi, kg/g/lb/oz or c/f/k."""
    return json.dumps(
        execute_tool("convert_units", {"value": value, "from_unit": from_unit, "to_unit": to_unit}),
        ensure_ascii=False,
    )


if __name__ == "__main__":
    mcp.run()
