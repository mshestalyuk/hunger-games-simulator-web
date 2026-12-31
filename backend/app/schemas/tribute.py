from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TributeBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=20)
    height_cm: int | None = Field(default=None, ge=40, le=260)
    bio: str = Field(min_length=1, max_length=4000,
                     description="Free text. Stats and skills are generated from it.")


class TributeCreate(TributeBase):
    pass


class TributeBulkCreate(BaseModel):
    tributes: list[TributeCreate] = Field(min_length=1, max_length=50)


class TributeUpdate(BaseModel):
    """All fields optional for PATCH. Changing bio, age or height regenerates the stats."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=20)
    height_cm: int | None = Field(default=None, ge=40, le=260)
    bio: str | None = Field(default=None, min_length=1, max_length=4000)


class ProfilePreviewRequest(BaseModel):
    bio: str = Field(min_length=1, max_length=4000)
    age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = None
    height_cm: int | None = Field(default=None, ge=40, le=260)


class ProfileRead(BaseModel):
    strength: int
    agility: int
    intelligence: int
    charisma: int
    survival: int
    stealth: int
    skills: list[str]
    profile_source: str
    profile_notes: list[str]


class TributeRead(BaseModel):
    """Response model. No input constraints here: tributes created before bios were
    required (migration 0002) have an empty bio and must still be readable."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    age: int | None
    gender: str | None
    height_cm: int | None
    bio: str
    strength: int
    agility: int
    intelligence: int
    charisma: int
    survival: int
    stealth: int
    skills: list[str]
    profile_source: str | None
    profile_notes: list[str] = []
    photo_url: str | None = None
    created_at: datetime
