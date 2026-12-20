from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.simulation import MAX_TRIBUTES
from app.schemas.arena import ArenaRead


class GameEntry(BaseModel):
    tribute_id: int
    controller: Literal["human", "bot"] = "bot"


class GameCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    arena_id: int
    tributes: list[GameEntry] = Field(min_length=2, max_length=MAX_TRIBUTES)
    seed: int | None = None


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


class ChoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    participant_id: int
    turn: int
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


class GameDetail(GameSummary):
    arena: ArenaRead
    participants: list[ParticipantRead]
    pending_choices: list[ChoiceRead]
