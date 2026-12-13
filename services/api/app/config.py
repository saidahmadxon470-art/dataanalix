"""Environment configuration. Every setting the API reads is declared here."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolved from this file, so it does not depend on the folder the API is started from.
REPO_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    # Real environment variables take priority over the file.
    model_config = SettingsConfigDict(
        env_ignore_empty=True, env_file=REPO_ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    ai_provider: str = "none"

    # Database login for the API (the dataanalix_api role). Never postgres or a service key.
    database_url: SecretStr | None = None
    database_pool_size: int = Field(default=10, ge=1, le=50)

    # Where the Supabase project is reached; used to fetch its public signing keys.
    supabase_url: str | None = None
    # Only when tokens name a different issuer than SUPABASE_URL (for example inside Docker).
    supabase_jwt_issuer: str | None = None

    @property
    def jwks_url(self) -> str | None:
        if not self.supabase_url:
            return None
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def jwt_issuer(self) -> str | None:
        if self.supabase_jwt_issuer:
            return self.supabase_jwt_issuer
        return f"{self.supabase_url.rstrip('/')}/auth/v1" if self.supabase_url else None


@lru_cache
def get_settings() -> Settings:
    return Settings()
