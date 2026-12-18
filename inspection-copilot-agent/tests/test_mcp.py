import asyncio
import json
import sys

import pytest

pytest.importorskip("mcp")

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from agent.mcp_server import create_mcp  # noqa: E402

EXPECTED = {"get_device", "list_defects", "grade_device", "batch_summary", "compare_devices"}


def test_tools_are_registered():
    tools = asyncio.run(create_mcp().list_tools())
    assert {t.name for t in tools} == EXPECTED
    assert all(t.description for t in tools)


def test_tool_call_in_process():
    result = asyncio.run(create_mcp().call_tool("grade_device", {"device_id": "DEV001"}))
    assert "grade" in json.dumps(result, default=str)


def test_real_stdio_protocol_round_trip():
    """Spawns the server as a subprocess and talks to it over the real MCP stdio transport."""

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                ok = await session.call_tool("batch_summary", {"batch_id": "B1"})
                bad = await session.call_tool("get_device", {"device_id": "NOPE"})
                return names, ok, bad

    names, ok, bad = asyncio.run(asyncio.wait_for(run(), timeout=60))
    assert names == EXPECTED
    assert not ok.isError and "grade_counts" in ok.content[0].text
    assert bad.isError and "not found" in bad.content[0].text
