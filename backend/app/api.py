"""The REST API (what a normal website would call). Every route is a thin wrapper around
a function in services.py."""
import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import config, genie, services
from .db import SessionLocal, get_db
from .errors import ServiceError
from .models import User
from .schemas import (CartOut, EvalTokenIn, LoginIn, MenuOut, OrderListOut, OrderOut, PreviewOut,
                      ProfileOut, ProfileUpdateIn, SearchOut, SignupIn, TokenOut)

router = APIRouter(prefix="/api")


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    user = services.user_from_token(db, services.bearer_token(authorization))
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "missing or invalid bearer token"},
                            headers={"WWW-Authenticate": "Bearer"})
    return user


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    return {"status": "ok"}


# ---------------------------------------------------------------- auth + profile (M1)

@router.post("/auth/signup", response_model=TokenOut, status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    _, token = services.signup(db, body)
    return TokenOut(token=token)


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    return TokenOut(token=services.login(db, body.email, body.password))


@router.get("/me", response_model=ProfileOut)
def me(user: User = Depends(current_user)):
    return services.profile_out(user)


@router.put("/me", response_model=ProfileOut)
def update_me(body: ProfileUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.profile_out(services.update_profile(db, user, body))


@router.post("/eval/token", response_model=TokenOut)
def eval_token(body: EvalTokenIn, db: Session = Depends(get_db)):
    """For the judges' automated tests. Makes a fresh user and returns a token for /mcp."""
    if not config.ENABLE_EVAL_TOKEN:
        raise HTTPException(status_code=404, detail={"code": "DISABLED", "message": "not available"})
    return TokenOut(token=services.create_eval_user(db, body))


# ---------------------------------------------------------------- shop (M2)

@router.get("/restaurants", response_model=SearchOut)
def search(q: str | None = None, cuisine: str | None = None, city: str | None = None, veg_only: bool = False,
           max_price: int | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None,
           min_spice: int | None = None, max_spice: int | None = None,
           sort: Literal["rating", "eta", "price"] = "rating", limit: int = 10,
           dishes_per_restaurant: int = 3, include_closed: bool = False,
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.search_restaurants(
        db, user, query=q, cuisine=cuisine, city=city, veg_only=veg_only, max_price=max_price,
        min_rating=min_rating, max_eta_minutes=max_eta_minutes, min_spice=min_spice, max_spice=max_spice,
        sort=sort, limit=limit, dishes_per_restaurant=dishes_per_restaurant, include_closed=include_closed)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut)
def menu(restaurant_id: str, include_unsafe: bool = False, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return services.get_menu(db, user, restaurant_id, include_unsafe)


class CartAddIn(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: Literal["add", "set"] = "add"
    replace_cart: bool = False


@router.get("/cart", response_model=CartOut)
def cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.view_cart(db, user)


@router.post("/cart/items", response_model=CartOut)
def cart_add(body: CartAddIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.add_to_cart(db, user, body.dish_id, body.quantity, body.mode, body.replace_cart)


@router.delete("/cart", response_model=CartOut)
def cart_clear(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.clear_cart(db, user)


class PreviewIn(BaseModel):
    budget_limit: int | None = Field(default=None, description="Optional limit the user stated, in rupees")


class PlaceIn(BaseModel):
    confirmation_id: str
    extra_confirmation: bool = False


@router.post("/orders/preview", response_model=PreviewOut)
def order_preview(body: PreviewIn | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.preview_order(db, user, body.budget_limit if body else None)


@router.post("/orders", response_model=OrderOut, status_code=201)
def order_place(body: PlaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.place_order(db, user, body.confirmation_id, body.extra_confirmation)


@router.get("/orders", response_model=OrderListOut)
def orders(limit: int = 20, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.list_orders(db, user, limit)


@router.get("/orders/{order_id}", response_model=OrderOut)
def order_get(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def order_cancel(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.cancel_order(db, user, order_id)


# ---------------------------------------------------------------- live order tracking (SSE)

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@router.get("/orders/{order_id}/stream")
async def order_stream(order_id: str, user: User = Depends(current_user)):
    """Server-Sent Events: pushes a message every time the order status or time left changes."""
    user_id = user.id

    def fetch():
        with SessionLocal() as db:
            return services.track_order(db, db.get(User, user_id), order_id)

    async def events():
        last = None
        for _ in range(1800):                       # at most ~30 minutes
            try:
                order = await asyncio.to_thread(fetch)
            except ServiceError as err:
                yield f"data: {json.dumps({'error': err.as_dict()})}\n\n"
                return
            snapshot = (order.status, order.minutes_remaining)
            if snapshot != last:
                last = snapshot
                yield f"data: {order.model_dump_json()}\n\n"
            if order.status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(1)

    return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)


# ---------------------------------------------------------------- Genie chat (streaming)

class GenieChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


@router.post("/genie/chat")
async def genie_chat(body: GenieChatIn, authorization: str | None = Header(default=None),
                     user: User = Depends(current_user)):
    """Send one chat message. The answer streams back as Server-Sent Events (see genie.py)."""
    if genie.rate_limited(user.id):
        raise HTTPException(status_code=429, detail={"code": "RATE_LIMITED", "message": "too many messages, slow down"})
    token = services.bearer_token(authorization)

    async def events():
        async for event in genie.run_turn(user.id, token, body.conversation_id, body.message):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/genie/conversations/{conversation_id}")
def genie_conversation(conversation_id: str, user: User = Depends(current_user)):
    messages = genie.visible_history(user.id, conversation_id)
    if messages is None:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "no such conversation"})
    return {"conversation_id": conversation_id, "messages": messages}
