from dataclasses import dataclass, field
from typing import Protocol

from app.engine.skills import SKILLS
from app.models.tribute import STATS


@dataclass
class ProfileInput:
    bio: str
    age: int | None = None
    height_cm: int | None = None
    gender: str | None = None


@dataclass
class Profile:
    stats: dict[str, int]
    skills: list[str]
    source: str  # "keywords" | "claude" | "gemini"
    notes: list[str] = field(default_factory=list)  # short "why" lines shown in the UI

    def normalized(self) -> "Profile":
        """Clamp stats to 1..10, fill missing stats with 5, keep only known skills."""
        stats = {s: max(1, min(10, int(self.stats.get(s, 5)))) for s in STATS}
        skills = list(dict.fromkeys(s for s in self.skills if s in SKILLS))
        return Profile(stats=stats, skills=skills, source=self.source, notes=self.notes)


class Profiler(Protocol):
    def analyze(self, data: ProfileInput) -> Profile: ...
