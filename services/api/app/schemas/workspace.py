from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import Input, Name, Patch


class WorkspaceCreate(Input):
    name: Name


class WorkspaceUpdate(Patch):
    name: Name | None = None


class Workspace(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
