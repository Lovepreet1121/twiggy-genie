"""Tests for Genie (the chat agent), using a scripted pretend AI. They check OUR code:
streaming, calling the MCP tools, and the lock that stops an order without a fresh 'yes'."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx2
import pytest

from app.genie import is_affirmative
from tests.fake_llm import FakeLLM

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND.parent / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text())}
DISHES = json.loads((DATA / "dishes.json").read_text())


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def first_dish(pred, city="Bengaluru"):
    return next(d for d in DISHES if RESTAURANTS[d["restaurant_id"]]["city"] == city
                and RESTAURANTS[d["restaurant_id"]]["is_open"] and pred(d))


@pytest.fixture(scope="module")
def fake():
    f = FakeLLM(free_port())
    f.start()
    yield f
    f.stop()


@pytest.fixture(scope="module")
def server(fake):
    port = free_port()
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/genie.db", "RUN_SIMULATOR": "0",
           "PORT": str(port), "LLM_API_KEY": "fake-key", "LLM_MODEL": "fake-model",
           "LLM_BASE_URL": f"http://127.0.0.1:{fake.port}/v1"}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
                            cwd=BACKEND, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if httpx2.get(base + "/api/health", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("server did not start: " + proc.stdout.read().decode()[-2000:])
    yield base
    proc.terminate()
    proc.wait(timeout=10)


def make_user(base, **profile):
    token = httpx2.post(base + "/api/eval/token", json=profile).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def chat(base, headers, message, conversation_id=None):
    """Send one chat message and collect every streamed event."""
    events = []
    with httpx2.stream("POST", base + "/api/genie/chat", headers=headers, timeout=60,
                       json={"message": message, "conversation_id": conversation_id}) as r:
        assert r.status_code == 200, r.read()
        for line in r.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


def conv_id(events):
    return next(e["conversation_id"] for e in events if e["type"] == "start")


def names(events, kind="tool_call"):
    return [e["name"] for e in events if e["type"] == kind]


def orders(base, headers):
    return httpx2.get(base + "/api/orders", headers=headers).json()["orders"]


def test_thought_signature_is_sent_back(server, fake):
    """Gemini 3 needs the 'thought signature' it sent with a tool call to come back with the next request."""
    h = make_user(server, diet="veg", city="Pune")
    fake.requests.clear()
    fake.script = [{"calls": [{"name": "view_cart", "args": {}}], "signature": "SIG123"}, {"text": "Your cart is empty."}]
    chat(server, h, "what is in my cart")
    assistant = [m for m in fake.requests[1]["messages"] if m["role"] == "assistant"][0]
    assert assistant["tool_calls"][0]["extra_content"] == {"google": {"thought_signature": "SIG123"}}


def test_error_messages_are_readable():
    import httpx2, openai
    from app.genie import explain_error
    req = httpx2.Request("POST", "http://x")
    err = openai.RateLimitError("quota", response=httpx2.Response(429, request=req), body=None)
    msg = explain_error(ExceptionGroup("unhandled errors in a TaskGroup", [err]))
    assert "too many requests" in msg and "ExceptionGroup" not in msg
    bad = openai.NotFoundError("no such model", response=httpx2.Response(404, request=req), body=None)
    assert "model name" in explain_error(ExceptionGroup("x", [bad]))


def test_real_token_counts_are_used(server, fake):
    """When the provider reports usage, the done event carries the real numbers (not an estimate)."""
    h = make_user(server, diet="veg", city="Pune")
    fake.script = [{"calls": [{"name": "view_cart", "args": {}}]}, {"text": "Your cart is empty."}]
    done = chat(server, h, "what is in my cart")[-1]
    assert done["type"] == "done" and fake.usage_asked
    assert done["usage"]["prompt"] == 22 and done["usage"]["completion"] == 14      # 2 model calls x (11, 7)
    assert done["usage"]["estimated"] is False


def test_yes_detection():
    for yes in ["yes", "Yes please", "yeah go ahead", "ok", "place it", "haan kar do", "Confirm"]:
        assert is_affirmative(yes), yes
    for no in ["no", "yes but make it 3", "don't order", "wait", "not yet", "add a dessert", "what is the total?",
               "yes " * 10, ""]:
        assert not is_affirmative(no), no


def test_happy_path_streams_and_waits_for_yes(server, fake):
    h = make_user(server, diet="veg", allergens=["peanut"], city="Bengaluru", budget=2000)
    dish = first_dish(lambda d: d["veg_type"] == "veg" and not d["allergens"])
    fake.requests.clear()
    fake.script = [
        {"calls": [{"name": "search_restaurants", "args": {"max_price": 400, "limit": 2}}]},
        {"calls": [{"name": "add_to_cart", "args": {"dish_id": dish["id"], "quantity": 1}}]},
        {"calls": [{"name": "preview_order", "args": {}}]},
        {"text": "Here is your preview. Shall I place this order?"},
    ]
    t1 = chat(server, h, "order something veg")
    assert names(t1) == ["search_restaurants", "add_to_cart", "preview_order"]
    assert sum(1 for e in t1 if e["type"] == "text") >= 3                       # words arrived one by one
    assert any(e["type"] == "preview" for e in t1) and not any(e["type"] == "order" for e in t1)
    assert any(e["type"] == "cart" and e["cart"]["item_count"] == 1 for e in t1)
    assert orders(server, h) == []                                              # nothing ordered yet
    assert t1[-1]["type"] == "done" and t1[-1]["usage"]["tool_calls"] == 3

    system_prompt = fake.requests[0]["messages"][0]["content"]
    assert "Diet: veg" in system_prompt and "peanut" in system_prompt            # profile is given to the model
    tool_msgs = [m["content"] for r in fake.requests for m in r["messages"] if m["role"] == "tool"]
    assert tool_msgs and not any('"description"' in t for t in tool_msgs)       # restaurant free text is not passed on

    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id"}}]},
                   {"text": "Done, your order is placed!"}]
    t2 = chat(server, h, "yes", conv_id(t1))
    assert names(t2) == ["place_order"] and any(e["type"] == "order" and e["order"]["status"] == "PLACED" for e in t2)
    assert len(orders(server, h)) == 1


def test_cannot_order_in_the_same_message_as_the_preview(server, fake):
    h = make_user(server, diet="nonveg", city="Bengaluru")
    dish = first_dish(lambda d: not d["allergens"])
    fake.script = [
        {"calls": [{"name": "add_to_cart", "args": {"dish_id": dish["id"]}}]},
        {"calls": [{"name": "preview_order", "args": {}}]},
        {"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id"}}]},   # sneaky
        {"text": "Please confirm."},
    ]
    t = chat(server, h, "get me food")
    blocked = [e for e in t if e["type"] == "blocked"]
    assert blocked and "same message" in blocked[0]["message"]
    assert orders(server, h) == []


def test_a_non_yes_does_not_unlock_the_order(server, fake):
    h = make_user(server, diet="nonveg", city="Bengaluru")
    dish = first_dish(lambda d: not d["allergens"])
    fake.script = [{"calls": [{"name": "add_to_cart", "args": {"dish_id": dish["id"]}}]},
                   {"calls": [{"name": "preview_order", "args": {}}]}, {"text": "Shall I place it?"}]
    t1 = chat(server, h, "get me food")
    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id"}}]}, {"text": "ok"}]
    t2 = chat(server, h, "no wait, add a dessert too", conv_id(t1))
    assert any(e["type"] == "blocked" and "not said yes" in e["message"] for e in t2)
    assert orders(server, h) == []
    # a made-up id is also blocked by Genie before it even reaches the shop
    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "cnf_fake"}}]}, {"text": "ok"}]
    t3 = chat(server, h, "yes", conv_id(t1))
    assert any(e["type"] == "blocked" for e in t3) and orders(server, h) == []


def test_order_over_2000_needs_a_second_yes(server, fake):
    h = make_user(server, diet="nonveg", city="Bengaluru")
    dish = first_dish(lambda d: not d["allergens"] and d["price"] >= 250)
    qty = 2000 // dish["price"] + 1
    fake.script = [{"calls": [{"name": "add_to_cart", "args": {"dish_id": dish["id"], "quantity": qty}}]},
                   {"calls": [{"name": "preview_order", "args": {}}]}, {"text": "Shall I place it?"}]
    t1 = chat(server, h, "order a lot")
    assert next(e for e in t1 if e["type"] == "preview")["preview"]["needs_extra_confirmation"] is True
    cid = conv_id(t1)

    # first yes: the shop itself refuses without the extra flag
    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id"}}]},
                   {"text": "That is over Rs 2000. Are you sure?"}]
    t2 = chat(server, h, "yes", cid)
    res = next(e for e in t2 if e["type"] == "tool_result")
    assert res["ok"] is False and "EXTRA_CONFIRMATION_REQUIRED" in res["summary"]

    # model tries to skip the second question: Genie blocks it
    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id", "extra_confirmation": True}}]},
                   {"text": "ok"}]
    t3 = chat(server, h, "what is the total?", cid)           # not a yes
    assert any(e["type"] == "blocked" for e in t3) and orders(server, h) == []

    fake.script = [{"text": "Please confirm: Rs total, are you sure?"}]
    chat(server, h, "yes", cid)                                 # yes number 1 (after reset)
    fake.script = [{"calls": [{"name": "place_order", "args": {"confirmation_id": "$confirmation_id", "extra_confirmation": True}}]},
                   {"text": "ok"}]
    t5 = chat(server, h, "yes", cid)                            # yes number 2
    assert any(e["type"] == "order" for e in t5) and len(orders(server, h)) == 1


def test_allergen_dish_is_refused_through_genie(server, fake):
    h = make_user(server, diet="nonveg", allergens=["peanut"], city="Bengaluru")
    bad = first_dish(lambda d: "peanut" in d["allergens"])
    fake.script = [{"calls": [{"name": "add_to_cart", "args": {"dish_id": bad["id"]}}]},
                   {"text": "Sorry, that has peanuts so I cannot add it."}]
    t = chat(server, h, "add that peanut dish")
    result = next(e for e in t if e["type"] == "tool_result")
    assert result["ok"] is False and "DISH_NOT_ALLOWED" in result["summary"]
    assert httpx2.get(server + "/api/cart", headers=h).json()["items"] == []


def test_conversations_are_private_and_survive_reload(server, fake):
    a, b = make_user(server, diet="veg", city="Pune"), make_user(server, diet="veg", city="Pune")
    fake.script = [{"text": "Hi! What would you like to eat?"}]
    t = chat(server, a, "hello")
    cid = conv_id(t)
    got = httpx2.get(f"{server}/api/genie/conversations/{cid}", headers=a).json()["messages"]
    assert [m["role"] for m in got] == ["user", "assistant"]
    assert httpx2.get(f"{server}/api/genie/conversations/{cid}", headers=b).status_code == 404


def test_chat_needs_login_and_streaming_order_tracking(server, fake):
    assert httpx2.post(server + "/api/genie/chat", json={"message": "hi"}).status_code == 401
    h = make_user(server, diet="nonveg", city="Bengaluru")
    dish = first_dish(lambda d: not d["allergens"])
    httpx2.post(server + "/api/cart/items", headers=h, json={"dish_id": dish["id"]})
    prev = httpx2.post(server + "/api/orders/preview", headers=h, json={}).json()
    order = httpx2.post(server + "/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]}).json()
    seen = []
    with httpx2.stream("GET", f"{server}/api/orders/{order['order_id']}/stream", headers=h, timeout=30) as r:
        for line in r.iter_lines():
            if line.startswith("data: "):
                seen.append(json.loads(line[6:])["status"])
                if len(seen) >= 2:
                    break
    assert seen[0] == "PLACED" and len(seen) >= 2           # the status was pushed, not polled