from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.services import workspaces

TABLE = "projects"


def create(db: Session, workspace_id: UUID, data: ProjectCreate) -> Row:
    workspaces.get(db, workspace_id)  # 404 unless the workspace is the caller's
    return crud.insert(db, TABLE, {"workspace_id": workspace_id, **data.model_dump()})


def list_in_workspace(db: Session, workspace_id: UUID, limit: int, offset: int) -> list[Row]:
    workspaces.get(db, workspace_id)
    return crud.list_rows(db, TABLE, limit, offset, where=("workspace_id", workspace_id))


def list_all(db: Session, limit: int, offset: int) -> list[Row]:
    return crud.list_rows(db, TABLE, limit, offset)  # RLS keeps this to the caller's rows


def get(db: Session, project_id: UUID) -> Row:
    return crud.get(db, TABLE, project_id)


def update(db: Session, project_id: UUID, data: ProjectUpdate) -> Row:
    return crud.update(db, TABLE, project_id, data.model_dump(exclude_unset=True))


def delete(db: Session, project_id: UUID) -> None:
    crud.delete(db, TABLE, project_id)
