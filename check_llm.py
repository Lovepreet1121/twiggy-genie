"""Tests your AI key and model directly, with no shop involved. Run:  python check_llm.py
It prints how many seconds each step takes and the provider's exact error, if any."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "backend"))
from app import config            # also reads your .env file
from openai import OpenAI

print("model:   ", config.LLM_MODEL or "(EMPTY! set LLM_MODEL in .env)")
print("base url:", config.LLM_BASE_URL)
print("key set: ", "yes" if config.LLM_API_KEY else "NO (set LLM_API_KEY in .env)")
print("effort:  ", config.LLM_REASONING_EFFORT or "(not set)")
if not (config.LLM_API_KEY and config.LLM_MODEL):
    sys.exit(1)
client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL, timeout=60, max_retries=0)
extra = {"reasoning_effort": config.LLM_REASONING_EFFORT} if config.LLM_REASONING_EFFORT else {}
tool = {"type": "function", "function": {"name": "search_food", "description": "Search food",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}}

def attempt(title, **kw):
    print(f"\n--- {title}")
    start = time.time()
    try:
        r = client.chat.completions.create(model=config.LLM_MODEL, temperature=0.2, **extra, **kw)
        msg = r.choices[0].message
        print(f"OK in {time.time() - start:.1f}s")
        print("  text:      ", (msg.content or "")[:100])
        print("  tool calls:", [(c.function.name, c.function.arguments) for c in (msg.tool_calls or [])])
    except Exception as exc:
        print(f"FAILED after {time.time() - start:.1f}s: {type(exc).__name__}: {str(exc)[:400]}")

attempt("1. plain question", messages=[{"role": "user", "content": "Say hello in 3 words."}])
attempt("2. question with a tool", tools=[tool], tool_choice="auto",
        messages=[{"role": "user", "content": "Find me a dosa"}])
