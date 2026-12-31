"""The Gamemaker for party mode: writes events and decides outcomes.

Providers: "builtin" (the event database, no AI, always available), "claude"
(ANTHROPIC_API_KEY) and "gemini" (GEMINI_API_KEY). Each party game stores which one it uses.
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.director.builtin import BuiltinDirector
from app.director.claude import ClaudeDirector, Director, DirectorError

PROVIDERS = ("claude", "gemini", "builtin")  # the UI preselects the first one that's available
PROVIDER_LABELS = {"claude": "Claude", "gemini": "Gemini", "builtin": "Built-in events (no AI)"}
PROVIDER_KEYS = {"claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY", "builtin": "nothing"}


def configured_providers() -> list[str]:
    s = get_settings()
    ai = [p for p, key in (("claude", s.anthropic_api_key), ("gemini", s.gemini_api_key)) if key]
    return ai + ["builtin"]


def get_directors(session: Session = Depends(get_session)) -> dict[str, Director]:
    """One Gamemaker per available provider (FastAPI dependency; override it in tests)."""
    s = get_settings()
    directors: dict[str, Director] = {}
    if s.anthropic_api_key:
        directors["claude"] = ClaudeDirector(api_key=s.anthropic_api_key, model=s.director_model)
    if s.gemini_api_key:
        from app.director.gemini import GeminiDirector

        directors["gemini"] = GeminiDirector(api_key=s.gemini_api_key, model=s.gemini_model,
                                             thinking=s.gemini_thinking or None)
    directors["builtin"] = BuiltinDirector(session)
    return directors


__all__ = ["PROVIDERS", "PROVIDER_KEYS", "PROVIDER_LABELS", "BuiltinDirector", "ClaudeDirector", "Director",
           "DirectorError",
           "configured_providers", "get_directors"]
