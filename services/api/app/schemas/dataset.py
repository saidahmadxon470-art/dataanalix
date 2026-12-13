from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.models import DatasetStatus
from app.schemas.common import Description, Input, Name, Patch

MAX_DATASET_BYTES = 50 * 1024 * 1024  # mirrored by a check constraint in the database
Filename = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class DatasetCreate(Input):
    """Metadata only. File upload arrives in a later phase."""

    name: Name
    description: Description | None = None
    original_filename: Filename | None = None
    size_bytes: int | None = Field(default=None, ge=1, le=MAX_DATASET_BYTES)


class DatasetUpdate(Patch):
    name: Name | None = None
    description: Description | None = None


class Dataset(BaseModel):
    id: UUID
    workspace_id: UUID
    project_id: UUID
    name: str
    description: str | None
    source_format: Literal["csv"]
    original_filename: str | None
    size_bytes: int | None
    status: DatasetStatus
    row_count: int | None
    column_count: int | None
    created_at: datetime
    updated_at: datetime
