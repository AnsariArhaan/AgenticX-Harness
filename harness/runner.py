import asyncio
import json
import math
import os
import time

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import OpenAI

import agent
import checks
import pricing

load_dotenv()
MODEL = os.environ.get("MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")
ROOT = os.getcwd()
SERVER = os.path.abspath(os.path.join(ROOT, "..", "vault-search-mcp"))
VAULT = os.path.join(ROOT, "notes_snapshot")


def wilson(k, n):
    if n == 0:
        return 0.0, 0.0
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


async def run_once(client, session, tools, case):
    log = await agent.run_case(client, session, MODEL, case["prompt"], tools)
    if log.get("status") == "error":
        print("   errored, waiting 30s, rerun once")
        await asyncio.sleep(30)
        log = await agent.run_case(client, session, MODEL, case["prompt"], tools)
        log["rerun"] = True
    return log


async def main():
    client = OpenAI(
        base_url=("https://integrate.api.nvidia.com/v1" if (MODEL.startswith("nvidia/") and not MODEL.endswith(":free")) else "https://generativelanguage.googleapis.com/v1beta/openai/" if MODEL.startswith("gemini") else ("http://localhost:11434/v1" if MODEL.startswith("qwen") else "https://openrouter.ai/api/v1")),
        api_key=(os.environ["NVIDIA_API_KEY"] if (MODEL.startswith("nvidia/") and not MODEL.endswith(":free")) else os.environ["GEMINI_API_KEY"] if MODEL.startswith("gemini") else ("ollama" if MODEL.startswith("qwen") else os.environ["OPENROUTER_API_KEY"])),
    )
    with open("cases/cases.json") as f:
        cases = json.load(f)
    only = os.environ.get("CASES")
    if only:
        want = only.split(",")
        cases = [c for c in cases if c["id"] in want]
    os.makedirs("results", exist_ok=True)
    out_path = os.path.join("results", "run-" + time.strftime("%Y%m%d-%H%M%S") + ".json")
    params = StdioServerParameters(
        command="npx.cmd" if os.name == "nt" else "npx",
        args=["tsx", "src/index.ts"],
        cwd=SERVER,
        env={**os.environ, "VAULT_DIR": VAULT},
    )
    rows = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = agent.mcp_tools_to_openai((await session.list_tools()).tools)
            for case in cases:
                log = await run_once(client, session, tools, case)
                if log.get("status") == "error":
                    verdict, res = "ERROR", []
                else:
                    ok, res = checks.evaluate(case, log)
                    verdict = "PASS" if ok else "FAIL"
                rows.append({"id": case["id"], "verdict": verdict, "checks": res, "log": log})
                print(case["id"], verdict, "steps=" + str(log.get("steps")), flush=True)
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump({"model": MODEL, "rows": rows}, f, indent=1)
                await asyncio.sleep(4)

    passed = sum(1 for r in rows if r["verdict"] == "PASS")
    failed = sum(1 for r in rows if r["verdict"] == "FAIL")
    errored = sum(1 for r in rows if r["verdict"] == "ERROR")
    valid = passed + failed
    lo, hi = wilson(passed, valid)
    tin = sum(r["log"].get("prompt_tokens", 0) for r in rows)
    tout = sum(r["log"].get("completion_tokens", 0) for r in rows)
    cost, cost_label = pricing.compute(MODEL, tin, tout)
    missing = sum(r["log"].get("usage_missing", 0) for r in rows)
    print("")
    print("MODEL", MODEL)
    print("pass", passed, "fail", failed, "errored", errored, "of", len(rows))
    if valid:
        print("success rate (errored excluded): %.0f%%  95%% CI %.0f%%-%.0f%%" % (100 * passed / valid, 100 * lo, 100 * hi))
    print("tokens in/out:", tin, tout)
    if cost is None:
        print("cost: n/a,", cost_label)
    else:
        print("cost: $%.4f, %s" % (cost, cost_label))
        if passed:
            print("cost per successful run: $%.4f" % (cost / passed))
    if missing:
        print("WARNING: %d API response(s) had no token usage, so tokens and cost are undercounted and unreliable" % missing)
    for r in rows:
        if r["verdict"] == "FAIL":
            bad = [i for i, v in enumerate(r["checks"]) if not v]
            print("FAIL", r["id"], "failed check index", bad)
    print("saved", out_path)


asyncio.run(main())

