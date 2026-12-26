"""A pretend AI provider that speaks the same streaming format as OpenAI/Groq/Gemini.

It plays back a script, one step per call. This lets us test Genie's own logic (tool calls,
the confirmation lock, streaming) without a real AI model.

A script step looks like:  {"text": "hello"}   or   {"calls": [{"name": "view_cart", "args": {}}]}
Inside args, "$confirmation_id" and "$order_id" are replaced by the latest such value that
appeared in a tool result (so the script can use ids it could not know in advance).
"""
import json
import re
import threading
import time

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse


def _latest(messages, key):
    for m in reversed(messages):
        if m.get("role") == "tool":
            found = re.findall(rf'"{key}":"([^"]+)"', m.get("content") or "")
            if found:
                return found[-1]
    return "none"


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "fake", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                                  "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


class FakeLLM:
    def __init__(self, port: int):
        self.port = port
        self.script: list[dict] = []
        self.requests: list[dict] = []
        app = FastAPI()

        @app.post("/v1/chat/completions")
        async def chat(request: Request):
            body = await request.json()
            self.requests.append(body)
            step = self.script.pop(0) if self.script else {"text": "(script finished)"}
            self.usage_asked = bool((body.get("stream_options") or {}).get("include_usage"))
            return StreamingResponse(self._stream(step, body["messages"], self.usage_asked), media_type="text/event-stream")

        self._server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def _stream(self, step, messages, usage=False):
        yield _chunk({"role": "assistant", "content": ""})
        for word in (step.get("text") or "").split(" "):
            if word:
                yield _chunk({"content": word + " "})
        for i, call in enumerate(step.get("calls") or []):
            args = json.dumps(call.get("args", {}))
            args = args.replace("$confirmation_id", _latest(messages, "confirmation_id"))
            args = args.replace("$order_id", _latest(messages, "order_id"))
            first = {"index": i, "id": f"call_{i}_{len(self.requests)}", "type": "function",
                     "function": {"name": call["name"], "arguments": ""}}
            if step.get("signature"):
                first["extra_content"] = {"google": {"thought_signature": step["signature"]}}
            yield _chunk({"tool_calls": [first]})
            half = len(args) // 2     # send the arguments in two pieces, like a real model does
            for piece in (args[:half], args[half:]):
                yield _chunk({"tool_calls": [{"index": i, "function": {"arguments": piece}}]})
        yield _chunk({}, "tool_calls" if step.get("calls") else "stop")
        if usage:
            yield "data: " + json.dumps({"id": "fake", "object": "chat.completion.chunk", "created": 0, "model": "fake", "choices": [],
                                         "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}}) + "\n\n"
        yield "data: [DONE]\n\n"

    def start(self):
        self._thread.start()
        for _ in range(100):
            if self._server.started:
                return
            time.sleep(0.05)
        raise RuntimeError("fake LLM did not start")

    def stop(self):
        self._server.should_exit = True