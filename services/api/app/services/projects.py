from typing import Literal
from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.db.listing import Conditions, direction, fetch
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.services import workspaces

TABLE = "projects"

# Counts and the latest change are worked out from the caller's own rows (row level security
# applies to every table named here).
COLUMNS = """
  p.*,
  (select count(*) from public.datasets d where d.project_id = p.id) as datasets,
  (select count(*) from public.charts c join public.datasets d on d.id = c.dataset_id
     where d.project_id = p.id) as charts,
  (select count(*) from public.analysis_runs r join public.datasets d on d.id = r.dataset_id
     where d.project_id = p.id and r.operation <> 'clean') as analyses,
  (select count(*) from public.analysis_runs r join public.datasets d on d.id = r.dataset_id
     where d.project_id = p.id) as runs,
  greatest(
    p.updated_at,
    (select max(coalesce(d.uploaded_at, d.created_at)) from public.datasets d
       where d.project_id = p.id),
    (select max(c.updated_at) from public.charts c join public.datasets d on d.id = c.dataset_id
       where d.project_id = p.id),
    (select max(r.created_at) from public.analysis_runs r join public.datasets d
       on d.id = r.dataset_id where d.project_id = p.id)
  ) as last_activity_at
"""
SOURCE = "public.projects p"
SORTS = {
    "activity": "last_activity_at",
    "name": "lower(p.name)",
    "created": "p.created_at",
}
Sort = Literal["activity", "name", "created"]


def create(db: Session, workspace_id: UUID, data: ProjectCreate) -> Row:
    workspaces.get(db, workspace_id)  # 404 unless the workspace is the caller's
    row = crud.insert(db, TABLE, {"workspace_id": workspace_id, **data.model_dump()})
    return get(db, row["id"])


def search(
    db: Session,
    *,
    limit: int,
    offset: int,
    workspace_id: UUID | None = None,
    q: str | None = None,
    sort: Sort = "activity",
    descending: bool = True,
) -> tuple[list[Row], int]:
    if workspace_id is not None:
        workspaces.get(db, workspace_id)
    conditions = Conditions()  # row level security keeps this to the caller's rows
    conditions.add_if(workspace_id, "p.workspace_id = :workspace", "workspace")
    conditions.search(q, "p.name", "p.description")
    return fetch(
        db,
        columns=COLUMNS,
        source=SOURCE,
        conditions=conditions,
        order=f"{SORTS[sort]} {direction(descending)}, p.id",
        limit=limit,
        offset=offset,
    )


def get(db: Session, project_id: UUID) -> Row:
    return crud.found(db.one(f"select {COLUMNS} from {SOURCE} where p.id = :id", id=project_id))


def update(db: Session, project_id: UUID, data: ProjectUpdate) -> Row:
    crud.update(db, TABLE, project_id, data.model_dump(exclude_unset=True))
    return get(db, project_id)


def delete(db: Session, project_id: UUID) -> None:
    crud.delete(db, TABLE, project_id)
