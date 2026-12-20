"""Bio -> stats + skills.

PROFILER=auto      use Claude if ANTHROPIC_API_KEY is set, otherwise keyword rules (default)
PROFILER=keywords  always keyword rules
PROFILER=llm       always Claude (still falls back to keywords if a call fails)
"""

from functools import lru_cache

from app.config import get_settings
from app.profiling.base import Profile, Profiler, ProfileInput
from app.profiling.keywords import KeywordProfiler


@lru_cache
def get_profiler() -> Profiler:
    s = get_settings()
    use_llm = s.profiler == "llm" or (s.profiler == "auto" and s.anthropic_api_key)
    if use_llm and s.anthropic_api_key:
        from app.profiling.llm import ClaudeProfiler

        return ClaudeProfiler(api_key=s.anthropic_api_key, model=s.profiler_model)
    return KeywordProfiler()


__all__ = ["Profile", "ProfileInput", "Profiler", "get_profiler"]
