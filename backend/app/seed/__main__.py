"""Idempotent seed: `python -m app.seed`. Inserts missing arenas by name; never overwrites."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Arena
from app.seed.arenas import ARENAS


def seed_arenas(session: Session) -> int:
    existing = set(session.scalars(select(Arena.name)))
    added = 0
    for data in ARENAS:
        if data["name"] not in existing:
            session.add(Arena(**data))
            added += 1
    session.commit()
    return added


if __name__ == "__main__":
    with SessionLocal() as s:
        print(f"Seeded {seed_arenas(s)} new arena(s).")
