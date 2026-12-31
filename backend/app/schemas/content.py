"""Format of the party content (duel games, drink rules, arena events). Everything that goes
into the database, built-in or yours, is checked against these models first."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.skills import SKILLS

Lang = Literal["en", "uk"]
Stat = Literal["strength", "agility", "intelligence", "charisma", "survival", "stealth"]
ROOM_CATEGORIES = ("physical", "mind", "social", "luck", "drinking", "talent")
SINGLE_TARGETS = ("random", "lowest_hp", "highest_hp", "most_wins", "last_loser", "last_winner",
                  "drunkest", "soberest", "tallest", "shortest", "oldest", "youngest")
GROUP_TARGETS = ("all", "alive", "fallen")
Target = Literal["none", "all", "alive", "fallen", "random", "lowest_hp", "highest_hp", "most_wins", "last_loser",
                 "last_winner", "drunkest", "soberest", "tallest", "shortest", "oldest", "youngest"]
KEY = r"^[a-z0-9_]{1,80}$"


def _placeholders(text: str | None, allowed: set[str], where: str) -> None:
    bad = set(re.findall(r"{(\w+)}", text or "")) - allowed
    if bad:
        names = " ".join("{" + a + "}" for a in sorted(allowed)) or "none"
        raise ValueError(f"{where}: unknown placeholders {sorted(bad)}; allowed here: {names}")


class DuelGameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=KEY)
    lang: Lang = "uk"
    kind: Literal["room", "dice"]
    category: Literal["physical", "mind", "social", "luck", "drinking", "talent", "arena"]
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=3, max_length=600)
    win_text: str | None = Field(default=None, max_length=400)
    stat: Stat | None = None
    skills: list[str] = []
    terrains: list[str] = []
    both_sips: int = Field(default=0, ge=0, le=3)
    min_day: int = Field(default=1, ge=1, le=10)
    weight: int = Field(default=10, ge=1, le=100)
    enabled: bool = True

    @model_validator(mode="after")
    def _shape(self):
        if self.kind == "dice":
            if self.category != "arena" or not self.stat or not self.win_text:
                raise ValueError("a dice duel needs category 'arena', a stat and a win_text")
        elif self.category == "arena" or self.stat or self.win_text or self.skills:
            raise ValueError(f"a room game needs one of {ROOM_CATEGORIES} and no stat, skills or win_text")
        unknown = set(self.skills) - SKILLS.keys()
        if unknown:
            raise ValueError(f"unknown skills {sorted(unknown)}; known: {sorted(SKILLS)}")
        _placeholders(self.text, {"a", "b"}, "text")
        _placeholders(self.win_text, {"winner", "loser"}, "win_text")
        return self


class DrinkRuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=KEY)
    lang: Lang = "uk"
    title: str = Field(min_length=1, max_length=120)
    note: str | None = Field(default=None, max_length=300)
    loser_sips: int = Field(default=0, ge=0, le=5)
    loser_shots: int = Field(default=0, ge=0, le=1)
    winner_sips: int = Field(default=0, ge=0, le=3)
    others_sips: int = Field(default=0, ge=0, le=2)
    give_sips: int = Field(default=0, ge=0, le=5)
    min_day: int = Field(default=1, ge=1, le=10)
    weight: int = Field(default=10, ge=1, le=100)
    enabled: bool = True

    @model_validator(mode="after")
    def _shape(self):
        if not (self.loser_sips or self.loser_shots):
            raise ValueError("the loser always drinks something: set loser_sips or loser_shots")
        _placeholders(self.note, {"winner", "loser"}, "note")
        return self


class ArenaEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=KEY)
    lang: Lang = "uk"
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=3, max_length=600)
    phase: Literal["day", "night", "any"] = "any"
    target: Target = "none"
    sips: int = Field(default=0, ge=0, le=3)
    shots: int = Field(default=0, ge=0, le=1)
    hp: int = Field(default=0, ge=-30, le=30)
    others_sips: int = Field(default=0, ge=0, le=2)
    min_day: int = Field(default=1, ge=1, le=10)
    needs_fallen: bool = False
    terrains: list[str] = []
    weight: int = Field(default=10, ge=1, le=100)
    enabled: bool = True

    @model_validator(mode="after")
    def _shape(self):
        single = self.target in SINGLE_TARGETS
        _placeholders(self.text, {"name"} if single else set(), "text")
        if single and "{name}" not in self.text:
            raise ValueError("an event with a single target must say who it is: put {name} in the text")
        if self.hp and not single:
            raise ValueError("hp only works with a single target")
        if self.others_sips and not single:
            raise ValueError("others_sips only works with a single target")
        if self.target == "none" and (self.sips or self.shots):
            raise ValueError("target 'none' drinks nothing; pick who drinks")
        if self.target == "fallen" and not self.needs_fallen:
            raise ValueError("target 'fallen' needs needs_fallen: true")
        return self


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    custom: bool


class DuelGameRead(DuelGameIn, _Read):
    pass


class DrinkRuleRead(DrinkRuleIn, _Read):
    pass


class ArenaEventRead(ArenaEventIn, _Read):
    pass


class Toggle(BaseModel):
    enabled: bool
