from typing import Literal
from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.db.listing import Conditions, direction, fetch
from app.errors import NotFound
from app.schemas.dataset import DatasetCreate, DatasetUpdate
from app.services import projects

TABLE = "datasets"

COLUMNS = """
  d.*,
  p.name as project_name,
  parent.name as parent_name,
  (select count(*) from public.datasets v where v.parent_id = d.id) as versions,
  (select count(*) from public.charts c where c.dataset_id = d.id) as charts,
  (select count(*) from public.analysis_runs r
     where r.dataset_id = d.id and r.operation <> 'clean') as analyses
"""
SOURCE = """
  public.datasets d
  join public.projects p on p.id = d.project_id
  left join public.datasets parent on parent.id = d.parent_id
"""
SORTS = {
    "created": "d.created_at",
    "name": "lower(d.name)",
    "size": "d.size_bytes",
}
Sort = Literal["created", "name", "size"]
Kind = Literal["original", "cleaned"]
Status = Literal["pending", "uploading", "ready", "failed"]


def create(db: Session, project_id: UUID, data: DatasetCreate) -> Row:
    project = projects.get(db, project_id)
    parents = {"project_id": project_id, "workspace_id": project["workspace_id"]}
    row = crud.insert(db, TABLE, parents | data.model_dump())
    return get_listed(db, row["id"])


def search(
    db: Session,
    *,
    limit: int,
    offset: int,
    project_id: UUID | None = None,
    q: str | None = None,
    status: Status | None = None,
    kind: Kind | None = None,
    parent_id: UUID | None = None,
    sort: Sort = "created",
    descending: bool = True,
) -> tuple[list[Row], int]:
    if project_id is not None:
        projects.get(db, project_id)  # 404 for anyone else's project
    conditions = Conditions()  # row level security keeps this to the caller's rows
    conditions.add_if(project_id, "d.project_id = :project", "project")
    conditions.add_if(parent_id, "d.parent_id = :parent", "parent")
    conditions.add_if(status, "d.status = :status", "status")
    if kind == "original":
        conditions.add("d.parent_id is null")
    elif kind == "cleaned":
        conditions.add("d.parent_id is not null")
    conditions.search(q, "d.name", "d.original_filename")
    order = SORTS[sort]
    nulls = " nulls last" if sort == "size" else ""
    return fetch(
        db,
        columns=COLUMNS,
        source=SOURCE,
        conditions=conditions,
        order=f"{order} {direction(descending)}{nulls}, d.id",
        limit=limit,
        offset=offset,
    )


def get(db: Session, dataset_id: UUID) -> Row:
    return crud.get(db, TABLE, dataset_id)


def get_listed(db: Session, dataset_id: UUID) -> Row:
    return crud.found(db.one(f"select {COLUMNS} from {SOURCE} where d.id = :id", id=dataset_id))


def update(db: Session, dataset_id: UUID, data: DatasetUpdate) -> Row:
    crud.update(db, TABLE, dataset_id, data.model_dump(exclude_unset=True))
    return get_listed(db, dataset_id)


def impact(db: Session, dataset_id: UUID) -> Row:
    """What deleting it takes with it: the cleaned versions below it, with their charts, runs and
    reports."""
    get(db, dataset_id)  # 404 for anyone else's
    row = db.one(
        """
        with recursive tree as (
          select id from public.datasets where id = :id
          union all
          select d.id from public.datasets d join tree t on d.parent_id = t.id
        )
        select (select count(*) - 1 from tree) as versions,
               (select count(*) from public.charts where dataset_id in (select id from tree))
                 as charts,
               (select count(*) from public.analysis_runs
                  where dataset_id in (select id from tree)) as analyses,
               (select count(*) from public.conversations
                  where dataset_id in (select id from tree)) as conversations,
               (select count(*) from public.reports
                  where dataset_id in (select id from tree)) as reports
        """,
        id=dataset_id,
    )
    if row is None:
        raise NotFound()
    return row


def delete(db: Session, dataset_id: UUID) -> None:
    crud.delete(db, TABLE, dataset_id)
