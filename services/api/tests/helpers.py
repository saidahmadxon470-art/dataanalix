"""Shared by the unit and integration tests."""

import httpx2

from app.config import Settings

SUPABASE_URL = "http://127.0.0.1:55321"
AUTH_URL = f"{SUPABASE_URL}/auth/v1"
ADMIN_DB_URL = "postgresql://postgres:postgres@127.0.0.1:55322/postgres"
API_DB_URL = "postgresql://dataanalix_api:local-dev-only@127.0.0.1:55322/postgres"


def _admin(keys: dict) -> dict:
    return {"apikey": keys["SECRET_KEY"], "Authorization": f"Bearer {keys['SECRET_KEY']}"}


def create_account(keys: dict, email: str, metadata: dict | None = None) -> str:
    """A test account in the LOCAL Supabase; returns its id."""
    response = httpx2.post(
        f"{AUTH_URL}/admin/users",
        headers=_admin(keys),
        json={"email": email, "email_confirm": True, "user_metadata": metadata or {}},
        timeout=20,
    )
    return response.raise_for_status().json()["id"]


def sign_in(keys: dict, email: str) -> dict:
    """A new session for a test account, as another device would get.

    People sign in with Google or Telegram and passwords are off, so the session comes from a
    one-time link that only the local secret key can make. Returns access_token and more.
    """
    link = httpx2.post(
        f"{AUTH_URL}/admin/generate_link",
        headers=_admin(keys),
        json={"type": "magiclink", "email": email},
        timeout=20,
    ).raise_for_status()
    session = httpx2.post(
        f"{AUTH_URL}/verify",
        headers={"apikey": keys["PUBLISHABLE_KEY"]},
        json={"type": "magiclink", "token_hash": link.json()["hashed_token"]},
        timeout=20,
    )
    return session.raise_for_status().json()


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
        "telegram_bot_token": None,
        "telegram_login_secret": None,
        "max_upload_mb": 50,
        "user_storage_quota_mb": 500,
        "preview_cache_mb": 1024,
    } | overrides
    return Settings(_env_file=None, **values)
