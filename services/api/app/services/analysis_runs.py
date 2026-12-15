"""History of runs. Written when an analysis or a cleaning finishes; users only read it."""

from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.db.listing import Conditions, direction, fetch
from app.services import datasets, projects

TABLE = "analysis_runs"

COLUMNS = """
  r.id, r.workspace_id, r.dataset_id, d.name as dataset_name, d.project_id,
  p.name as project_name, r.operation, r.status, r.error_message, r.warnings,
  case when jsonb_typeof(r.result -> 'rows_used') = 'number'
       then (r.result ->> 'rows_used')::bigint end as rows_used,
  r.started_at, r.finished_at, r.created_at
"""
SOURCE = """
  public.analysis_runs r
  join public.datasets d on d.id = r.dataset_id
  join public.projects p on p.id = d.project_id
"""
SORTS = {"created": "r.created_at", "operation": "r.operation"}
Sort = Literal["created", "operation"]
Outcome = Literal["succeeded", "failed", "unfinished"]


def list_for_dataset(db: Session, dataset_id: UUID, limit: int, offset: int) -> list[Row]:
    datasets.get(db, dataset_id)
    return crud.list_rows(db, TABLE, limit, offset, where=("dataset_id", dataset_id))


def search(
    db: Session,
    *,
    limit: int,
    offset: int,
    q: str | None = None,
    outcome: Outcome | None = None,
    operation: str | None = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    sort: Sort = "created",
    descending: bool = True,
) -> tuple[list[Row], int]:
    if dataset_id is not None:
        datasets.get(db, dataset_id)
    if project_id is not None:
        projects.get(db, project_id)
    conditions = Conditions()  # row level security keeps this to the caller's rows
    conditions.add_if(dataset_id, "r.dataset_id = :dataset", "dataset")
    conditions.add_if(project_id, "d.project_id = :project", "project")
    conditions.add_if(operation, "r.operation = :operation", "operation")
    if outcome == "unfinished":
        conditions.add("r.status in ('queued', 'running')")
    else:
        conditions.add_if(outcome, "r.status = :outcome", "outcome")
    conditions.add_if(since, "r.created_at >= :since", "since")
    if until is not None:  # the whole of the last day
        conditions.add("r.created_at < :until", until=until + timedelta(days=1))
    conditions.search(q, "r.operation", "d.name", "p.name")
    return fetch(
        db,
        columns=COLUMNS,
        source=SOURCE,
        conditions=conditions,
        order=f"{SORTS[sort]} {direction(descending)}, r.id",
        limit=limit,
        offset=offset,
    )


def get(db: Session, run_id: UUID) -> Row:
    return crud.get(db, TABLE, run_id)
