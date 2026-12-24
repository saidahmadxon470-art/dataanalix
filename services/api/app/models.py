"""Domain types. The tables themselves are defined once, in supabase/migrations."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


@dataclass(frozen=True)
class Principal:
    """The signed-in user, taken from a verified access token."""

    user_id: UUID
    # Telegram accounts have none.
    email: str | None = None


class DatasetStatus(StrEnum):
    PENDING = "pending"
    UPLOADING = "uploading"
    READY = "ready"
    FAILED = "failed"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
