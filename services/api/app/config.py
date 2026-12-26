"""Environment configuration. Every setting the API reads is declared here."""

import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolved from this file, so it does not depend on the folder the API is started from.
REPO_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    # Real environment variables take priority over the file.
    # A space that was copied together with a key makes a request that no server accepts.
    model_config = SettingsConfigDict(
        env_ignore_empty=True,
        env_file=REPO_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # "json": one object per line, for a log service. "text": for a person at a terminal.
    log_format: Literal["text", "json"] = "text"
    ai_provider: str = "none"
    # OpenAI. The key stays on the server: it is read here and nowhere else.
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None  # no default: the operator picks a model they can use
    openai_base_url: str = "https://api.openai.com/v1"
    # An open model at a host that speaks /chat/completions (docs/ai.md). No defaults: the host,
    # the model and what they cost are the operator's choice.
    open_model_base_url: str | None = None
    open_model_api_key: SecretStr | None = None
    # One name, or several with commas: the next one is asked when the one before it is busy.
    # "name@low" sets how much that model may think.
    open_model_name: str | None = None
    # The owner of the site accepts that the host is a free service: people may read what is sent
    # and models learn from it. Only for a site that serves nobody else; refused in production.
    open_model_free_of_charge: bool = False
    # How much the model may think before it answers, in the host's own words ("none", "minimal").
    # Not set: nothing is sent, and the host decides.
    open_model_reasoning: str | None = Field(default=None, pattern=r"^[a-z]{1,20}$")
    # Technical limits on one AI call. Not product quotas.
    ai_timeout_seconds: float = Field(default=30, ge=1, le=300)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_max_input_chars: int = Field(default=20000, ge=100, le=200000)
    ai_max_output_tokens: int = Field(default=1000, ge=16, le=16000)
    # Calls one user may start per minute; protects the provider account from loops.
    # Send calculated results (not rows) to the provider so it can explain them. Off: the
    # answer shows the verified results without a written explanation.
    ai_explain_results: bool = True
    ai_requests_per_minute: int = Field(default=20, ge=1, le=600)
    # Calls of any kind one signed-in user may make to the API per minute. A page makes a handful,
    # so this stops loops and scripts, not people. Counted per process (see docs/security.md).
    api_requests_per_minute: int = Field(default=600, ge=10, le=100_000)
    # Operator-wide ceiling: AI calls per UTC day across all users. Protects the provider account
    # whatever the per-user limits add up to. Per-user limits live in the database (docs/usage.md).
    ai_global_daily_requests: int = Field(default=2000, ge=1, le=10_000_000)

    # Database login for the API (the dataanalix_api role). Never postgres or a service key.
    database_url: SecretStr | None = None
    database_pool_size: int = Field(default=10, ge=1, le=50)

    # Where the Supabase project is reached; used to fetch its public signing keys.
    supabase_url: str | None = None
    # Only when tokens name a different issuer than SUPABASE_URL (for example inside Docker).
    supabase_jwt_issuer: str | None = None

    # Signing in with a code from a Telegram bot (docs/auth.md). Off without a token.
    telegram_bot_token: SecretStr | None = None
    # Known to Supabase Auth and this API only: it shows that Supabase asks who signed in.
    telegram_login_secret: SecretStr | None = Field(default=None, min_length=32)
    telegram_api_url: str = "https://api.telegram.org"
    # Where Telegram brings the bot's messages: https://<site>/auth/telegram/updates. Without it the
    # API asks for them, which needs a process that never stops.
    telegram_webhook_url: str | None = None

    # What a scheduler shows when it calls /api/upkeep (docs/deployment.md). Vercel sends the
    # variable of this name by itself. Without it nobody is let in.
    cron_secret: SecretStr | None = Field(default=None, min_length=16)

    # The project's public key, needed to talk to Storage. Never a secret/service_role key.
    supabase_publishable_key: str | None = None
    # The bucket refuses more than 50 MB, so this can only be lowered.
    max_upload_mb: int = Field(default=50, ge=1, le=50)
    user_storage_quota_mb: int = Field(default=500, ge=1)

    # Where preview indexes are kept (copies of users' data) and how large the folder may grow.
    preview_cache_dir: Path = Path(tempfile.gettempdir()) / "dataanalix-preview-cache"
    preview_cache_mb: int = Field(default=1024, ge=1)
    # How long a request waits for its file to be read before it answers "preparing" (a profile can
    # wait twice). 0: not at all; the work goes on in the background, which needs a process that
    # keeps running between requests. The web app gives up after 60 seconds.
    preview_wait_seconds: int = Field(default=0, ge=0, le=25)

    # How many heavy jobs of each kind run at once in this process; more are refused as busy (or,
    # for a preview index, wait). Each can use hundreds of megabytes: see docs/performance.md.
    analysis_parallel: int = Field(default=2, ge=1, le=64)
    verification_parallel: int = Field(default=2, ge=1, le=64)
    report_parallel: int = Field(default=2, ge=1, le=32)
    cleaning_parallel: int = Field(default=2, ge=1, le=32)
    upload_parallel: int = Field(default=4, ge=1, le=64)
    preview_workers: int = Field(default=2, ge=1, le=16)

    # Limits of one analysis. Large tables are worked on disk within this memory.
    analysis_max_seconds: int = Field(default=60, ge=1, le=600)
    analysis_memory_mb: int = Field(default=384, ge=128, le=8192)
    # A report runs several analyses and checks one after another: this is its whole time.
    report_max_seconds: int = Field(default=180, ge=10, le=900)
    # Independent verification reads the table again: above this many cells (rows x columns it
    # needs) a result is left "unverified" instead of being calculated a second time.
    verification_max_cells: int = Field(default=3_000_000, ge=1000, le=100_000_000)

    # Knowledge base: may the author of a version also approve it? Off by default; a deployment
    # with a single administrator turns it on and accepts that nobody else reviews.
    knowledge_self_approval: bool = False
    # Give the AI reviewed guidance (never rows or numbers) when a question is asked.
    knowledge_enabled: bool = True

    @model_validator(mode="after")
    def _complete_in_production(self) -> "Settings":
        """A production start with a missing or sample setting is refused, not half-working."""
        if self.app_env != "production":
            return self
        missing = [
            name.upper()
            for name in ("database_url", "supabase_url", "supabase_publishable_key")
            if not getattr(self, name)
        ]
        if missing:
            raise ValueError(f"APP_ENV=production needs {', '.join(missing)}")
        for name in ("database_url", "telegram_login_secret"):
            value = getattr(self, name)
            if value and "local-dev-only" in value.get_secret_value():
                raise ValueError(f"{name.upper()} still has the sample development value")
        if not self.supabase_url.startswith("https://"):
            raise ValueError("SUPABASE_URL must be an https address in production")
        return self

    @model_validator(mode="after")
    def _complete_telegram(self) -> "Settings":
        needed = ("database_url", "telegram_login_secret")
        missing = [name.upper() for name in needed if not getattr(self, name)]
        if self.telegram_bot_token and missing:
            raise ValueError(f"TELEGRAM_BOT_TOKEN also needs {', '.join(missing)}")
        return self

    @field_validator(
        "openai_base_url", "open_model_base_url", "telegram_api_url", "telegram_webhook_url"
    )
    @classmethod
    def _secure_base_url(cls, value: str | None, field: ValidationInfo) -> str | None:
        """A key is sent here, so it travels over TLS (plain http only to this machine)."""
        if value is None:
            return None
        name = field.field_name.upper()
        parts = urlsplit(value)
        local = parts.hostname in ("localhost", "127.0.0.1", "::1")
        if parts.scheme != "https" and not (parts.scheme == "http" and local):
            raise ValueError(f"{name} must be an https address")
        if parts.username or parts.password:
            raise ValueError(f"{name} must not contain credentials")
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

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
