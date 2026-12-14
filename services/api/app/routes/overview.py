from fastapi import APIRouter

from app.dependencies import DbSession
from app.schemas.overview import Overview
from app.services import overview as service

router = APIRouter(tags=["overview"])


@router.get("/overview", response_model=Overview, operation_id="getOverview")
def get_overview(db: DbSession):
    return service.get(db)
