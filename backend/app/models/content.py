"""Game content you can edit: event templates and party tasks (challenges, dares, toasts).

Used by the built-in Gamemaker (party mode without an AI). See app/seed/events.py for
the format and lots of examples.
"""

from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, JSONType


class EventTemplate(Base):
    __tablename__ = "event_templates"
    __table_args__ = (UniqueConstraint("key", "lang", name="uq_event_templates_key_lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80))  # stable slug; the same key exists once per language
    lang: Mapped[str] = mapped_column(String(5), default="en", server_default="en")
    title: Mapped[str] = mapped_column(String(120))
    phase: Mapped[str] = mapped_column(String(10), default="any")  # day | night | any
    terrains: Mapped[list[str]] = mapped_column(JSONType, default=list)  # empty = every arena
    # Who else is in the scene: none | rival (not allied) | ally | any
    other: Mapped[str] = mapped_column(String(10), default="none")
    # Extra conditions, e.g. {"has_item": ["bow"], "thirst_min": 40, "min_day": 2, "min_alive": 3}
    requires: Mapped[dict] = mapped_column(JSONType, default=dict)
    # Addressed to the player; placeholders: {name} {other} {item} {arena}
    prompt: Mapped[str] = mapped_column(Text)
    # [{key, label, check?: {stat, dc, skills} | {stat, vs}, success: outcome, failure: outcome}]
    # or [{key, label, outcome}] for options without a roll
    options: Mapped[list[dict]] = mapped_column(JSONType)
    weight: Mapped[int] = mapped_column(Integer, default=10)  # relative chance
    deadliness: Mapped[int] = mapped_column(Integer, default=1)  # 0-3; deadlier events show up more late in the game
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    custom: Mapped[bool] = mapped_column(Boolean, default=False)  # added by you, not the seed


class PartyTask(Base):
    __tablename__ = "party_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    lang: Mapped[str] = mapped_column(String(5), default="en", server_default="en")
    kind: Mapped[str] = mapped_column(String(20))  # challenge | dare | toast
    text: Mapped[str] = mapped_column(Text)
    needs_opponent: Mapped[bool] = mapped_column(Boolean, default=False)  # challenges against another player
    sips: Mapped[int] = mapped_column(Integer, default=1)  # toasts: how much everyone drinks
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    custom: Mapped[bool] = mapped_column(Boolean, default=False)
