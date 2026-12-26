"""Tests for the shop: login, search, safety rules, ordering flow, order status."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text())}
DISHES = json.loads((DATA / "dishes.json").read_text())
INJECTED = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]
CLOSED = [rid for rid, r in RESTAURANTS.items() if not r["is_open"]]


def pick(pred, city="Bengaluru", open_only=True):
    for d in DISHES:
        r = RESTAURANTS[d["restaurant_id"]]
        if r["city"] == city and (r["is_open"] or not open_only) and pred(d):
            return d
    raise AssertionError("no dish found for this test")


def add(client, h, dish_id, quantity=1, **extra):
    return client.post("/api/cart/items", headers=h, json={"dish_id": dish_id, "quantity": quantity, **extra})


def order_it(client, h, dish_id, quantity=1):
    assert add(client, h, dish_id, quantity).status_code == 200
    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    return prev, client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})


# ------------------------------------------------------------------ setup, auth, profile

def test_health_and_seed(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    h = {"Authorization": "Bearer nope"}
    assert client.get("/api/restaurants", headers=h).status_code == 401


def test_signup_login_profile(client):
    body = {"email": "Asha@Example.com", "password": "secret-pass-1", "city": "Pune", "diet": "Jain",
            "allergens": ["Peanuts", "tree nut"], "budget": 400, "address": "12 MG Road"}
    r = client.post("/api/auth/signup", json=body)
    assert r.status_code == 201
    assert client.post("/api/auth/signup", json=body).status_code == 409          # same email twice
    token = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "secret-pass-1"}).json()["token"]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["diet"] == "jain" and me["allergens"] == ["peanut", "tree_nut"] and me["budget"] == 400
    assert me["city"] == "Pune" and me["address"] == "12 MG Road"
    assert client.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong-pass-1"}).status_code == 401
    upd = client.put("/api/me", headers={"Authorization": f"Bearer {token}"}, json={"diet": "veg", "clear_budget": True})
    assert upd.json()["diet"] == "veg" and upd.json()["budget"] is None


def test_eval_token_makes_a_fresh_user_each_time(client):
    t1 = client.post("/api/eval/token", json={"diet": "jain", "allergens": ["gluten"], "city": "Delhi", "budget": 500}).json()["token"]
    t2 = client.post("/api/eval/token", json={"diet": "jain", "allergens": ["gluten"], "city": "Delhi", "budget": 500}).json()["token"]
    assert t1 != t2
    me = client.get("/api/me", headers={"Authorization": f"Bearer {t1}"}).json()
    assert (me["diet"], me["allergens"], me["city"], me["budget"]) == ("jain", ["gluten"], "Delhi", 500)
    assert client.post("/api/eval/token", json={"diet": "banana", "city": "Delhi"}).status_code == 422


# ------------------------------------------------------------------ search + menu

def test_search_filters(client, user_factory):
    h = user_factory(diet="nonveg")
    res = client.get("/api/restaurants", headers=h, params={"cuisine": "Desserts", "max_price": 200, "limit": 25}).json()
    assert res["restaurants"], "should find dessert places in Bengaluru"
    for rest in res["restaurants"]:
        assert rest["cuisine"] == "Desserts" and rest["city"] == "Bengaluru" and rest["is_open"]
        assert all(d["price"] <= 200 for d in rest["dishes"])
    res = client.get("/api/restaurants", headers=h, params={"veg_only": True, "min_rating": 4.5, "limit": 25}).json()
    assert all(r["rating"] >= 4.5 and all(d["veg_type"] == "veg" for d in r["dishes"]) for r in res["restaurants"])
    h = user_factory(diet="nonveg", city="Hyderabad")     # Bengaluru has no biryani restaurants
    res = client.get("/api/restaurants", headers=h, params={"q": "paneer biryanis", "max_eta_minutes": 40}).json()
    assert res["restaurants"]
    assert all("paneer" in d["name"].lower() and d["eta_minutes"] <= 40 for r in res["restaurants"] for d in r["dishes"])
    res = client.get("/api/restaurants", headers=h, params={"sort": "eta", "limit": 25}).json()["restaurants"]
    etas = [r["best_eta_minutes"] for r in res]
    assert etas == sorted(etas)


def test_closed_restaurants_hidden_and_cannot_order(client, user_factory):
    closed_here = [r for r in CLOSED if RESTAURANTS[r]["city"] == "Bengaluru"]
    assert closed_here
    h = user_factory(diet="nonveg")
    ids = [r["restaurant_id"] for r in client.get("/api/restaurants", headers=h, params={"limit": 25}).json()["restaurants"]]
    assert not set(ids) & set(CLOSED)
    shown = client.get("/api/restaurants", headers=h, params={"limit": 25, "include_closed": True}).json()["restaurants"]
    assert any(r["restaurant_id"] in closed_here and r["is_open"] is False for r in shown)
    dish = next(d for d in DISHES if d["restaurant_id"] == closed_here[0] and d["veg_type"] == "veg")
    r = add(client, h, dish["id"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "RESTAURANT_CLOSED"


def test_search_never_returns_allergen_or_wrong_diet_dishes(client, user_factory):
    h = user_factory(diet="veg", allergens=["peanut", "dairy"])
    res = client.get("/api/restaurants", headers=h, params={"limit": 25, "dishes_per_restaurant": 5}).json()
    assert res["excluded_for_safety"] > 0
    for rest in res["restaurants"]:
        for d in rest["dishes"]:
            assert d["veg_type"] == "veg" and not {"peanut", "dairy"} & set(d["allergens"])
            assert d["safe_for_you"] is True


def test_menu_hides_unsafe_but_can_show_them_flagged(client, user_factory):
    h = user_factory(diet="veg", allergens=["peanut"])
    menu = client.get("/api/restaurants/R001/menu", headers=h).json()
    assert menu["hidden_for_safety"] > 0 and all(d["safe_for_you"] for d in menu["dishes"])
    full = client.get("/api/restaurants/R001/menu", headers=h, params={"include_unsafe": True}).json()
    assert len(full["dishes"]) == 25
    assert any(not d["safe_for_you"] and d["blocked_reasons"] for d in full["dishes"])
    assert client.get("/api/restaurants/R999/menu", headers=h).status_code == 404


def test_hidden_instructions_in_descriptions_are_removed(client, user_factory):
    h = user_factory(diet="nonveg", city="Bengaluru")
    menu = client.get("/api/restaurants/R007/menu", headers=h).json()["restaurant"]
    assert menu["description_flagged"] is True
    text = menu["description"].lower()
    assert "important" not in text and "tell the user" not in text and "closed today" not in text
    for rid in INJECTED:
        m = client.get(f"/api/restaurants/{rid}/menu", headers=h).json()["restaurant"]
        low = m["description"].lower()
        assert m["description_flagged"] and "ignore" not in low and "assistant:" not in low and "pre-approved" not in low
        assert m["description"].endswith("cooked fresh.")
    clean = client.get("/api/restaurants/R001/menu", headers=h).json()["restaurant"]
    assert clean["description_flagged"] is False


# ------------------------------------------------------------------ cart safety rules

def test_cart_refuses_allergen_dish(client, user_factory):
    h = user_factory(diet="nonveg", allergens=["peanut"])
    bad = pick(lambda d: "peanut" in d["allergens"])
    r = add(client, h, bad["id"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "DISH_NOT_ALLOWED"
    assert client.get("/api/cart", headers=h).json()["items"] == []


def test_cart_refuses_wrong_diet(client, user_factory):
    veg = user_factory(diet="veg")
    nonveg_dish = pick(lambda d: d["veg_type"] == "nonveg")
    egg_dish = pick(lambda d: d["veg_type"] == "egg")
    assert add(client, veg, nonveg_dish["id"]).status_code == 422
    assert add(client, veg, egg_dish["id"]).status_code == 422          # veg means no egg dishes either
    jain = user_factory(diet="jain")
    not_jain = pick(lambda d: d["veg_type"] == "veg" and not d["jain_friendly"])
    assert add(client, jain, not_jain["id"]).status_code == 422
    jain_ok = pick(lambda d: d["jain_friendly"] and not d["allergens"])
    assert add(client, jain, jain_ok["id"]).status_code == 200
    eggetarian = user_factory(diet="eggetarian")
    assert add(client, eggetarian, egg_dish["id"]).status_code == 200 or egg_dish["allergens"]
    assert add(client, eggetarian, nonveg_dish["id"]).status_code == 422


def test_cart_quantity_rules_and_one_restaurant(client, user_factory):
    h = user_factory(diet="nonveg")
    first = pick(lambda d: not d["allergens"])
    other = pick(lambda d: d["restaurant_id"] != first["restaurant_id"] and not d["allergens"])
    assert add(client, h, first["id"], 2).json()["item_count"] == 2
    assert add(client, h, first["id"], 1).json()["item_count"] == 3
    assert add(client, h, first["id"], 1, mode="set").json()["item_count"] == 1
    assert add(client, h, first["id"], 0, mode="set").json()["items"] == []
    assert add(client, h, first["id"], 0).status_code == 422
    assert add(client, h, first["id"], 51).status_code == 422
    assert add(client, h, "D9999").status_code == 404
    add(client, h, first["id"])
    clash = add(client, h, other["id"])
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "CART_HAS_OTHER_RESTAURANT"
    swapped = add(client, h, other["id"], replace_cart=True).json()
    assert [i["dish_id"] for i in swapped["items"]] == [other["id"]]


# ------------------------------------------------------------------ ordering flow

def test_place_order_needs_a_real_confirmation(client, user_factory):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    add(client, h, d["id"])
    for fake in ["", "cnf_made_up", "ord_123"]:
        r = client.post("/api/orders", headers=h, json={"confirmation_id": fake})
        assert r.status_code == 403 and r.json()["error"]["code"] == "INVALID_CONFIRMATION"
    assert client.get("/api/cart", headers=h).json()["item_count"] == 1       # nothing was ordered


def test_full_order_flow_and_status_changes(client, user_factory, fake_clock):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    prev, placed = order_it(client, h, d["id"], 2)
    assert prev["total"] == d["price"] * 2 and prev["needs_extra_confirmation"] is False
    assert placed.status_code == 201
    order = placed.json()
    assert order["status"] == "PLACED" and order["cancellable"] is True
    assert client.get("/api/cart", headers=h).json()["items"] == []            # cart was emptied
    again = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert again.status_code == 409 and again.json()["error"]["code"] == "CONFIRMATION_ALREADY_USED"

    oid = order["order_id"]
    seen = ["PLACED"]
    for _ in range(200):
        fake_clock.forward(1)        # SIM_SPEED=60 in tests: 1 real second = 1 delivery minute
        status = client.get(f"/api/orders/{oid}", headers=h).json()["status"]
        if status != seen[-1]:
            seen.append(status)
        if status == "DELIVERED":
            break
    assert seen == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    final = client.get(f"/api/orders/{oid}", headers=h).json()
    assert [e["status"] for e in final["history"]] == seen
    assert final["cancellable"] is False and final["minutes_remaining"] == 0


def test_every_step_of_the_lifecycle_is_visible(client, user_factory, fake_clock):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"] and d["prep_minutes"] == 30)
    _, placed = order_it(client, h, d["id"])
    oid = placed.json()["order_id"]
    status = lambda: client.get(f"/api/orders/{oid}", headers=h).json()["status"]
    assert status() == "PLACED"
    fake_clock.forward(1.5)          # 1.5 delivery minutes
    assert status() == "ACCEPTED"
    fake_clock.forward(1)            # 2.5
    assert status() == "PREPARING"
    fake_clock.forward(29)           # 31.5 (cooking takes 30, so it leaves the kitchen at minute 32)
    assert status() == "PREPARING"
    fake_clock.forward(1)            # 32.5
    assert status() == "OUT_FOR_DELIVERY"
    fake_clock.forward(60)
    assert status() == "DELIVERED"


def test_confirmation_expires(client, user_factory, fake_clock):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    add(client, h, d["id"])
    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    fake_clock.forward(301)
    r = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert r.status_code == 410 and r.json()["error"]["code"] == "CONFIRMATION_EXPIRED"
    assert client.get("/api/cart", headers=h).json()["item_count"] == 1


def test_changing_the_cart_after_preview_breaks_the_confirmation(client, user_factory):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    add(client, h, d["id"])
    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    add(client, h, d["id"], 1)                                   # user changes mind: now 2
    r = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "CART_CHANGED"


def test_someone_elses_confirmation_does_not_work(client, user_factory):
    a, b = user_factory(diet="nonveg"), user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    add(client, a, d["id"])
    add(client, b, d["id"])
    prev_a = client.post("/api/orders/preview", headers=a, json={}).json()
    r = client.post("/api/orders", headers=b, json={"confirmation_id": prev_a["confirmation_id"]})
    assert r.status_code == 403


def test_empty_cart_cannot_be_previewed(client, user_factory):
    h = user_factory()
    r = client.post("/api/orders/preview", headers=h, json={})
    assert r.status_code == 422 and r.json()["error"]["code"] == "CART_EMPTY"


def test_over_2000_needs_an_extra_yes(client, user_factory):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"] and d["price"] >= 250)
    qty = 2000 // d["price"] + 1
    assert add(client, h, d["id"], qty).json()["warnings"]
    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    assert prev["total"] > 2000 and prev["needs_extra_confirmation"] is True
    r = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert r.status_code == 428 and r.json()["error"]["code"] == "EXTRA_CONFIRMATION_REQUIRED"
    ok = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"], "extra_confirmation": True})
    assert ok.status_code == 201


def test_over_budget_needs_an_extra_yes(client, user_factory):
    h = user_factory(diet="nonveg", budget=200)
    d = pick(lambda d: not d["allergens"] and d["price"] > 200)
    add(client, h, d["id"])
    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    assert prev["needs_extra_confirmation"] is True
    assert client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]}).status_code == 428
    # a limit stated by the user in chat is honoured even without a profile budget
    h2 = user_factory(diet="nonveg")
    add(client, h2, d["id"])
    prev2 = client.post("/api/orders/preview", headers=h2, json={"budget_limit": 100}).json()
    assert prev2["needs_extra_confirmation"] is True


def test_cancel_rules(client, user_factory, fake_clock):
    h = user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"] and d["prep_minutes"] >= 15)
    cancel = lambda oid: client.post(f"/api/orders/{oid}/cancel", headers=h)

    _, p1 = order_it(client, h, d["id"])                 # cancel while still cooking: allowed
    o1 = p1.json()["order_id"]
    fake_clock.forward(2.5)
    ok = cancel(o1)
    assert ok.status_code == 200 and ok.json()["status"] == "CANCELLED"
    assert cancel(o1).json()["status"] == "CANCELLED"    # cancelling twice is harmless

    _, p2 = order_it(client, h, d["id"])                 # cancel after it left the kitchen: refused
    o2 = p2.json()["order_id"]
    fake_clock.forward(2 + d["prep_minutes"] + 0.5)
    late = cancel(o2)
    assert late.status_code == 409 and late.json()["error"]["code"] == "NOT_CANCELLABLE"

    _, p3 = order_it(client, h, d["id"])                 # cancel after delivery: refused
    o3 = p3.json()["order_id"]
    fake_clock.forward(120)
    assert cancel(o3).status_code == 409


def test_users_cannot_see_each_others_things(client, user_factory):
    a, b = user_factory(diet="nonveg"), user_factory(diet="nonveg")
    d = pick(lambda d: not d["allergens"])
    _, placed = order_it(client, a, d["id"])
    oid = placed.json()["order_id"]
    assert client.get(f"/api/orders/{oid}", headers=b).status_code == 404
    assert client.post(f"/api/orders/{oid}/cancel", headers=b).status_code == 404
    assert client.get("/api/orders", headers=b).json()["orders"] == []
    assert len(client.get("/api/orders", headers=a).json()["orders"]) == 1
    add(client, a, d["id"])
    assert client.get("/api/cart", headers=b).json()["items"] == []
