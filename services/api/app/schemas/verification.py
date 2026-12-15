from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

Status = Literal["verified", "partially_verified", "unverified", "failed"]


class VerificationCheck(BaseModel):
    """One check. A mismatch shows where, and the expected and stored number (never rows)."""

    name: str
    kind: Literal["lineage", "consistency", "recompute"]
    outcome: Literal["passed", "failed", "skipped"]
    code: str | None = Field(default=None, description="Why it failed or was not carried out")
    compared: int = 0
    mismatches: list[dict[str, Any]] = []
    more: int = Field(default=0, description="Further mismatches that are not listed")


class Verification(BaseModel):
    """The outcome of checking one result again, independently of the AI model."""

    id: UUID
    status: Status
    reason: str | None = None
    run_id: UUID | None = None
    plan_step: int | None = None
    operation: str
    verifier_version: str
    engine_version: str
    dataset_sha256: str
    result_sha256: str | None = None
    checks: list[VerificationCheck]
    duration_ms: int
    created_at: datetime
    changed_since: bool = Field(
        default=False, description="The stored result is no longer the one that was checked"
    )
