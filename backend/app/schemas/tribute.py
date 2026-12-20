from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

Stat = Field(default=5, ge=1, le=10)


class TributeBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    district: int | None = Field(default=None, ge=1, le=12)
    age: int | None = Field(default=None, ge=12, le=18)
    gender: str | None = Field(default=None, max_length=20)
    height_cm: int | None = Field(default=None, ge=100, le=230)
    bio: str | None = None
    strength: int = Stat
    agility: int = Stat
    intelligence: int = Stat
    charisma: int = Stat
    survival: int = Stat
    stealth: int = Stat
    skills: list[str] = Field(default_factory=list, description="Tags like archery, swimming, camouflage")


class TributeCreate(TributeBase):
    pass


class TributeUpdate(BaseModel):
    """All fields optional for PATCH."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    district: int | None = Field(default=None, ge=1, le=12)
    age: int | None = Field(default=None, ge=12, le=18)
    gender: str | None = None
    height_cm: int | None = Field(default=None, ge=100, le=230)
    bio: str | None = None
    strength: int | None = Field(default=None, ge=1, le=10)
    agility: int | None = Field(default=None, ge=1, le=10)
    intelligence: int | None = Field(default=None, ge=1, le=10)
    charisma: int | None = Field(default=None, ge=1, le=10)
    survival: int | None = Field(default=None, ge=1, le=10)
    stealth: int | None = Field(default=None, ge=1, le=10)
    skills: list[str] | None = None


class TributeRead(TributeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    photo_url: str | None = None
    created_at: datetime
