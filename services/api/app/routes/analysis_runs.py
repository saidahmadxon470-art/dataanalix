from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.analyst import counted
from app.dependencies import DbSession, PageParams
from app.schemas.analysis import AnalysisRun, AnalysisRunListItem
from app.schemas.common import Listing, PageOf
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
    "/analysis-runs",
    response_model=Listing[AnalysisRunListItem],
    operation_id="listAllAnalysisRuns",
)
def list_all_analysis_runs(
    db: DbSession,
    page: PageParams,
    q: Annotated[
        str | None, Query(max_length=100, description="Operation, dataset or project")
    ] = None,
    outcome: service.Outcome | None = None,
    operation: Annotated[str | None, Query(max_length=100)] = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    sort: service.Sort = "created",
    desc: bool = True,
):
    """Across every workspace of the signed-in user. Results are opened one run at a time."""
    items, total = service.search(
        db,
        limit=page.limit,
        offset=page.offset,
        q=q,
        outcome=outcome,
        operation=operation,
        dataset_id=dataset_id,
        project_id=project_id,
        since=since,
        until=until,
        sort=sort,
        descending=desc,
    )
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.get("/analysis-runs/{run_id}", response_model=AnalysisRun, operation_id="getAnalysisRun")
def get_analysis_run(run_id: UUID, db: DbSession):
    run = service.get(db, run_id)
    return run | {"counted": counted.of_run(run)}
