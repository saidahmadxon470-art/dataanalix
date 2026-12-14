from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.schemas.dataset import DatasetCreate, DatasetUpdate
from app.services import projects

TABLE = "datasets"


def create(db: Session, project_id: UUID, data: DatasetCreate) -> Row:
    project = projects.get(db, project_id)
    parents = {"project_id": project_id, "workspace_id": project["workspace_id"]}
    return crud.insert(db, TABLE, parents | data.model_dump())


def list_in_project(db: Session, project_id: UUID, limit: int, offset: int) -> list[Row]:
    projects.get(db, project_id)
    return crud.list_rows(db, TABLE, limit, offset, where=("project_id", project_id))


def list_all(db: Session, limit: int, offset: int) -> list[Row]:
    return crud.list_rows(db, TABLE, limit, offset)  # RLS keeps this to the caller's rows


def get(db: Session, dataset_id: UUID) -> Row:
    return crud.get(db, TABLE, dataset_id)


def update(db: Session, dataset_id: UUID, data: DatasetUpdate) -> Row:
    return crud.update(db, TABLE, dataset_id, data.model_dump(exclude_unset=True))


def delete(db: Session, dataset_id: UUID) -> None:
    crud.delete(db, TABLE, dataset_id)
