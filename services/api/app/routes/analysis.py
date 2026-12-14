from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Request

from app.analysis import service
from app.dependencies import AccessToken, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.analytics import AnalysisRequest, AnalysisResponse

router = APIRouter(tags=["analysis"])


@router.post(
    "/datasets/{dataset_id}/analysis",
    response_model=AnalysisResponse,
    operation_id="runAnalysis",
)
def run_analysis(
    dataset_id: UUID,
    body: AnalysisRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
):
    """Calculates one operation from the file itself. Ask again while `preparing`."""
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    settings = request.app.state.settings
    parameters = body.model_dump(exclude={"operation", "sheet", "filters"}, exclude_none=True)
    return service.run(
        database,
        principal,
        request.app.state.previews,
        build,
        dataset,
        operation=body.operation,
        parameters=parameters,
        filters=[f.model_dump(exclude_none=True) for f in body.filters],
        sheet=body.sheet,
        limits=analytics.Limits(
            seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
        ),
    )
