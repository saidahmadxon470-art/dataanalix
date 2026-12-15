from uuid import UUID

from fastapi import APIRouter

from app.dependencies import DbSession, PageParams
from app.schemas.activity import ActivityItem
from app.schemas.common import PageOf
from app.services import activity as service

router = APIRouter(tags=["activity"])


@router.get("/activity", response_model=PageOf[ActivityItem], operation_id="listActivity")
def list_activity(db: DbSession, page: PageParams, project_id: UUID | None = None):
    """Uploads, cleanings, analyses, charts and new projects of the signed-in user, newest first."""
    items = service.recent(db, limit=page.limit, offset=page.offset, project_id=project_id)
    return {"items": items, "limit": page.limit, "offset": page.offset}
