import asyncio
import json
import os

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import OpenAI

import agent

load_dotenv()
MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
ROOT = os.getcwd()
SERVER = os.path.abspath(os.path.join(ROOT, "..", "vault-search-mcp"))
VAULT = os.path.join(ROOT, "notes_snapshot")
case_id = os.environ.get("CASE", "C01")


async def main():
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    )
    with open("cases/cases.json") as f:
        case = [c for c in json.load(f) if c["id"] == case_id][0]
    params = StdioServerParameters(
        command="npx.cmd" if os.name == "nt" else "npx",
        args=["tsx", "src/index.ts"],
        cwd=SERVER,
        env={**os.environ, "VAULT_DIR": VAULT},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = agent.mcp_tools_to_openai((await session.list_tools()).tools)
            log = await agent.run_case(client, session, MODEL, case["prompt"], tools)
            print(json.dumps(log, indent=2)[:3000])


asyncio.run(main())
