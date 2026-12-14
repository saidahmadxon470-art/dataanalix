"""Small SQL helpers.

Table and column names come from our own code (service modules and schema field names), and
are still quoted as identifiers. Values are always sent as parameters.
Ownership is enforced by row level security, not by these functions.
"""

from typing import Any
from uuid import UUID

from pg8000.native import identifier

from app.db.database import Row, Session
from app.errors import NotFound


def get(db: Session, table: str, row_id: UUID) -> Row:
    return _found(db.one(f"select * from public.{identifier(table)} where id = :id", id=row_id))


def list_rows(
    db: Session, table: str, limit: int, offset: int, where: tuple[str, Any] | None = None
) -> list[Row]:
    condition, params = "", {}
    if where:
        condition = f"where {identifier(where[0])} = :parent"
        params["parent"] = where[1]
    return db.all(
        f"select * from public.{identifier(table)} {condition} "
        "order by created_at desc, id limit :page_limit offset :page_offset",
        page_limit=limit,
        page_offset=offset,
        **params,
    )


def insert(db: Session, table: str, values: dict[str, Any]) -> Row:
    columns = ", ".join(identifier(column) for column in values)
    placeholders = ", ".join(f":v{i}" for i in range(len(values)))
    query = (
        f"insert into public.{identifier(table)} ({columns}) values ({placeholders}) returning *"
    )
    return _found(db.one(query, **{f"v{i}": value for i, value in enumerate(values.values())}))


def update(db: Session, table: str, row_id: UUID, values: dict[str, Any]) -> Row:
    assignments = ", ".join(f"{identifier(column)} = :v{i}" for i, column in enumerate(values))
    query = f"update public.{identifier(table)} set {assignments} where id = :id returning *"
    params = {f"v{i}": value for i, value in enumerate(values.values())}
    return _found(db.one(query, id=row_id, **params))


def found(row: Row | None) -> Row:
    """404 when a statement of our own touched nothing the caller may see."""
    return _found(row)


def delete(db: Session, table: str, row_id: UUID) -> None:
    query = f"delete from public.{identifier(table)} where id = :id returning id"
    _found(db.one(query, id=row_id))


def _found(row: Row | None) -> Row:
    if row is None:
        raise NotFound()
    return row
