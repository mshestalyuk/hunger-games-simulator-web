from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.engine.hazards import HAZARDS

Scale = Field(default=5, ge=0, le=10)


class ArenaBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    terrain: str
    climate: str
    water_availability: int = Scale
    water_safety: int = Scale
    food_availability: int = Scale
    hazard_frequency: int = Field(default=3, ge=0, le=10)
    hazards: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)

    @field_validator("hazards")
    @classmethod
    def known_hazards(cls, v: list[str]) -> list[str]:
        unknown = set(v) - set(HAZARDS)
        if unknown:
            raise ValueError(f"Unknown hazards: {sorted(unknown)}. Known: {sorted(HAZARDS)}")
        return v


class ArenaCreate(ArenaBase):
    pass


class ArenaRead(ArenaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
