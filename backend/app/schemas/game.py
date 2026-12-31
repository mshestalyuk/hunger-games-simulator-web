from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.simulation import MAX_TRIBUTES
from app.schemas.arena import ArenaRead


class GameEntry(BaseModel):
    tribute_id: int
    controller: Literal["human", "bot"] = "bot"  # party mode: always human
    sober: bool = False  # party mode: this player's drinks are non-alcoholic


class GameCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    arena_id: int
    tributes: list[GameEntry] = Field(min_length=2, max_length=MAX_TRIBUTES)
    seed: int | None = None
    mode: Literal["classic", "party"] = "classic"
    locale: Literal["en", "uk"] = Field(default="en", description="Language of the game texts")

    # party mode only
    players_are_adults: bool = Field(default=False, description="Required for party mode")
    pace: Literal["short", "normal", "long"] = Field(default="normal", description="How hard duels hit")
    max_shots: int = Field(default=3, ge=0, le=10, description="Per player; extra shots become sips")
    max_sips: int = Field(default=30, ge=0, le=100, description="Per player; beyond this, drinks are water")


class ChoiceAnswer(BaseModel):
    option: str


class ParticipantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tribute_id: int
    name: str
    photo_url: str | None
    controller: str
    alive: bool
    health: int
    hunger: int
    thirst: int
    inventory: list[str]
    alliance_id: int | None
    kills: int
    placement: int | None
    death_cause: str | None
    sober: bool
    sips: int
    shots: int
    # the tribute card, for the parade
    age: int | None
    height_cm: int | None
    bio: str
    skills: list[str]
    stats: dict[str, int]


class ChoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    participant_id: int
    turn: int
    kind: str
    event_key: str
    prompt: str
    options: list[dict]
    status: str
    chosen_option: str | None
    decided_by: str | None
    outcome: str | None


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    turn: int
    kind: str
    text: str
    participant_ids: list[int]


class GameSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: str
    turn: int
    day: int
    phase: str
    seed: int
    arena_id: int
    mode: str
    locale: str


class DrinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    participant_id: int
    turn: int
    sips: int
    shots: int
    non_alcoholic: bool
    reason: str


class GameDetail(GameSummary):
    max_shots: int
    max_sips: int
    arena: ArenaRead
    participants: list[ParticipantRead]
    pending_choices: list[ChoiceRead]
    stage: dict | None  # party mode: what the screen shows now (see app/engine/duel.py)
    plan: dict  # party mode: day, phase, wins/losses ("record")
