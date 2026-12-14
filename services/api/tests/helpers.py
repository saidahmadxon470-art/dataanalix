"""Shared by the unit and integration tests."""

from app.config import Settings

SUPABASE_URL = "http://127.0.0.1:55321"
ADMIN_DB_URL = "postgresql://postgres:postgres@127.0.0.1:55322/postgres"
API_DB_URL = "postgresql://dataanalix_api:local-dev-only@127.0.0.1:55322/postgres"


def make_settings(**overrides) -> Settings:
    """Settings isolated from the developer's .env files."""
    values = {
        "app_env": "test",
        "log_level": "INFO",
        "ai_provider": "none",
        "database_url": None,
        "supabase_url": None,
        "supabase_jwt_issuer": None,
        "supabase_publishable_key": None,
        "max_upload_mb": 50,
        "user_storage_quota_mb": 500,
        "preview_cache_mb": 1024,
    } | overrides
    return Settings(_env_file=None, **values)
