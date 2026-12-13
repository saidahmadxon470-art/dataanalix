"""Environment configuration. Every setting the API reads is declared here."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolved from this file, so it does not depend on the folder the API is started from.
REPO_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    # Real environment variables take priority over the file.
    model_config = SettingsConfigDict(
        env_file=REPO_ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    ai_provider: str = "none"


@lru_cache
def get_settings() -> Settings:
    return Settings()
