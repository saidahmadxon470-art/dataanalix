from uuid import UUID

from fastapi import APIRouter

from app.dependencies import DbSession, PageParams
from app.schemas.analysis import AnalysisRun
from app.schemas.common import PageOf
from app.services import analysis_runs as service

router = APIRouter(tags=["analysis"])


@router.get(
    "/datasets/{dataset_id}/analysis-runs",
    response_model=PageOf[AnalysisRun],
    operation_id="listAnalysisRuns",
)
def list_analysis_runs(dataset_id: UUID, db: DbSession, page: PageParams):
    items = service.list_for_dataset(db, dataset_id, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get(
    "/analysis-runs", response_model=PageOf[AnalysisRun], operation_id="listAllAnalysisRuns"
)
def list_all_analysis_runs(db: DbSession, page: PageParams):
    """Across every workspace of the signed-in user, newest first."""
    items = service.list_all(db, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/analysis-runs/{run_id}", response_model=AnalysisRun, operation_id="getAnalysisRun")
def get_analysis_run(run_id: UUID, db: DbSession):
    return service.get(db, run_id)
