"""Claude-based profiler: reads the bio in any language and returns stats + skills.

Enabled when ANTHROPIC_API_KEY is set (see profiling/__init__.py). On any error it
falls back to the keyword profiler, so creating a tribute never fails because of it.
"""

import json
import logging

import anthropic

from app.engine.skills import SKILLS
from app.models.tribute import STATS
from app.profiling.base import Profile, ProfileInput
from app.profiling.keywords import KeywordProfiler

log = logging.getLogger(__name__)

SYSTEM = f"""You turn a short character bio into game stats for a Hunger Games style survival simulator.

Stats (integers 1-10, 5 = average teenager/adult): {", ".join(STATS)}.
- strength: fighting power, carrying, overpowering others
- agility: speed, reflexes, dodging
- intelligence: problem solving, knowing what's safe
- charisma: persuading, making allies
- survival: finding food/water, enduring the elements
- stealth: hiding, sneaking, going unnoticed

Allowed skills (pick 0-5 that the bio actually supports, never invent others):
{chr(10).join(f"- {k}: {v}" for k, v in SKILLS.items())}

Rules:
- Base everything on the bio, age and height. Use 5 when the bio says nothing about a stat.
- Be balanced: strengths should usually come with weaknesses. Average of all stats ~5-6.
- Weaknesses mentioned in the bio ("can't swim", "afraid of heights") lower stats and exclude the skill.
- Very young or very old characters are physically weaker.
- The bio may be in any language. Write notes in the bio's language.
- notes: 2-5 very short lines explaining the main choices."""

TOOL = {
    "name": "save_profile",
    "description": "Save the tribute's generated stats and skills.",
    "input_schema": {
        "type": "object",
        "properties": {
            "stats": {
                "type": "object",
                "properties": {s: {"type": "integer", "minimum": 1, "maximum": 10} for s in STATS},
                "required": list(STATS),
            },
            "skills": {"type": "array", "items": {"type": "string", "enum": list(SKILLS)}, "maxItems": 5},
            "notes": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        },
        "required": ["stats", "skills", "notes"],
    },
}


class ClaudeProfiler:
    def __init__(self, api_key: str, model: str, client: anthropic.Anthropic | None = None):
        self.model = model
        self.client = client or anthropic.Anthropic(api_key=api_key, timeout=30.0, max_retries=2)
        self.fallback = KeywordProfiler()

    def analyze(self, data: ProfileInput) -> Profile:
        facts = {"bio": data.bio, "age": data.age, "height_cm": data.height_cm, "gender": data.gender}
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=800,
                system=SYSTEM,
                tools=[TOOL],
                tool_choice={"type": "tool", "name": "save_profile"},
                messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}],
            )
            block = next(b for b in response.content if b.type == "tool_use")
            result = block.input
            return Profile(stats=result["stats"], skills=result.get("skills", []), source="claude",
                           notes=[str(n) for n in result.get("notes", [])][:5]).normalized()
        except Exception as exc:  # network, auth, rate limit, malformed output...
            log.warning("LLM profiling failed, falling back to keywords: %s", exc)
            profile = self.fallback.analyze(data)
            profile.notes.insert(0, "AI profiling unavailable, used keyword rules")
            return profile
