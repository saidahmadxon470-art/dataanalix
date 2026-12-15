from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class ActivityItem(BaseModel):
    """One thing that happened, read from the records that still exist."""

    kind: Literal["project", "upload", "cleaning", "analysis", "chart"]
    at: datetime
    status: Literal["succeeded", "failed", "unfinished"]
    title: str  # the project, dataset or chart name; the operation for an analysis
    id: UUID  # of the record to open: a run, a dataset, a chart or a project
    project_id: UUID
    project_name: str
    dataset_id: UUID | None
    dataset_name: str | None
