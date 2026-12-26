from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models import RunStatus
from app.schemas.analyst import Counted


class AnalysisRun(BaseModel):
    """A stored run of a deterministic operation (see the analytics engine)."""

    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    operation: str
    operation_version: str
    parameters: dict[str, Any]
    status: RunStatus
    result: Any | None
    warnings: list[str]
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    counted: Counted | None = Field(
        default=None, description="What was asked, told from the parameters; not in lists of runs"
    )


class AnalysisRunListItem(BaseModel):
    """A run in a list: where it ran and how it ended, without its result."""

    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    dataset_name: str
    project_id: UUID
    project_name: str
    operation: str
    status: RunStatus
    error_message: str | None
    warnings: list[str]
    rows_used: int | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
