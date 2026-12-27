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


def send_file(post, project_id, name: str, content: bytes, content_type: str = "text/csv"):
    """Uploads as a browser does: asks where, sends the file to Storage, asks to finish.

    `post(path, json)` calls the API as somebody. Returns the dataset, or the first refusal.
    A connection that was cut is tried once more, as `apps/web/src/lib/send-file.ts` does.
    """
    announced = {"filename": name, "size_bytes": len(content), "content_type": content_type}
    started = post(f"/projects/{project_id}/uploads", announced)
    if started.is_error:
        return started
    target = started.json()
    request = {"content": content, "headers": {"Content-Type": target["content_type"]}}
    try:
        sent = httpx2.put(SUPABASE_URL + target["path"], **request, timeout=120)
    except (httpx2.NetworkError, httpx2.RemoteProtocolError):
        sent = httpx2.put(SUPABASE_URL + target["path"], **request, timeout=120)
        if "KeyAlreadyExists" in sent.text:  # it had arrived, and only the answer was lost
            sent = None
    if sent is not None:
        sent.raise_for_status()
    return post(f"/datasets/{target['dataset_id']}/upload", None)


def upload_as(api, user, project_id, name: str, content: bytes, content_type: str = "text/csv"):
    """`send_file` through a test client. A user of None is not signed in."""

    def post(path, json):
        return api.post(f"/api/v1{path}", json=json, headers=user.headers if user else {})

    return send_file(post, project_id, name, content, content_type)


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
        "cron_secret": None,
        "max_upload_mb": 50,
        "user_storage_quota_mb": 500,
        "preview_cache_mb": 1024,
    } | overrides
    return Settings(_env_file=None, **values)
