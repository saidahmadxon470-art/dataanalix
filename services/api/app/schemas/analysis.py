from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.models import RunStatus


class AnalysisRun(BaseModel):
    """A stored run of a deterministic operation (see analysis-engine's OperationResult)."""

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
