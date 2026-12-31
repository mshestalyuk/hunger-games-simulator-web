"""Idempotent seed: `python -m app.seed`. Inserts missing arenas by name; never overwrites."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Arena, EventTemplate, PartyTask
from app.schemas.content import EventTemplateIn
from app.seed.arenas import ARENAS
from app.seed.events import EVENTS, TASKS
from app.seed.events_uk import TASKS_UK, translate_event


def seed_arenas(session: Session) -> int:
    existing = set(session.scalars(select(Arena.name)))
    added = 0
    for data in ARENAS:
        if data["name"] not in existing:
            session.add(Arena(**data))
            added += 1
    session.commit()
    return added


def seed_content(session: Session) -> tuple[int, int]:
    """Adds built-in events (by key + language) and party tasks (by text + language) that aren't
    there yet, in English and Ukrainian. Never overwrites, so your edits and on/off switches
    survive restarts."""
    existing = set(session.execute(select(EventTemplate.key, EventTemplate.lang)).tuples())
    events = 0
    for lang, items in (("en", EVENTS), ("uk", [translate_event(e) for e in EVENTS])):
        for data in items:
            if (data["key"], lang) not in existing:
                valid = EventTemplateIn.model_validate({**data, "lang": lang})  # fail loudly on a broken event
                session.add(EventTemplate(**valid.model_dump(), custom=False))
                events += 1
    texts = set(session.execute(select(PartyTask.text, PartyTask.lang)).tuples())
    tasks = 0
    for lang, items in (("en", TASKS), ("uk", TASKS_UK)):
        for data in items:
            if (data["text"], lang) not in texts:
                session.add(PartyTask(custom=False, lang=lang, **{"needs_opponent": False, "sips": 1, **data}))
                tasks += 1
    session.commit()
    return events, tasks


if __name__ == "__main__":
    with SessionLocal() as s:
        print(f"Seeded {seed_arenas(s)} new arena(s).")
        events, tasks = seed_content(s)
        print(f"Seeded {events} new event(s) and {tasks} new party task(s).")
