import asyncio
import json
import sys

import pytest

pytest.importorskip("mcp.server.mcpserver", exc_type=ImportError)


def test_server_over_stdio():
    """Start the real server and use it as an assistant would."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def session_script():
        server = StdioServerParameters(command=sys.executable, args=["-m", "dimensa.mcp_server"])
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                async def call(name, **arguments):
                    result = await session.call_tool(name, arguments)
                    return json.loads(result.content[0].text)

                return (
                    [tool.name for tool in (await session.list_tools()).tools],
                    await call("calculate", expression="0.5 * m * v^2", to="kJ",
                               variables={"m": "1200 kg", "v": "90 km/h"}),
                    await call("calculate", expression="80 kg * 9.81 m/s^2", to="J"),
                    await call("convert", value=90, from_unit="km/h", to_unit="m/s"),
                    await call("list_units"),
                    await call("calculate", expression="F = m * g_0", to="N", latex=True,
                               variables={"m": "80 ± 1 kg"}),
                )

    tools, energy, wrong, speed, units, measured = asyncio.run(asyncio.wait_for(session_script(), 30))
    assert sorted(tools) == ["calculate", "convert", "list_units"]
    assert energy['result'] == "375 kJ"
    assert wrong['hint'] == "To get energy (J), multiply by length (m)"
    assert speed['value'] == pytest.approx(25)
    assert 'N' in units['units']['force']
    assert measured['result'] == "(785 ± 10) N"
    assert measured['uncertainty'] == pytest.approx(9.80665)
    assert r"F &= m \cdot g_{0}" in measured['latex']
