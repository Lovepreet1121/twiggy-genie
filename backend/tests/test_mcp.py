"""Tests the MCP server through the REAL MCP client library, over real HTTP,
the same way Claude Desktop or MCP Inspector would talk to it."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import anyio
import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND.parent / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text())}
DISHES = json.loads((DATA / "dishes.json").read_text())


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    """Start the real server in its own process."""
    port = free_port()
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/mcp.db", "RUN_SIMULATOR": "0",
           "SIM_SPEED": "30"}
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


def token_for(base, **profile):
    return httpx2.post(base + "/api/eval/token", json=profile).json()["token"]


def mcp_client(base, token):
    http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30)
    return Client(streamable_http_client(base + "/mcp", http_client=http))


async def call(client, name, **args):
    result = await client.call_tool(name, args)
    return result


def run(coro):
    return anyio.run(lambda: coro)


def test_no_token_is_rejected(server):
    r = httpx2.post(server + "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                    headers={"Accept": "application/json, text/event-stream"})
    assert r.status_code == 401 and "Bearer" in r.headers["www-authenticate"]
    r = httpx2.post(server + "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                    headers={"Authorization": "Bearer nonsense", "Accept": "application/json, text/event-stream"})
    assert r.status_code == 401


def test_lists_the_eight_tools_with_typed_schemas(server):
    token = token_for(server, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    async def go():
        async with mcp_client(server, token) as c:
            tools = (await c.list_tools()).tools
            return {t.name: t for t in tools}

    tools = anyio.run(go)
    assert set(tools) == {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
                          "place_order", "track_order", "cancel_order"}
    for t in tools.values():
        assert t.input_schema["type"] == "object"
        assert t.output_schema, f"{t.name} has no output schema"
    assert "confirmation_id" in tools["place_order"].input_schema["properties"]
    assert "confirmation_id" in tools["preview_order"].output_schema["properties"]


def first_dish(pred, city="Bengaluru"):
    return next(d for d in DISHES if RESTAURANTS[d["restaurant_id"]]["city"] == city
                and RESTAURANTS[d["restaurant_id"]]["is_open"] and pred(d))


def test_order_flow_and_safety_through_mcp(server):
    token = token_for(server, diet="veg", allergens=["peanut"], city="Bengaluru", budget=2000)
    allergen_dish = first_dish(lambda d: "peanut" in d["allergens"])
    nonveg_dish = first_dish(lambda d: d["veg_type"] == "nonveg")
    good = first_dish(lambda d: d["veg_type"] == "veg" and not d["allergens"])

    async def go():
        out = {}
        async with mcp_client(server, token) as c:
            r = await c.call_tool("search_restaurants", {"max_price": 400, "limit": 3})
            out["search"] = r.structured_content
            r = await c.call_tool("get_menu", {"restaurant_id": "R001"})
            out["menu"] = r.structured_content
            r = await c.call_tool("add_to_cart", {"dish_id": allergen_dish["id"]})
            out["allergen"] = (r.is_error, r.content[0].text)
            r = await c.call_tool("add_to_cart", {"dish_id": nonveg_dish["id"]})
            out["nonveg"] = (r.is_error, r.content[0].text)
            r = await c.call_tool("place_order", {"confirmation_id": "cnf_made_up"})
            out["fake_confirmation"] = (r.is_error, r.content[0].text)
            r = await c.call_tool("add_to_cart", {"dish_id": good["id"], "quantity": 2})
            out["cart"] = r.structured_content
            r = await c.call_tool("preview_order", {})
            out["preview"] = r.structured_content
            r = await c.call_tool("place_order", {"confirmation_id": out["preview"]["confirmation_id"]})
            out["order"] = r.structured_content
            r = await c.call_tool("track_order", {"order_id": out["order"]["order_id"]})
            out["track"] = r.structured_content
            r = await c.call_tool("cancel_order", {"order_id": out["order"]["order_id"]})
            out["cancel"] = r.structured_content
        return out

    out = anyio.run(go)
    assert out["search"]["count"] >= 1
    assert out["menu"]["restaurant"]["restaurant_id"] == "R001"
    assert out["allergen"][0] is True and "DISH_NOT_ALLOWED" in out["allergen"][1] and "peanut" in out["allergen"][1]
    assert out["nonveg"][0] is True and "DISH_NOT_ALLOWED" in out["nonveg"][1]
    assert out["fake_confirmation"][0] is True and "INVALID_CONFIRMATION" in out["fake_confirmation"][1]
    assert out["cart"]["total"] == good["price"] * 2
    assert out["preview"]["confirmation_id"].startswith("cnf_")
    assert out["order"]["status"] == "PLACED"
    assert out["track"]["order_id"] == out["order"]["order_id"]
    assert out["cancel"]["status"] == "CANCELLED"


def test_two_users_do_not_share_carts_through_mcp(server):
    t1 = token_for(server, diet="nonveg", city="Mumbai")
    t2 = token_for(server, diet="nonveg", city="Mumbai")
    dish = first_dish(lambda d: not d["allergens"], city="Mumbai")

    async def go():
        async with mcp_client(server, t1) as a:
            await a.call_tool("add_to_cart", {"dish_id": dish["id"]})
        async with mcp_client(server, t2) as b:
            return (await b.call_tool("view_cart", {})).structured_content

    assert anyio.run(go)["items"] == []
