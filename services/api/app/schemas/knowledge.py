from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.schemas.common import Input

Category = Literal["statistics", "python", "sql", "visualization", "business"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
Language = Literal["en", "uz"]
Status = Literal["draft", "pending_review", "approved", "rejected", "archived"]
SourceKind = Literal["official_docs", "educational", "internal", "manual"]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]


def _clean(value: str) -> str:
    return "".join(c for c in value if c in "\n\t" or ord(c) >= 32).strip()


class SourceIn(Input):
    name: Text = Field(min_length=1, max_length=200)
    kind: SourceKind
    url: Text | None = Field(default=None, max_length=500, pattern=r"^https?://\S+$")
    author: Text | None = Field(default=None, max_length=200)
    license: Text | None = Field(default=None, max_length=200)
    usage_restrictions: Text | None = Field(default=None, max_length=500)
    published_on: date | None = None
    retrieved_on: date | None = None
    language: Language

    @field_validator("name", "author", "license", "usage_restrictions")
    @classmethod
    def clean(cls, value):
        return None if value is None else _clean(value)


class ContentIn(Input):
    """The wording of one version, with everything a reviewer judges."""

    category: Category
    topic: Text = Field(min_length=1, max_length=120)
    tags: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    ] = Field(default=[], max_length=12)
    difficulty: Difficulty
    title: Text = Field(min_length=1, max_length=200)
    summary: Text = Field(min_length=1, max_length=600)
    body: Text = Field(min_length=1, max_length=8000)
    source_id: UUID | None = None
    source_ref: Text | None = Field(default=None, max_length=300)
    change_note: Text | None = Field(default=None, max_length=500)

    @field_validator("title", "summary", "body", "topic", "source_ref", "change_note")
    @classmethod
    def clean(cls, value):
        return None if value is None else _clean(value)

    @field_validator("tags")
    @classmethod
    def lower(cls, value):
        return sorted({_clean(t).lower() for t in value if _clean(t)})


class EntryIn(ContentIn):
    scope: Literal["public", "workspace"] = "public"
    workspace_id: UUID | None = None
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,78}$")
    language: Language


class Decision(Input):
    note: Text | None = Field(default=None, max_length=1000)


class ImportBundle(Input):
    """Sources and entries to bring in. Nothing in it is trusted: it lands as draft or pending."""

    sources: list[SourceIn] = Field(default=[], max_length=50)
    entries: list["ImportEntry"] = Field(max_length=200)
    submit: bool = Field(default=False, description="Send accepted entries to review")


class ImportEntry(EntryIn):
    source: int | None = Field(default=None, ge=0, description="Position in `sources`")


ImportBundle.model_rebuild()


class KnowledgeSource(BaseModel):
    id: UUID
    name: str
    kind: SourceKind
    url: str | None
    author: str | None
    license: str | None
    usage_restrictions: str | None
    published_on: date | None
    retrieved_on: date | None
    language: Language
    created_at: datetime


class Flag(BaseModel):
    code: str
    severity: Literal["high", "low"]
    entry_id: UUID | None = None


class KnowledgeVersion(BaseModel):
    id: UUID
    entry_id: UUID
    version_no: int
    status: Status
    category: Category
    topic: str
    tags: list[str]
    difficulty: Difficulty
    title: str
    summary: str
    body: str
    source_id: UUID | None
    source_ref: str | None
    flags: list[Flag]
    change_note: str | None
    created_by: UUID | None
    created_at: datetime
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    review_note: str | None


class KnowledgeEvent(BaseModel):
    id: UUID
    version_id: UUID | None
    action: str
    actor_id: UUID | None
    note: str | None
    created_at: datetime


class KnowledgeEntryItem(BaseModel):
    id: UUID
    scope: Literal["public", "workspace"]
    workspace_id: UUID | None
    slug: str
    language: Language
    status: Status = Field(description="Of the newest version; 'archived' when the entry is")
    active_version_no: int | None = Field(description="The version production AI may use")
    version_no: int
    category: Category
    topic: str
    tags: list[str]
    difficulty: Difficulty
    title: str
    source_name: str | None
    updated_at: datetime


class KnowledgeEntryDetail(BaseModel):
    entry: KnowledgeEntryItem
    active_version_id: UUID | None
    archived_at: datetime | None
    versions: list[KnowledgeVersion]
    events: list[KnowledgeEvent]
    sources: list[KnowledgeSource]


class KnowledgeAccess(BaseModel):
    admin: bool


class SourceInfo(BaseModel):
    name: str | None
    kind: str | None
    url: str | None
    author: str | None
    license: str | None
    published_on: date | None
    retrieved_on: date | None
    reference: str | None


class KnowledgeHit(BaseModel):
    entry_id: UUID
    version_id: UUID
    version_no: int
    slug: str
    title: str
    summary: str
    body: str
    category: Category
    topic: str
    tags: list[str]
    language: Language
    difficulty: Difficulty
    scope: Literal["public", "workspace"]
    score: float
    source: SourceInfo


class ImportReport(BaseModel):
    created: int
    skipped: list[dict[str, Any]]
