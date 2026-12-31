from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://hunger:hunger@localhost:5432/hunger_games"
    upload_dir: str = "/data/uploads"
    max_upload_mb: int = 5
    cors_origins: list[str] = ["http://localhost:8080"]

    # Bio -> stats/skills. See app/profiling/__init__.py
    profiler: str = "auto"  # auto | keywords | llm
    anthropic_api_key: str | None = None
    profiler_model: str = "claude-haiku-5-5"
    # Party mode Gamemaker (writes events and decides outcomes), chosen per game.
    director_model: str = "claude-sonnet-5-5"  # used when the game's Gamemaker is Claude

    # Gemini (optional, alternative to Claude for both the Gamemaker and bio profiling)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-4-hydrogen"
    # Thinking level: low (fast, default) | medium | high | xhigh. Empty = the model's own default (slow).
    gemini_thinking: str = "low"


@lru_cache
def get_settings() -> Settings:
    return Settings()
