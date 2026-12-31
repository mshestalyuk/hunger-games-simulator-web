"""Format of event templates and party tasks. Everything that goes into the database is
checked against these models first."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.engine.skills import SKILLS
from app.models.tribute import STATS

Who = Literal["me", "other"]
REQUIREMENT_KEYS = {
    "has_item",       # list: decider must carry one of these ({item} = the one they have)
    "feature",        # list: arena must have one of these features (river, lake, caves...)
    "thirst_min", "hunger_min",   # decider's needs at least this (0-100)
    "health_max",     # decider's health at most this
    "min_day", "max_day", "max_turn",
    "min_alive", "max_alive",
    "finale",         # true: only from the planned last day on
}


class Effect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    health: int = Field(default=0, ge=-30, le=50)  # can't kill; use a fate for that
    hunger: int = Field(default=0, ge=-100, le=40)
    thirst: int = Field(default=0, ge=-100, le=40)
    add_items: list[str] = []  # "@weapon" / "@supply" = a random one
    remove_items: list[str] = []


class DrinkSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    who: Literal["me", "other", "all"] = "me"
    sips: int = Field(default=0, ge=0, le=5)
    shots: int = Field(default=0, ge=0, le=2)
    reason: str = ""


class Amount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sips: int = Field(default=2, ge=0, le=5)
    shots: int = Field(default=0, ge=0, le=2)


class FateSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    who: Who = "me"
    kind: Literal["death", "injury"]
    damage: int = Field(default=50, ge=20, le=95)  # injury only
    cause: str
    killer: Who | None = None
    text: str  # the cliffhanger on the fate card
    drink: Amount = Amount()  # drunk if the player accepts the fate
    escaped_text: str | None = None


class Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    me: Effect | None = None
    other: Effect | None = None
    drinks: list[DrinkSpec] = []
    fate: FateSpec | None = None
    ally: bool = False           # me and other form an alliance
    break_alliance: bool = False  # me leaves their alliance


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stat: Literal["strength", "agility", "intelligence", "charisma", "survival", "stealth"]
    dc: int | None = Field(default=None, ge=5, le=30)  # d20 + stat + 3 per skill >= dc
    vs: Literal["other"] | None = None  # or a contest: both roll d20 + stat
    skills: list[str] = []

    @model_validator(mode="after")
    def _one_kind(self):
        if (self.dc is None) == (self.vs is None):
            raise ValueError("a check needs exactly one of 'dc' or 'vs'")
        unknown = set(self.skills) - SKILLS.keys()
        if unknown:
            raise ValueError(f"unknown skills {sorted(unknown)}; known: {sorted(SKILLS)}")
        return self


class OptionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    label: str = Field(min_length=1, max_length=200)
    check: Check | None = None
    success: Outcome | None = None
    failure: Outcome | None = None
    outcome: Outcome | None = None  # options without a roll

    @model_validator(mode="after")
    def _shape(self):
        if self.check:
            if not (self.success and self.failure) or self.outcome:
                raise ValueError(f"option '{self.key}': a check needs 'success' and 'failure'")
        elif not self.outcome or self.success or self.failure:
            raise ValueError(f"option '{self.key}': without a check, give one 'outcome'")
        return self


class EventTemplateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9_]{1,80}$")
    lang: Literal["en", "uk"] = "en"
    title: str = Field(min_length=1, max_length=120)
    phase: Literal["day", "night", "any"] = "any"
    terrains: list[str] = []
    other: Literal["none", "rival", "ally", "any"] = "none"
    requires: dict = {}
    prompt: str = Field(min_length=1)
    options: list[OptionSpec] = Field(min_length=2, max_length=4)
    weight: int = Field(default=10, ge=1, le=1000)
    deadliness: int = Field(default=1, ge=0, le=3)
    enabled: bool = True

    @field_validator("requires")
    @classmethod
    def _requires(cls, v: dict) -> dict:
        unknown = set(v) - REQUIREMENT_KEYS
        if unknown:
            raise ValueError(f"unknown requirements {sorted(unknown)}; known: {sorted(REQUIREMENT_KEYS)}")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        keys = [o.key for o in self.options]
        if len(set(keys)) != len(keys):
            raise ValueError("option keys must be unique")
        texts = [self.prompt] + [o.label for o in self.options]
        uses_other = any("{other}" in t for t in texts) or any(
            (oc and (oc.other or oc.ally or (oc.fate and (oc.fate.who == "other" or oc.fate.killer == "other"))
                     or any(d.who == "other" for d in oc.drinks)))
            or (o.check and o.check.vs)
            for o in self.options for oc in (o.success, o.failure, o.outcome))
        if uses_other and self.other == "none":
            raise ValueError("this event refers to another tribute: set 'other' to rival, ally or any")
        if "{item}" in " ".join(texts) and not self.requires.get("has_item"):
            raise ValueError("{item} needs requires.has_item")
        for t in texts:
            bad = set(re.findall(r"{(\w+)}", t)) - {"name", "other", "item", "arena"}
            if bad:
                raise ValueError(f"unknown placeholders {sorted(bad)}; use {{name}} {{other}} {{item}} {{arena}}")
        return self


class EventTemplateRead(EventTemplateIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    custom: bool


class EventToggle(BaseModel):
    enabled: bool


class PartyTaskIn(BaseModel):
    lang: Literal["en", "uk"] = "en"
    kind: Literal["challenge", "dare", "toast"]
    text: str = Field(min_length=3, max_length=400)
    needs_opponent: bool = False
    sips: int = Field(default=1, ge=1, le=5)


class PartyTaskRead(PartyTaskIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    enabled: bool
    custom: bool


assert set(STATS) == {"strength", "agility", "intelligence", "charisma", "survival", "stealth"}
