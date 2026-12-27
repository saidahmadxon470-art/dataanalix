from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.models import DatasetStatus
from app.schemas.common import Description, Input, Name, Patch

MAX_DATASET_BYTES = 50 * 1024 * 1024  # mirrored by a check constraint in the database
Filename = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class DatasetCreate(Input):
    """A record without a file. A file starts with POST /projects/{id}/uploads."""

    name: Name
    description: Description | None = None
    original_filename: Filename | None = None
    size_bytes: int | None = Field(default=None, ge=1, le=MAX_DATASET_BYTES)


class DatasetUpdate(Patch):
    name: Name | None = None
    description: Description | None = None


class Source(BaseModel):
    """A file that another was made from, as it was called then. It may be deleted since."""

    id: UUID
    name: str


class Dataset(BaseModel):
    id: UUID
    workspace_id: UUID
    project_id: UUID
    name: str
    description: str | None
    owner_id: UUID
    parent_id: UUID | None = None  # set for a cleaned version
    combined_from: list[Source] | None = None  # set for a file made from several
    source_format: Literal["csv", "xlsx"]
    original_filename: str | None
    size_bytes: int | None
    status: DatasetStatus
    row_count: int | None
    column_count: int | None
    column_names: list[str] | None
    content_sha256: str | None
    uploaded_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UploadLimits(BaseModel):
    max_bytes: int
    formats: list[str]


class UploadRequest(Input):
    """The file that is about to be sent, as its sender describes it."""

    filename: str = Field(max_length=1000)
    size_bytes: int = Field(ge=0)
    content_type: str = Field(default="", max_length=255)


class UploadStart(BaseModel):
    """Where to PUT the file. The address takes this one file, for two hours."""

    dataset_id: UUID
    path: str = Field(description="With its query, under the address of the Supabase project")
    content_type: str = Field(description="The Content-Type header to send the file with")


class DatasetListItem(Dataset):
    """A dataset with where it sits and what depends on it."""

    project_name: str
    parent_name: str | None  # the original, for a cleaned version
    versions: int  # cleaned versions made directly from it
    charts: int
    analyses: int  # without cleaning runs


class DatasetImpact(BaseModel):
    """What deleting a dataset removes besides itself."""

    versions: int  # cleaned versions, and versions of those
    charts: int
    analyses: int
    conversations: int = 0
    reports: int = 0
