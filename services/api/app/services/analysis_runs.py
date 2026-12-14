"""Read-only history. Runs will be written by the analytics worker in a later phase."""

from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.services import datasets

TABLE = "analysis_runs"


def list_for_dataset(db: Session, dataset_id: UUID, limit: int, offset: int) -> list[Row]:
    datasets.get(db, dataset_id)
    return crud.list_rows(db, TABLE, limit, offset, where=("dataset_id", dataset_id))


def list_all(db: Session, limit: int, offset: int) -> list[Row]:
    return crud.list_rows(db, TABLE, limit, offset)  # RLS keeps this to the caller's rows


def get(db: Session, run_id: UUID) -> Row:
    return crud.get(db, TABLE, run_id)
