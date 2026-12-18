"""MCP (Model Context Protocol) server exposing the inspection tools to any MCP client
(Claude Desktop, Cursor, custom agents, ...).

The tools are the SAME registry the built-in agent uses, so there is one source of truth for business logic.

Run (stdio, for local clients):      python -m agent.mcp_server
Run (HTTP, for containers/remote):   MCP_TRANSPORT=streamable-http MCP_HOST=0.0.0.0 python -m agent.mcp_server
"""
from __future__ import annotations

import os
import sqlite3

from mcp.server.fastmcp import FastMCP

from .db import connect, seed
from .tools import ToolRegistry, build_inspection_tools


def create_mcp(conn: sqlite3.Connection | None = None, host: str = "127.0.0.1", port: int = 8001) -> FastMCP:
    if conn is None:
        conn = connect()
        seed(conn)
    registry: ToolRegistry = build_inspection_tools(conn)
    mcp = FastMCP(
        "inspection-copilot",
        instructions="Read-only access to smartphone cosmetic inspection results (synthetic demo data).",
        host=host,
        port=port,
    )

    @mcp.tool()
    def get_device(device_id: str) -> dict:
        """Basic info (model, batch, defect count) for a device, e.g. DEV001."""
        return registry.call("get_device", {"device_id": device_id})

    @mcp.tool()
    def list_defects(device_id: str, min_severity: int = 1) -> list[dict]:
        """List a device's defects, most severe first. Severity ranges from 1 to 5."""
        return registry.call("list_defects", {"device_id": device_id, "min_severity": min_severity})

    @mcp.tool()
    def grade_device(device_id: str) -> dict:
        """Official cosmetic grade (A-D) for a device, with the reasons behind it."""
        return registry.call("grade_device", {"device_id": device_id})

    @mcp.tool()
    def batch_summary(batch_id: str) -> dict:
        """Grade distribution and most common defect type for a batch such as B1."""
        return registry.call("batch_summary", {"batch_id": batch_id})

    @mcp.tool()
    def compare_devices(device_a: str, device_b: str) -> dict:
        """Grades of two devices side by side."""
        return registry.call("compare_devices", {"device_a": device_a, "device_b": device_b})

    return mcp


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    mcp = create_mcp(host=os.getenv("MCP_HOST", "127.0.0.1"), port=int(os.getenv("MCP_PORT", "8001")))
    mcp.run(transport=transport)  # "stdio" | "sse" | "streamable-http"


if __name__ == "__main__":
    main()
