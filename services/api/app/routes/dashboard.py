from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Request

from app.dashboard import service
from app.dependencies import AccessToken, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.dashboard import Dashboard, DashboardRequest

router = APIRouter(tags=["dashboard"])


@router.post(
    "/datasets/{dataset_id}/dashboard", response_model=Dashboard, operation_id="datasetDashboard"
)
def dataset_dashboard(
    dataset_id: UUID,
    body: DashboardRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
):
    """The figures, charts and findings an analyst would begin with, made without AI. Ask again
    while `preparing`, and while `complete` is false."""
    _, dataset, build = indexed_file(request, principal, token, dataset_id)
    settings = request.app.state.settings
    limits = analytics.Limits(
        seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
    )
    state = request.app.state
    return {"dataset_id": dataset_id} | service.make(
        state.previews, build, dataset, body, limits, state.dashboards
    )
