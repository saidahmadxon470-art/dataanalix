"""Knowledge base. Reading approved guidance is open to every signed-in user (row level security
limits it to what they may see); everything that writes, and the review queue, needs a knowledge
administrator."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import Caller, DbSession, PageParams
from app.knowledge import service
from app.schemas import knowledge as schema
from app.schemas.common import Listing

router = APIRouter(prefix="/knowledge", tags=["knowledge"])
Search = Annotated[str | None, Query(max_length=100)]


@router.get("/access", response_model=schema.KnowledgeAccess, operation_id="getKnowledgeAccess")
def access(db: DbSession):
    """Whether the signed-in user manages knowledge (the web app shows its menu by this)."""
    return {"admin": service.is_admin(db)}


@router.get("/search", response_model=list[schema.KnowledgeHit], operation_id="searchKnowledge")
def search(
    db: DbSession,
    q: Annotated[str, Query(min_length=2, max_length=300)],
    language: schema.Language | None = None,
    category: schema.Category | None = None,
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
):
    """Approved guidance for a question, with its source and version. Never rows or numbers."""
    return service.search(db, q, language=language, category=category, limit=limit)


@router.get(
    "/sources", response_model=list[schema.KnowledgeSource], operation_id="listKnowledgeSources"
)  # noqa: E501
def sources(db: DbSession):
    service.require_admin(db)
    return service.list_sources(db)


@router.post(
    "/sources", response_model=schema.KnowledgeSource, status_code=201,
    operation_id="createKnowledgeSource",
)  # fmt: skip
def create_source(data: schema.SourceIn, db: DbSession, principal: Caller):
    service.require_admin(db)
    with db.writer():
        return service.create_source(db, principal, data.model_dump())


@router.get(  # noqa: E501
    "/entries",
    response_model=Listing[schema.KnowledgeEntryItem],
    operation_id="listKnowledgeEntries",
)
def entries(
    db: DbSession,
    page: PageParams,
    q: Search = None,
    category: schema.Category | None = None,
    language: schema.Language | None = None,
    status: schema.Status | None = None,
    scope: Annotated[str | None, Query(pattern="^(public|workspace)$")] = None,
):
    service.require_admin(db)
    items, total = service.list_entries(
        db, limit=page.limit, offset=page.offset, q=q, category=category,
        language=language, status=status, scope=scope,
    )  # fmt: skip
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.post(
    "/entries", response_model=schema.KnowledgeEntryDetail, status_code=201,
    operation_id="createKnowledgeEntry",
)  # fmt: skip
def create_entry(data: schema.EntryIn, db: DbSession, principal: Caller):
    service.require_admin(db)
    with db.writer():
        entry_id = service.create_entry(db, principal, data.model_dump(mode="json"))
    return service.get_entry(db, entry_id)


@router.get(
    "/entries/{entry_id}", response_model=schema.KnowledgeEntryDetail,
    operation_id="getKnowledgeEntry",
)  # fmt: skip
def get_entry(entry_id: UUID, db: DbSession):
    service.require_admin(db)
    return service.get_entry(db, entry_id)


@router.post(
    "/entries/{entry_id}/versions", response_model=schema.KnowledgeEntryDetail, status_code=201,
    operation_id="createKnowledgeVersion",
)  # fmt: skip
def add_version(entry_id: UUID, data: schema.ContentIn, db: DbSession, principal: Caller):
    """Editing is writing a new version: the wording of an old one never changes."""
    service.require_admin(db)
    with db.writer():
        service.add_version(db, principal, entry_id, data.model_dump(mode="json"))
    return service.get_entry(db, entry_id)


@router.post("/entries/{entry_id}/archive", status_code=204, operation_id="archiveKnowledgeEntry")
def archive(entry_id: UUID, db: DbSession):
    service.require_admin(db)
    with db.writer():
        service.archive_entry(db, entry_id)


def _act(db, version_id: UUID, work) -> dict:
    service.require_admin(db)
    with db.writer():
        row = work()
    return service.get_entry(db, row["entry_id"])


@router.post(
    "/versions/{version_id}/submit", response_model=schema.KnowledgeEntryDetail,
    operation_id="submitKnowledgeVersion",
)  # fmt: skip
def submit(version_id: UUID, db: DbSession):
    return _act(db, version_id, lambda: service.submit(db, version_id))


@router.post(
    "/versions/{version_id}/withdraw", response_model=schema.KnowledgeEntryDetail,
    operation_id="withdrawKnowledgeVersion",
)  # fmt: skip
def withdraw(version_id: UUID, db: DbSession):
    return _act(db, version_id, lambda: service.withdraw(db, version_id))


@router.post(
    "/versions/{version_id}/approve", response_model=schema.KnowledgeEntryDetail,
    operation_id="approveKnowledgeVersion",
)  # fmt: skip
def approve(version_id: UUID, data: schema.Decision, db: DbSession, principal: Caller):
    return _act(db, version_id, lambda: service.approve(db, principal, version_id, data.note))


@router.post(
    "/versions/{version_id}/reject", response_model=schema.KnowledgeEntryDetail,
    operation_id="rejectKnowledgeVersion",
)  # fmt: skip
def reject(version_id: UUID, data: schema.Decision, db: DbSession, principal: Caller):
    return _act(db, version_id, lambda: service.reject(db, principal, version_id, data.note))


@router.post("/import", response_model=schema.ImportReport, operation_id="importKnowledge")
def import_bundle(data: schema.ImportBundle, db: DbSession, principal: Caller):
    """Sources and entries from a reviewed file. Everything lands unapproved."""
    service.require_admin(db)
    with db.writer():
        return service.import_bundle(db, principal, data.model_dump(mode="json"))
