from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Request

from app.dashboard import choice, service
from app.dependencies import AccessToken, get_principal
from app.models import Principal
from app.profiling import service as profiling
from app.routes.preview import indexed_file
from app.schemas.dashboard import Dashboard, DashboardRequest, DayNotes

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
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    settings = request.app.state.settings
    limits = analytics.Limits(
        seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
    )
    state = request.app.state
    if body.remember is False:
        choice.forget(database, principal, dataset)
    desk = service.make(state.previews, build, dataset, body, limits, state.dashboards)
    if desk["status"] == "ready" and body.remember:
        choice.keep(database, principal, dataset, desk, body.columns)
    if desk["status"] == "ready" and desk["complete"]:
        profiling.prepare(database, principal, state.previews, build, dataset)
    return {"dataset_id": dataset_id} | desk


@router.put(
    "/datasets/{dataset_id}/day-notes", response_model=DayNotes, operation_id="keepDayNotes"
)
def keep_day_notes(
    dataset_id: UUID,
    body: DayNotes,
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
):
    """What the owner knows of certain days, all of it at once: what is not sent is forgotten."""
    database, dataset, _ = indexed_file(request, principal, token, dataset_id)
    notes = sorted(body.model_dump(mode="json")["notes"], key=lambda n: (n["first"], n["last"]))
    choice.note(database, principal, dataset, notes)
    return {"notes": notes}
