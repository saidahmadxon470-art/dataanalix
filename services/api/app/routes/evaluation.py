"""Evaluation results for administrators. Read only: runs are started from the command line, so
nothing in the web application can spend provider credit."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import DbSession, PageParams
from app.evaluation import scoring, service
from app.schemas import evaluation as schema
from app.schemas.common import Listing

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get(
    "/runs",
    response_model=Listing[schema.EvaluationRunItem],
    operation_id="listEvaluationRuns",
)
def runs(
    db: DbSession,
    page: PageParams,
    mode: schema.Mode | None = None,
    model: Annotated[str | None, Query(max_length=120)] = None,
):
    return service.list_runs(db, mode=mode, model=model, limit=page.limit, offset=page.offset)


@router.get("/runs/{run_id}", response_model=schema.EvaluationRun, operation_id="getEvaluationRun")
def run(run_id: UUID, db: DbSession):
    return service.get_run(db, run_id)


@router.get(
    "/runs/{run_id}/results",
    response_model=list[schema.EvaluationResult],
    operation_id="listEvaluationResults",
)
def results(
    run_id: UUID,
    db: DbSession,
    status: schema.Status | Literal["not_passed"] | None = None,
    language: Literal["en", "uz"] | None = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    suite: Annotated[str | None, Query(max_length=20)] = None,
):
    return service.results(
        db, run_id, status=status, language=language, category=category, suite=suite
    )


@router.get(
    "/compare", response_model=schema.EvaluationComparison, operation_id="compareEvaluationRuns"
)
def compare(base: UUID, other: UUID, db: DbSession):
    return scoring.compare(service.stored_run(db, base), service.stored_run(db, other))
