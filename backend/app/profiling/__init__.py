"""Bio -> stats + skills.

PROFILER=auto      Claude if ANTHROPIC_API_KEY is set, else Gemini if GEMINI_API_KEY is set,
                   else keyword rules (default)
PROFILER=claude    always Claude ("llm" is accepted as an old alias)
PROFILER=gemini    always Gemini
PROFILER=keywords  always keyword rules
Both AI profilers fall back to keyword rules if a call fails.
"""

from functools import lru_cache

from app.config import get_settings
from app.profiling.base import Profile, Profiler, ProfileInput
from app.profiling.keywords import KeywordProfiler


def profiler_name() -> str:
    """Which profiler is active: "claude", "gemini" or "keywords"."""
    s = get_settings()
    choice = "claude" if s.profiler == "llm" else s.profiler
    if choice == "claude" and s.anthropic_api_key:
        return "claude"
    if choice == "gemini" and s.gemini_api_key:
        return "gemini"
    if choice == "auto":
        return "claude" if s.anthropic_api_key else "gemini" if s.gemini_api_key else "keywords"
    return "keywords"


@lru_cache
def get_profiler() -> Profiler:
    s = get_settings()
    name = profiler_name()
    if name == "claude":
        from app.profiling.llm import ClaudeProfiler

        return ClaudeProfiler(api_key=s.anthropic_api_key, model=s.profiler_model)
    if name == "gemini":
        from app.profiling.gemini import GeminiProfiler

        return GeminiProfiler(api_key=s.gemini_api_key, model=s.gemini_model, thinking=s.gemini_thinking or None)
    return KeywordProfiler()


__all__ = ["Profile", "ProfileInput", "Profiler", "get_profiler", "profiler_name"]
