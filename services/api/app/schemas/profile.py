from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.schemas.common import Patch

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Locale = Literal["en", "uz"]


class ProfileUpdate(Patch):
    """Email is managed by Supabase Auth and cannot be changed here."""

    not_nullable = ("full_name", "locale")

    full_name: FullName | None = None
    locale: Locale | None = None


class Profile(BaseModel):
    id: UUID
    email: str | None
    full_name: str | None
    locale: Locale
    created_at: datetime
    updated_at: datetime
