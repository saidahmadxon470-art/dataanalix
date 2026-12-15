from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import Description, Input, Name, Patch


class ProjectCreate(Input):
    name: Name
    description: Description | None = None


class ProjectUpdate(Patch):
    name: Name | None = None
    description: Description | None = None


class Project(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class ProjectSummary(Project):
    """A project with what it holds. Counts are of the caller's own rows."""

    datasets: int  # originals and cleaned versions
    charts: int
    analyses: int  # without cleaning runs
    runs: int  # every recorded run, cleaning included: what deleting the project removes
    last_activity_at: datetime  # the latest change, upload, chart or analysis
