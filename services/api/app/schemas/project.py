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
