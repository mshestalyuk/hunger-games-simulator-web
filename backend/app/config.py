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
    # Party mode Gamemaker (writes events and decides outcomes). Needs anthropic_api_key.
    director_model: str = "claude-sonnet-5-5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
