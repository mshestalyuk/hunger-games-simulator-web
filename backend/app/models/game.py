from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, JSONType
from app.models.arena import Arena
from app.models.tribute import Tribute


class GameMode:
    CLASSIC = "classic"  # hardcoded events, offline, bots allowed
    PARTY = "party"  # duels between real players, drinking game


class GameStatus:
    IN_PROGRESS = "in_progress"  # ready to advance to the next turn
    AWAITING_CHOICES = "awaiting_choices"  # human players must decide before advancing
    FINISHED = "finished"


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    arena_id: Mapped[int] = mapped_column(ForeignKey("arenas.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(30), default=GameStatus.IN_PROGRESS)
    turn: Mapped[int] = mapped_column(Integer, default=0)  # 1 = Day 1, 2 = Night 1, 3 = Day 2 ...
    seed: Mapped[int] = mapped_column(Integer)  # makes classic games replayable
    mode: Mapped[str] = mapped_column(String(20), default=GameMode.CLASSIC, server_default=GameMode.CLASSIC)

    locale: Mapped[str] = mapped_column(String(5), default="en", server_default="en")  # game texts: en | uk

    # Party (duel) mode
    # stage: what the screen shows right now (a duel, its result, an arena event, day/night...)
    stage: Mapped[dict | None] = mapped_column(JSONType)
    # plan: the engine's bookkeeping (day, phase, who has fought today, last duel...)
    plan: Mapped[dict] = mapped_column(JSONType, default=dict, server_default=text("'{}'"))
    max_shots: Mapped[int] = mapped_column(Integer, default=3, server_default="3")  # per player; extra shots become sips
    max_sips: Mapped[int] = mapped_column(Integer, default=30, server_default="30")  # per player; beyond this: water
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    arena: Mapped[Arena] = relationship()
    participants: Mapped[list["Participant"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="Participant.id"
    )
    events: Mapped[list["GameEvent"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="GameEvent.id"
    )
    choices: Mapped[list["Choice"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="Choice.id"
    )
    drinks: Mapped[list["Drink"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="Drink.id"
    )

    @property
    def day(self) -> int:
        if self.mode == GameMode.PARTY:
            return (self.plan or {}).get("day", 0)
        return (self.turn + 1) // 2

    @property
    def phase(self) -> str:
        if self.mode == GameMode.PARTY:
            return (self.plan or {}).get("phase", "night")
        return "day" if self.turn % 2 == 1 else "night"

    @property
    def pending_choices(self) -> list["Choice"]:
        return [c for c in self.choices if c.status == ChoiceStatus.PENDING]


class Participant(Base):
    """A tribute's state inside one game."""

    __tablename__ = "participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    tribute_id: Mapped[int] = mapped_column(ForeignKey("tributes.id", ondelete="RESTRICT"))
    controller: Mapped[str] = mapped_column(String(10), default="bot")  # "human" | "bot"

    alive: Mapped[bool] = mapped_column(Boolean, default=True)
    health: Mapped[int] = mapped_column(Integer, default=100)
    hunger: Mapped[int] = mapped_column(Integer, default=0)  # 0 fed .. 100 starving
    thirst: Mapped[int] = mapped_column(Integer, default=0)  # 0 fine .. 100 dying of thirst
    inventory: Mapped[list[str]] = mapped_column(JSONType, default=list)
    alliance_id: Mapped[int | None] = mapped_column(Integer)
    kills: Mapped[int] = mapped_column(Integer, default=0)

    placement: Mapped[int | None] = mapped_column(Integer)  # 1 = winner
    death_turn: Mapped[int | None] = mapped_column(Integer)
    death_cause: Mapped[str | None] = mapped_column(String(255))
    sober: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")  # drinks become water

    game: Mapped[Game] = relationship(back_populates="participants")
    tribute: Mapped[Tribute] = relationship(lazy="joined")
    drinks: Mapped[list["Drink"]] = relationship(back_populates="participant", order_by="Drink.id")

    @property
    def sips(self) -> int:
        return sum(d.sips for d in self.drinks if not d.non_alcoholic)

    @property
    def shots(self) -> int:
        return sum(d.shots for d in self.drinks if not d.non_alcoholic)

    @property
    def name(self) -> str:
        return self.tribute.name

    @property
    def photo_url(self) -> str | None:
        return self.tribute.photo_url

    # the tribute card (the parade at the start of a party game)
    @property
    def age(self) -> int | None:
        return self.tribute.age

    @property
    def height_cm(self) -> int | None:
        return self.tribute.height_cm

    @property
    def bio(self) -> str:
        return self.tribute.bio

    @property
    def skills(self) -> list[str]:
        return list(self.tribute.skills or [])

    @property
    def stats(self) -> dict[str, int]:
        from app.models.tribute import STATS

        return {s: getattr(self.tribute, s) for s in STATS}


class GameEvent(Base):
    """Narrative log line."""

    __tablename__ = "game_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    turn: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(50))  # event key, "death", "hazard", "system" ...
    text: Mapped[str] = mapped_column(Text)
    participant_ids: Mapped[list[int]] = mapped_column(JSONType, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    game: Mapped[Game] = relationship(back_populates="events")


class ChoiceStatus:
    PENDING = "pending"
    RESOLVED = "resolved"
    VOID = "void"  # participant died before deciding


class Choice(Base):
    """A decision a tribute has to make. Bot choices are resolved instantly; human
    choices wait for the API. Every row (situation + option + outcome) is also a
    ready-made training example for a future ML policy."""

    __tablename__ = "choices"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    participant_id: Mapped[int] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"))
    turn: Mapped[int] = mapped_column(Integer)
    # event: classic mode | duel: party mode, waiting for a winner (room) or a roll (dice)
    kind: Mapped[str] = mapped_column(String(20), default="event", server_default="event")
    event_key: Mapped[str] = mapped_column(String(50))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[dict]] = mapped_column(JSONType)  # [{"key": "...", "label": "..."}]
    context: Mapped[dict] = mapped_column(JSONType, default=dict)  # event-specific data
    status: Mapped[str] = mapped_column(String(20), default=ChoiceStatus.PENDING)
    chosen_option: Mapped[str | None] = mapped_column(String(50))
    decided_by: Mapped[str | None] = mapped_column(String(10))  # "human" | "bot"
    outcome: Mapped[str | None] = mapped_column(Text)

    game: Mapped[Game] = relationship(back_populates="choices")
    participant: Mapped[Participant] = relationship()


class Drink(Base):
    """One drinking penalty. The game's running tab."""

    __tablename__ = "drinks"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    participant_id: Mapped[int] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"), index=True)
    turn: Mapped[int] = mapped_column(Integer)
    sips: Mapped[int] = mapped_column(Integer, default=0)
    shots: Mapped[int] = mapped_column(Integer, default=0)
    non_alcoholic: Mapped[bool] = mapped_column(Boolean, default=False)  # sober player or over the limit
    reason: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    game: Mapped[Game] = relationship(back_populates="drinks")
    participant: Mapped[Participant] = relationship(back_populates="drinks")
