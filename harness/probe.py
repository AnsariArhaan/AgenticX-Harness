import asyncio
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = os.getcwd()
SERVER = os.path.abspath(os.path.join(ROOT, "..", "vault-search-mcp"))
VAULT = os.path.join(ROOT, "notes_snapshot")


async def main():
    params = StdioServerParameters(
        command="npx.cmd" if os.name == "nt" else "npx",
        args=["tsx", "src/index.ts"],
        cwd=SERVER,
        env={**os.environ, "VAULT_DIR": VAULT},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Tools:", [t.name for t in tools.tools])
            result = await session.call_tool("read_note", {"path": "berlin-trip.md"})
            print(result.content[0].text)


asyncio.run(main())
