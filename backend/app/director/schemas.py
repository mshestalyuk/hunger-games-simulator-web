"""What the AI Gamemaker must return.

Two layers: JSON schemas handed to Claude as forced tools (so it answers in this
shape), and pydantic models that parse and clamp the answer before the engine
trusts any of it.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

MAX_SIPS_PER_DRINK = 5
MAX_SHOTS_PER_DRINK = 2


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(v)))


# ---- parsed models ---------------------------------------------------------

class DrinkAmount(BaseModel):
    sips: int = 0
    shots: int = 0

    @field_validator("sips")
    @classmethod
    def _sips(cls, v: int) -> int:
        return _clamp(v, 0, MAX_SIPS_PER_DRINK)

    @field_validator("shots")
    @classmethod
    def _shots(cls, v: int) -> int:
        return _clamp(v, 0, MAX_SHOTS_PER_DRINK)


class DrinkOut(DrinkAmount):
    participant_id: int | None = None  # None = everyone in the game
    reason: str = Field(default="", max_length=200)


class OptionOut(BaseModel):
    key: str
    label: str = Field(max_length=200)


class EventOut(BaseModel):
    participant_id: int
    involves: list[int] = []
    prompt: str = Field(max_length=1200)
    options: list[OptionOut]
    meta: dict = {}  # built-in Gamemaker: which template and who/what it bound; passed back on resolve


class TurnPlan(BaseModel):
    narration: str | None = Field(default=None, max_length=1200)
    events: list[EventOut]
    drinks: list[DrinkOut] = []


class EffectOut(BaseModel):
    """Small, non-lethal changes. Anything lethal must be a Fate so it can be escaped."""

    participant_id: int
    health_delta: int = 0
    hunger_delta: int = 0
    thirst_delta: int = 0
    add_items: list[str] = []
    remove_items: list[str] = []
    ally_with: int | None = None
    leave_alliance: bool = False

    @field_validator("health_delta")
    @classmethod
    def _health(cls, v: int) -> int:
        return _clamp(v, -30, 50)

    @field_validator("hunger_delta", "thirst_delta")
    @classmethod
    def _needs(cls, v: int) -> int:
        return _clamp(v, -100, 40)


class ChallengeOut(BaseModel):
    text: str = Field(max_length=400)
    opponent_id: int | None = None


class EscapeOut(BaseModel):
    pay: DrinkAmount | None = None
    challenge: ChallengeOut | None = None
    dare: str | None = Field(default=None, max_length=400)
    escaped_text: str = Field(max_length=600)


class FateOut(BaseModel):
    participant_id: int
    kind: Literal["death", "injury"]
    damage: int = 50
    cause: str = Field(max_length=200)
    killer_id: int | None = None
    fate_text: str = Field(max_length=600)
    drink: DrinkAmount
    escape: EscapeOut

    @field_validator("damage")
    @classmethod
    def _damage(cls, v: int) -> int:
        return _clamp(v, 20, 95)


class Resolution(BaseModel):
    outcome: str = Field(max_length=1500)
    effects: list[EffectOut] = []
    fates: list[FateOut] = []
    drinks: list[DrinkOut] = []


# ---- tool schemas (what Claude sees) ---------------------------------------

_drink_amount = {
    "type": "object",
    "properties": {
        "sips": {"type": "integer", "minimum": 0, "maximum": MAX_SIPS_PER_DRINK},
        "shots": {"type": "integer", "minimum": 0, "maximum": MAX_SHOTS_PER_DRINK},
    },
    "required": ["sips", "shots"],
}
_drink = {
    "type": "object",
    "properties": {
        "participant_id": {"type": ["integer", "null"], "description": "null = everyone"},
        **_drink_amount["properties"],
        "reason": {"type": "string"},
    },
    "required": ["participant_id", "sips", "shots", "reason"],
}

PLAN_TURN_TOOL = {
    "name": "plan_turn",
    "description": "Create this phase's events: exactly one per living tribute.",
    "input_schema": {
        "type": "object",
        "properties": {
            "narration": {"type": "string", "description": "Optional 1-2 sentence arena-wide opener (weather, Gamemaker twist)."},
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "participant_id": {"type": "integer", "description": "The tribute who decides."},
                        "involves": {"type": "array", "items": {"type": "integer"}, "description": "Other tributes in the scene."},
                        "prompt": {"type": "string", "description": "Addressed to the player, max 3 sentences."},
                        "options": {
                            "type": "array", "minItems": 2, "maxItems": 4,
                            "items": {
                                "type": "object",
                                "properties": {"key": {"type": "string", "description": "snake_case id"},
                                               "label": {"type": "string"}},
                                "required": ["key", "label"],
                            },
                        },
                    },
                    "required": ["participant_id", "involves", "prompt", "options"],
                },
            },
            "drinks": {"type": "array", "items": _drink, "description": "Optional phase-wide drinking rules."},
        },
        "required": ["events", "drinks"],
    },
}

RESOLVE_TOOL = {
    "name": "resolve_choice",
    "description": "Decide what happens after the tribute's choice.",
    "input_schema": {
        "type": "object",
        "properties": {
            "outcome": {"type": "string", "description": "What happened, 1-3 sentences."},
            "effects": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "participant_id": {"type": "integer"},
                        "health_delta": {"type": "integer", "minimum": -30, "maximum": 50},
                        "hunger_delta": {"type": "integer"},
                        "thirst_delta": {"type": "integer"},
                        "add_items": {"type": "array", "items": {"type": "string"}},
                        "remove_items": {"type": "array", "items": {"type": "string"}},
                        "ally_with": {"type": ["integer", "null"]},
                        "leave_alliance": {"type": "boolean"},
                    },
                    "required": ["participant_id"],
                },
            },
            "fates": {
                "type": "array",
                "description": "Deaths or serious injuries. Each one can still be escaped by the player.",
                "items": {
                    "type": "object",
                    "properties": {
                        "participant_id": {"type": "integer"},
                        "kind": {"type": "string", "enum": ["death", "injury"]},
                        "damage": {"type": "integer", "minimum": 20, "maximum": 95, "description": "injury only"},
                        "cause": {"type": "string", "description": "Short, for the death list, e.g. 'Killed by Misha with a spear'"},
                        "killer_id": {"type": ["integer", "null"]},
                        "fate_text": {"type": "string", "description": "Cliffhanger shown to the player: what is about to happen."},
                        "drink": {**_drink_amount, "description": "What they drink if they accept the fate."},
                        "escape": {
                            "type": "object",
                            "properties": {
                                "pay": {**_drink_amount, "description": "Bigger drink that cancels the fate."},
                                "challenge": {
                                    "type": "object",
                                    "properties": {"text": {"type": "string"},
                                                   "opponent_id": {"type": ["integer", "null"]}},
                                    "required": ["text", "opponent_id"],
                                },
                                "dare": {"type": "string"},
                                "escaped_text": {"type": "string", "description": "What happens if they escape."},
                            },
                            "required": ["pay", "challenge", "dare", "escaped_text"],
                        },
                    },
                    "required": ["participant_id", "kind", "cause", "killer_id", "fate_text", "drink", "escape"],
                },
            },
            "drinks": {"type": "array", "items": _drink},
        },
        "required": ["outcome", "effects", "fates", "drinks"],
    },
}
