"""The AI Gamemaker for party mode: Claude writes events and decides outcomes."""

from app.config import get_settings
from app.director.claude import ClaudeDirector, Director, DirectorError


def get_director() -> Director | None:
    """None when no API key is configured (party mode is then unavailable)."""
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    return ClaudeDirector(api_key=s.anthropic_api_key, model=s.director_model)


__all__ = ["ClaudeDirector", "Director", "DirectorError", "get_director"]
