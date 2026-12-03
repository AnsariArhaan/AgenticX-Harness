import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)
MODELS = [
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "baidu/ernie-5.5-flash-preview:free",
]
for model in MODELS:
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Say hi in 5 words."}],
        )
        print("OK  ", model, "|", r.choices[0].message.content, "|", r.usage.total_tokens, "tokens")
    except Exception as e:
        print("FAIL", model, "|", type(e).__name__, str(e)[:150])
