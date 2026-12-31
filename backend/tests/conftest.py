import os
import tempfile

os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp())

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import app
from app.seed.__main__ import seed_arenas, seed_content

BIOS = [
    "Grew up hunting deer with a bow in the forest. Quiet and patient.",
    "Champion boxer, strong but hot-tempered and loud.",
    "Nurse who knows every herb in the garden. Friendly, can't fight.",
    "Software developer, smart, lazy, never learned to swim.",
    "Marathon runner and climber from a mountain village up north.",
    "Charming actor, the class leader, afraid of the dark.",
]

# Fast in-memory SQLite by default; point at Postgres with TEST_DATABASE_URL to test the real thing.
TEST_DB = os.getenv("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def session_factory():
    kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool} if TEST_DB.startswith("sqlite") else {}
    engine = create_engine(TEST_DB, **kwargs)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        seed_arenas(s)
        seed_content(s)
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(session_factory):
    def override():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def make_tributes(client):
    def _make(n: int, **overrides) -> list[int]:
        ids = []
        for i in range(n):
            bio = BIOS[i % len(BIOS)]
            body = {"name": f"Tribute {i + 1}", "age": 16 + i * 3, "height_cm": 150 + i * 5, "bio": bio, **overrides}
            r = client.post("/api/tributes", json=body)
            assert r.status_code == 201, r.text
            ids.append(r.json()["id"])
        return ids

    return _make
