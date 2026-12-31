"""Party content you can edit: duel games, drink rules and arena events.

Every row exists once per language (key + lang). The built-in rows come from
app/seed/duels.py; your own rows are marked custom and can be deleted.
"""

from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, JSONType


class DuelGame(Base):
    """What two tributes do to settle a duel.

    room: a real mini-game played in the room; the room says who won.
    dice: the arena decides with a roll: d20 + stat + 3 per matching skill, both sides.
    """

    __tablename__ = "duel_games"
    __table_args__ = (UniqueConstraint("key", "lang", name="uq_duel_games_key_lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80))
    lang: Mapped[str] = mapped_column(String(5), default="uk", server_default="uk")
    kind: Mapped[str] = mapped_column(String(10))  # room | dice
    # room: physical | mind | social | luck | drinking | talent ; dice: arena
    category: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)  # rules (room) or the scene (dice); {a} {b}
    win_text: Mapped[str | None] = mapped_column(Text)  # dice only: {winner} {loser}
    stat: Mapped[str | None] = mapped_column(String(20))  # dice only
    skills: Mapped[list[str]] = mapped_column(JSONType, default=list)  # dice only: +3 each
    terrains: Mapped[list[str]] = mapped_column(JSONType, default=list)  # empty = every arena
    both_sips: Mapped[int] = mapped_column(Integer, default=0)  # both players drink this much while playing
    min_day: Mapped[int] = mapped_column(Integer, default=1)
    weight: Mapped[int] = mapped_column(Integer, default=10)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    custom: Mapped[bool] = mapped_column(Boolean, default=False)


class DrinkRule(Base):
    """What the duel costs in drinks. One rule is drawn per duel and shown before it starts."""

    __tablename__ = "drink_rules"
    __table_args__ = (UniqueConstraint("key", "lang", name="uq_drink_rules_key_lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80))
    lang: Mapped[str] = mapped_column(String(5), default="uk", server_default="uk")
    title: Mapped[str] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)  # extra instruction; {winner} {loser}
    loser_sips: Mapped[int] = mapped_column(Integer, default=0)
    loser_shots: Mapped[int] = mapped_column(Integer, default=0)
    winner_sips: Mapped[int] = mapped_column(Integer, default=0)
    others_sips: Mapped[int] = mapped_column(Integer, default=0)  # everyone else (the fallen too)
    give_sips: Mapped[int] = mapped_column(Integer, default=0)  # the winner hands these out (not tracked)
    min_day: Mapped[int] = mapped_column(Integer, default=1)
    weight: Mapped[int] = mapped_column(Integer, default=10)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    custom: Mapped[bool] = mapped_column(Boolean, default=False)


class ArenaEvent(Base):
    """Something the arena throws at everyone between duels: a toast, a sponsor gift, a hazard."""

    __tablename__ = "arena_events"
    __table_args__ = (UniqueConstraint("key", "lang", name="uq_arena_events_key_lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80))
    lang: Mapped[str] = mapped_column(String(5), default="uk", server_default="uk")
    title: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)  # {name} = the target, if any
    phase: Mapped[str] = mapped_column(String(10), default="any")  # day | night | any
    # none | all | alive | fallen | random | lowest_hp | highest_hp | most_wins | last_loser | last_winner
    # | drunkest | soberest | tallest | shortest | oldest | youngest
    target: Mapped[str] = mapped_column(String(20), default="none")
    sips: Mapped[int] = mapped_column(Integer, default=0)  # for the target(s)
    shots: Mapped[int] = mapped_column(Integer, default=0)
    hp: Mapped[int] = mapped_column(Integer, default=0)  # + heals, - hurts (single targets only)
    others_sips: Mapped[int] = mapped_column(Integer, default=0)  # everyone alive except the target
    min_day: Mapped[int] = mapped_column(Integer, default=1)
    needs_fallen: Mapped[bool] = mapped_column(Boolean, default=False)  # only once someone has died
    terrains: Mapped[list[str]] = mapped_column(JSONType, default=list)
    weight: Mapped[int] = mapped_column(Integer, default=10)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    custom: Mapped[bool] = mapped_column(Boolean, default=False)
