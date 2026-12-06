import json
import time

from openai import RateLimitError

SYSTEM = (
    "You are a notes assistant. Use the provided tools to search and read "
    "the user's notes, then answer briefly. Answer only from the notes."
)
MAX_TOOL_CHARS = 30000


def mcp_tools_to_openai(tools):
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.input_schema,
            },
        }
        for t in tools
    ]


def chat_with_retry(client, **kwargs):
    for wait in (5, 15, 30, None):
        try:
            if str(kwargs.get("model","")).startswith("qwen"): kwargs["reasoning_effort"]="none"
            return client.chat.completions.create(**kwargs)
        except RateLimitError:
            if wait is None:
                raise
            time.sleep(wait)


async def run_case(client, session, model, prompt, tools, max_steps=10):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": prompt},
    ]
    log = {
        "prompt": prompt,
        "tool_calls": [],
        "answer": "",
        "status": "ok",
        "steps": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "usage_missing": 0,
    }
    try:
        for step in range(max_steps):
            log["steps"] = step + 1
            r = chat_with_retry(client, model=model, messages=messages, tools=tools)
            if r.usage:
                log["prompt_tokens"] += r.usage.prompt_tokens
                log["completion_tokens"] += r.usage.completion_tokens
            else:
                log["usage_missing"] += 1
            msg = r.choices[0].message
            if not msg.tool_calls:
                log["answer"] = msg.content or ""
                return log
            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [
                        {
                            "id": tc.id, **({"extra_content": tc.model_extra["extra_content"]} if tc.model_extra and "extra_content" in tc.model_extra else {}),
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )
            for tc in msg.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                result = await session.call_tool(tc.function.name, args)
                text = result.content[0].text if result.content else ""
                log["tool_calls"].append(
                    {
                        "tool": tc.function.name,
                        "args": args,
                        "is_error": bool(result.is_error),
                        "result": text,
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": text[:MAX_TOOL_CHARS],
                    }
                )
        log["status"] = "step_limit"
    except Exception as e:
        log["status"] = "error"
        log["error"] = type(e).__name__ + ": " + (str(e) + " | " + getattr(getattr(e,"response",None),"text","")[:400])
    return log


