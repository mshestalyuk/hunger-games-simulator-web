from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, JSONType


class Arena(Base):
    """An arena and its specialities. The engine uses these numbers and lists to
    weight events (e.g. low water_safety makes drinking from the river risky)."""

    __tablename__ = "arenas"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    terrain: Mapped[str] = mapped_column(String(50))  # forest, desert, tundra, urban, island, jungle
    climate: Mapped[str] = mapped_column(String(50))  # temperate, hot, cold, humid

    # 0..10 scales
    water_availability: Mapped[int] = mapped_column(Integer, default=5)
    water_safety: Mapped[int] = mapped_column(Integer, default=5)
    food_availability: Mapped[int] = mapped_column(Integer, default=5)
    hazard_frequency: Mapped[int] = mapped_column(Integer, default=3)

    # Keys into engine.hazards.HAZARDS, e.g. ["wildfire", "mutts"]
    hazards: Mapped[list[str]] = mapped_column(JSONType, default=list)
    # Free-form features the events can check, e.g. ["river", "caves", "cornucopia"]
    features: Mapped[list[str]] = mapped_column(JSONType, default=list)
