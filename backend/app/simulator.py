"""The fake delivery world. It moves orders along:

PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED

Timeline (in "delivery minutes" after the order is placed):
  0  PLACED
  1  ACCEPTED
  2  PREPARING
  2 + cooking time   OUT_FOR_DELIVERY
  the ETA            DELIVERED

One delivery minute lasts 60 / SIM_SPEED real seconds (default: 2 real seconds).
The status is worked out from the clock, so it is always right, even after a restart.
A background loop also saves the new status every couple of seconds.
"""
import asyncio
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import clock, config
from .models import Order

STATUS_FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE = {"PLACED", "ACCEPTED", "PREPARING"}
FINISHED = {"DELIVERED", "CANCELLED"}


def timeline(order) -> list[tuple[str, float]]:
    """(status, delivery-minute when it starts)"""
    out_for_delivery = 2 + order.max_prep_minutes
    delivered = max(order.eta_minutes, out_for_delivery + 3)
    return [("PLACED", 0), ("ACCEPTED", 1), ("PREPARING", 2),
            ("OUT_FOR_DELIVERY", out_for_delivery), ("DELIVERED", delivered)]


def sim_minutes_since(order, now) -> float:
    real_seconds = max(0.0, (now - order.created_at).total_seconds())
    return real_seconds * config.SIM_SPEED / 60.0


def advance(db: Session, order, now=None) -> bool:
    """Move one order to the status it should have right now. Returns True if it changed."""
    if order.status in FINISHED:
        return False
    now = now or clock.now()
    elapsed = sim_minutes_since(order, now)
    reached = [(s, m) for s, m in timeline(order) if elapsed >= m]
    new_status = reached[-1][0]
    if new_status == order.status:
        return False
    history = list(order.history or [])
    already = {h["status"] for h in history}
    for status, minute in reached:
        if status not in already:
            at = order.created_at + timedelta(seconds=minute * 60.0 / config.SIM_SPEED)
            history.append({"status": status, "at": clock.iso(at)})
    order.history = history
    order.status = new_status
    db.commit()
    return True


def minutes_remaining(order, now=None) -> int | None:
    if order.status == "CANCELLED":
        return None
    if order.status == "DELIVERED":
        return 0
    now = now or clock.now()
    delivered_at = timeline(order)[-1][1]
    return max(0, round(delivered_at - sim_minutes_since(order, now)))


def advance_all_active(db: Session) -> int:
    orders = db.scalars(select(Order).where(Order.status.notin_(FINISHED))).all()
    return sum(1 for o in orders if advance(db, o))


async def simulator_loop(session_factory) -> None:
    """Runs forever in the background while the server is up."""
    while True:
        try:
            def tick():
                with session_factory() as db:
                    advance_all_active(db)

            await asyncio.to_thread(tick)
        except Exception as exc:  # never let the loop die
            print("simulator error:", exc)
        await asyncio.sleep(2)
