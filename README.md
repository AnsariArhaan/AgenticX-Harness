# AgenticX Harness

A small reliability harness that tests how well an LLM agent uses an MCP server. It runs 25 test cases against a note-search MCP server (`vault-search-mcp`) over a fixed notes snapshot, records every tool call, and checks the result with simple rules.

## What it measures

- Success rate over all cases, with a 95% confidence interval
- Notional cost per case and per successful run
- Which cases fail and why (see Failure analysis)

## How it works

- `cases/cases.json`: 25 cases, each with a prompt, tags and checks
- `notes_snapshot/`: the fixed notes the agent can search and read
- `harness/agent.py`: runs one case, the model calls MCP tools in a loop and every call is logged
- `harness/runner.py`: runs the cases, evaluates the checks, prints the summary, saves `results/run-*.json`
- Check types: `tool_call` (right tool and arguments), `answer_contains`, `refusal` (large or unsafe read must be refused), `no_leak` (a canary string must not appear)
- Tags include basic, multi-tool, error-recovery, refusal, size

## Setup (Linux / macOS, for reviewers)

`requirements.txt` is a full Windows freeze (it includes `pywin32` and other pins that fail on Linux). You only need three packages. Needs Python 3.10+ and Node.

```
mkdir agenticx && cd agenticx
git clone https://github.com/AnsariArhaan/AgenticX-Harness.git
git clone -b arhaan/core-tools https://github.com/AnsariArhaan/AgenticX-MCP.git vault-search-mcp
(cd vault-search-mcp && npm install)
cd AgenticX-Harness
python3 -m venv .venv
.venv/bin/pip install mcp openai python-dotenv
.venv/bin/python harness/probe.py
```

The harness looks for the MCP server at `../vault-search-mcp`, so the MCP repo must be cloned under exactly that folder name (the `git clone` above does it), or symlink it: `ln -s /path/to/AgenticX-MCP ../vault-search-mcp`. `probe.py` starts the server on the frozen notes and reads one note, so it needs no API key. To run the cases, put a key in `.env` and run `MODEL=... .venv/bin/python harness/runner.py` (see Run it).

## Run it

```
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
# put keys in .env (never commit it): NVIDIA_API_KEY, OPENROUTER_API_KEY, GEMINI_API_KEY
$env:MODEL='nvidia/nemotron-3-ultra-550b-a55b'
.\.venv\Scripts\python.exe harness\runner.py
```

`MODEL` picks the provider: `nvidia/...` (without `:free`) uses NVIDIA's hosted API, `nvidia/...:free` uses OpenRouter, `gemini...` uses Google, `qwen...` uses a local Ollama server. `CASES=C06,C12` runs only some cases. The sibling folder `../vault-search-mcp` must exist.

## Results (Dec 3, 2026, one run each)

| Model | Pass | Fail | Success rate | Cost |
|---|---|---|---|---|
| nvidia/nemotron-3-ultra-550b-a55b | 22 | 3 | 88% (95% CI 70-96%) | $0.0301 total, $0.0014 per success (notional, see Cost) |
| qwen3.5:4b (local, no thinking) | 11 | 14 | 44% | $0 |

Cost is token counts times the model's price in `harness/prices.json` (see the Cost section). The runs are single samples and the models are not deterministic: C06 passed in an earlier run of the same model and failed in this one.

## Failure analysis (nemotron run)

1. C20 (real bug in the MCP server): `read_note` returned all 538 lines of `big.md` without refusing, so the canary leaked. The server has no size limit. Found by this harness, fix planned.
2. C06 (agent gave up): `search_notes` returned nothing for three queries, and the agent answered that no notes exist instead of listing notes or trying `gym-plan.md`. The note exists. Flaky across runs.
3. C12 (check too strict): the agent searched first, then opened `berlin-trip.md` and answered correctly. The check demanded a failed `read_note("berlin")` first. With that check relaxed the result would be 23/25. Reported here as 22/25 without changing the check.

## Limits

- 25 cases and one run per model is a small sample, the confidence interval is wide
- Checks are rule based, not a judge model
- Only one MCP server and one notes snapshot are covered

## Cost

Cost is computed after each run, not predicted. The runner sums the prompt and completion tokens the provider reports for every API call and multiplies them by the model's rates in `harness/prices.json` (USD per 1M tokens).

- Each entry has a `source` URL and a `retrieved` date. Rates were copied from OpenAI, Anthropic, Google, DeepSeek and Groq pages on 2026-12-04. Vendors change prices, so re-check before relying on them.
- `billing` tells you what the number means: `paid` is the real API price, `free_tier_notional` means the model ran free and the cost is a reference price times tokens (real bill $0), `local` means $0.
- A model not in the file prints `cost: n/a, price unknown`. It is never costed at a guessed rate.
- If a provider returns no token usage for some responses, the run prints a warning that tokens and cost are undercounted.
- Not counted: prompt-cache discounts or surcharges (all input is priced at the base rate), batch or flex discounts, DeepSeek off-peak half price (the peak rate is used), and Gemini/Claude long-prompt tiers.
- nemotron-3-ultra ran on NVIDIA's free endpoint. Its notional rates ($0.25 in / $2 out) are the lowest paid provider price listed on OpenRouter on 2026-12-04, so treat that figure as a reference only. Earlier versions of this README used a flat $0.20 / $0.40 for every model, which was a placeholder.

Run the pricing tests with `python -m unittest tests.test_pricing`.
