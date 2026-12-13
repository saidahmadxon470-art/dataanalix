from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.schemas.workspace import WorkspaceCreate, WorkspaceUpdate

TABLE = "workspaces"


def create(db: Session, data: WorkspaceCreate) -> Row:
    return crud.insert(db, TABLE, data.model_dump())


def list_all(db: Session, limit: int, offset: int) -> list[Row]:
    return crud.list_rows(db, TABLE, limit, offset)


def get(db: Session, workspace_id: UUID) -> Row:
    return crud.get(db, TABLE, workspace_id)


def update(db: Session, workspace_id: UUID, data: WorkspaceUpdate) -> Row:
    return crud.update(db, TABLE, workspace_id, data.model_dump(exclude_unset=True))


def delete(db: Session, workspace_id: UUID) -> None:
    crud.delete(db, TABLE, workspace_id)
