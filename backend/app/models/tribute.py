from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, JSONType

# Core stats, each 1..10. The engine reads them by name, so keep this list in sync
# with schemas.tribute.STAT_FIELDS.
STATS = ("strength", "agility", "intelligence", "charisma", "survival", "stealth")


class Tribute(Base):
    """A reusable character. The same tribute can take part in many games.

    Stats and skills are not entered by hand: they're generated from the bio
    (plus age and height) by app.profiling whenever those change."""

    __tablename__ = "tributes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(20))
    height_cm: Mapped[int | None] = mapped_column(Integer)
    bio: Mapped[str] = mapped_column(Text)
    photo_path: Mapped[str | None] = mapped_column(String(255))

    strength: Mapped[int] = mapped_column(Integer, default=5)
    agility: Mapped[int] = mapped_column(Integer, default=5)
    intelligence: Mapped[int] = mapped_column(Integer, default=5)
    charisma: Mapped[int] = mapped_column(Integer, default=5)
    survival: Mapped[int] = mapped_column(Integer, default=5)
    stealth: Mapped[int] = mapped_column(Integer, default=5)

    # Free-form skill tags, e.g. ["archery", "swimming", "camouflage"].
    # Events grant bonuses when a relevant tag is present (see engine/events).
    skills: Mapped[list[str]] = mapped_column(JSONType, default=list)

    # How the stats were generated: "keywords" | "claude" | "gemini" ("llm" = Claude, older rows), plus short explanations for the UI
    profile_source: Mapped[str | None] = mapped_column(String(20))
    profile_notes: Mapped[list[str]] = mapped_column(JSONType, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def photo_url(self) -> str | None:
        # photo_path is a bare filename inside UPLOAD_DIR, served at /uploads/
        return f"/uploads/{self.photo_path}" if self.photo_path else None
