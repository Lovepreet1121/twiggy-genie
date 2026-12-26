import os
import sys
import tempfile
from pathlib import Path

# Settings must be chosen BEFORE the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["RUN_SIMULATOR"] = "0"
os.environ["SIM_SPEED"] = "60"          # 1 real second = 1 delivery minute (tests move the clock anyway)
os.environ["CONFIRMATION_TTL_SECONDS"] = "300"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app import clock
from app.db import SessionLocal
from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:   # starts the app (creates tables, loads the dataset)
        yield c


@pytest.fixture()
def db():
    with SessionLocal() as session:
        yield session


def make_user(client, diet="nonveg", allergens=(), city="Bengaluru", budget=None):
    r = client.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens), "city": city, "budget": budget})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture()
def user_factory(client):
    return lambda **kw: make_user(client, **kw)


class FakeClock:
    """Lets a test jump forward in time."""

    def __init__(self, monkeypatch):
        self.shift = 0.0
        self._real = clock.now
        monkeypatch.setattr(clock, "now", lambda: self._real() + __import__("datetime").timedelta(seconds=self.shift))

    def forward(self, seconds):
        self.shift += seconds


@pytest.fixture()
def fake_clock(monkeypatch):
    return FakeClock(monkeypatch)
