"""Load the 120 restaurants and 3,000 dishes from data/*.json into the database (only once)."""
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .models import Dish, Restaurant


def seed_if_empty(db: Session) -> bool:
    if db.scalar(select(func.count()).select_from(Restaurant)):
        return False
    restaurants = json.loads((config.DATA_DIR / "restaurants.json").read_text())
    dishes = json.loads((config.DATA_DIR / "dishes.json").read_text())
    for r in restaurants:
        db.add(Restaurant(
            id=r["id"], name=r["name"], city=r["city"], cuisine=r["cuisine"],
            description=r["description"], lat=r["lat"], lng=r["lng"], rating=r["rating"],
            open_hours=r["open_hours"], is_open=bool(r["is_open"]), price_band=r["price_band"],
        ))
    db.flush()
    for d in dishes:
        db.add(Dish(
            id=d["id"], restaurant_id=d["restaurant_id"], name=d["name"], veg_type=d["veg_type"],
            jain_friendly=bool(d["jain_friendly"]), spice_level=d["spice_level"],
            allergens=list(d["allergens"]), price=d["price"], prep_minutes=d["prep_minutes"],
            rating=d["rating"],
        ))
    db.commit()
    return True
