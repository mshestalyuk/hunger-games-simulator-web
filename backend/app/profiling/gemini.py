"""Gemini-based profiler. Same prompt and schema as the Claude profiler; falls back to
keyword rules on any error so creating a tribute never fails."""

import logging

from google import genai
from pydantic import BaseModel

from app.profiling.gemini_client import call_gemini_json, make_client
from app.profiling.base import Profile, ProfileInput
from app.profiling.keywords import KeywordProfiler
from app.profiling.llm import SYSTEM, TOOL

log = logging.getLogger(__name__)


class _Out(BaseModel):
    stats: dict[str, int]
    skills: list[str] = []
    notes: list[str] = []


class _ProfileError(Exception):
    pass


class GeminiProfiler:
    def __init__(self, api_key: str, model: str, client: genai.Client | None = None, thinking: str | None = "low"):
        self.model = model
        self.thinking = thinking
        self.client = client or make_client(api_key, timeout_s=60)
        self.fallback = KeywordProfiler()

    def analyze(self, data: ProfileInput) -> Profile:
        facts = {"bio": data.bio, "age": data.age, "height_cm": data.height_cm, "gender": data.gender}
        try:
            out = call_gemini_json(self.client, self.model, SYSTEM, TOOL["input_schema"], facts, _Out, _ProfileError,
                                   thinking=self.thinking, label="bio profile")
            return Profile(stats=out.stats, skills=out.skills, source="gemini", notes=out.notes[:5]).normalized()
        except Exception as exc:
            log.warning("Gemini profiling failed, falling back to keywords: %s", exc)
            profile = self.fallback.analyze(data)
            profile.notes.insert(0, "AI profiling unavailable, used keyword rules")
            return profile
