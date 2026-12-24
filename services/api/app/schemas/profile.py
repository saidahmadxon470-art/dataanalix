from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StrictBool, StringConstraints

from app.schemas.common import Input, Patch

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Locale = Literal["en", "uz"]
Theme = Literal["system", "light", "dark"]
SecurityEvent = Literal["other_sessions_signed_out"]


class ProfileUpdate(Patch):
    """Email is managed by Supabase Auth and cannot be changed here."""

    not_nullable = ("full_name", "locale", "theme", "notify_product", "notify_usage")

    full_name: FullName | None = None
    locale: Locale | None = None
    theme: Theme | None = None
    notify_product: StrictBool | None = None
    notify_usage: StrictBool | None = None


class Profile(BaseModel):
    id: UUID
    email: str | None
    full_name: str | None
    locale: Locale
    theme: Theme
    # Preferences only: no channel sends anything yet, see docs/settings.md.
    notify_product: bool
    notify_usage: bool
    has_avatar: bool
    avatar_version: datetime | None
    created_at: datetime
    updated_at: datetime


class SecurityEventIn(Input):
    event: SecurityEvent


class AccountEvent(BaseModel):
    event: Literal[
        "password_change_requested",  # no longer recorded; older accounts may still have it
        "other_sessions_signed_out",
        "avatar_changed",
        "avatar_removed",
        "account_deleted",
    ]
    created_at: datetime


class DeleteAccount(Input):
    """The account's own email typed again, or DELETE for an account without one (Telegram)."""

    confirmation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=320)]
