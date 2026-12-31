"""Idempotent seed: `python -m app.seed`. Inserts missing arenas and built-in party content;
never overwrites, so your edits and on/off switches survive restarts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Arena, ArenaEvent, DrinkRule, DuelGame
from app.schemas.content import ArenaEventIn, DrinkRuleIn, DuelGameIn
from app.seed.arenas import ARENAS
from app.seed.duels import ARENA_EVENTS, DICE_DUELS, DRINK_RULES, ROOM_GAMES

CONTENT = (
    (DuelGame, DuelGameIn, ROOM_GAMES + DICE_DUELS),
    (DrinkRule, DrinkRuleIn, DRINK_RULES),
    (ArenaEvent, ArenaEventIn, ARENA_EVENTS),
)


def seed_arenas(session: Session) -> int:
    existing = set(session.scalars(select(Arena.name)))
    added = 0
    for data in ARENAS:
        if data["name"] not in existing:
            session.add(Arena(**data))
            added += 1
    session.commit()
    return added


def seed_content(session: Session) -> dict[str, int]:
    """Adds built-in rows (by key + language) that aren't there yet. Returns how many per table."""
    added = {}
    for model, schema, rows in CONTENT:
        existing = set(session.execute(select(model.key, model.lang)).all())
        n = 0
        for data in rows:
            if (data["key"], data["lang"]) not in existing:
                valid = schema.model_validate(data)  # fail loudly on a broken built-in row
                session.add(model(**valid.model_dump(), custom=False))
                n += 1
        added[model.__tablename__] = n
    session.commit()
    return added


if __name__ == "__main__":
    with SessionLocal() as s:
        print(f"Seeded {seed_arenas(s)} new arena(s).")
        for table, n in seed_content(s).items():
            print(f"Seeded {n} new row(s) into {table}.")
