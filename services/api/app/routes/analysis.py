from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Request

from app.analysis import service
from app.dependencies import AccessToken, get_meter, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.analytics import AnalysisRequest, AnalysisResponse
from app.usage.meter import ANALYSIS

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
    with get_meter(request).charge(
        principal, ANALYSIS, workspace_id=dataset["workspace_id"], metadata={"via": "analysis"}
    ) as charge:
        answer = service.run(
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
        if "run_id" not in answer:  # still preparing, or the file could not be read: not run
            charge.release("nothing was calculated")
    return answer
