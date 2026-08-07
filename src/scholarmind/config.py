"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings object for the ScholarMind application."""

    app_name: str = Field(default="ScholarMind")
    app_env: str = Field(default="dev")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    app_log_level: str = Field(default="INFO")

    data_dir: Path = Field(default=Path("./data"))
    artifacts_dir: Path = Field(default=Path("./artifacts"))

    openalex_email: str = Field(default="")
    semantic_scholar_api_key: str = Field(default="")
    unpaywall_email: str = Field(default="")

    llm_provider: str = Field(default="")
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="")

    qdrant_url: str = Field(default="")
    qdrant_api_key: str = Field(default="")
    qdrant_collection: str = Field(default="scholarmind_chunks")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("data_dir", "artifacts_dir", mode="after")
    @classmethod
    def _resolve_paths(cls, v: Path) -> Path:
        # Make paths absolute to avoid cwd-dependent bugs
        try:
            # If already absolute, keep; otherwise resolve relative to cwd
            if not v.is_absolute():
                return (Path.cwd() / v).resolve()
            return v.resolve()
        except Exception:
            return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()