"""Search, filters, sorting and paging for lists, assembled from fixed pieces.

The words of a search and every filter value travel as parameters. Column names, sort
orders and conditions are written in our own code, never taken from a request.
"""

from typing import Any

from app.db.database import Row, Session


def like(text: str) -> str:
    """A pattern that matches `text` anywhere, with %, _ and \\ taken literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class Conditions:
    def __init__(self) -> None:
        self.where: list[str] = []
        self.params: dict[str, Any] = {}

    def add(self, condition: str, **params: Any) -> None:
        self.where.append(condition)
        self.params |= params

    def add_if(self, value: Any, condition: str, name: str) -> None:
        """`condition` uses `:name`; it applies only when the filter was given."""
        if value is not None:
            self.add(condition, **{name: value})

    def search(self, text: str | None, *columns: str) -> None:
        words = (text or "").strip()[:100]
        if words:
            parts = " or ".join(f"{column} ilike :search escape '\\'" for column in columns)
            self.add(f"({parts})", search=like(words))

    @property
    def sql(self) -> str:
        return " and ".join(self.where) or "true"


def fetch(
    db: Session,
    *,
    columns: str,
    source: str,
    conditions: Conditions,
    order: str,
    limit: int,
    offset: int,
) -> tuple[list[Row], int]:
    """One page and the number of rows that match, in the caller's transaction."""
    rows = db.all(
        f"select {columns} from {source} where {conditions.sql} order by {order}"
        " limit :page_limit offset :page_offset",
        page_limit=limit,
        page_offset=offset,
        **conditions.params,
    )
    if len(rows) < limit and (offset == 0 or rows):
        return rows, offset + len(rows)  # the last page: no second query needed
    counted = db.one(
        f"select count(*) as n from {source} where {conditions.sql}", **conditions.params
    )
    return rows, counted["n"] if counted else 0


def direction(descending: bool) -> str:
    return "desc" if descending else "asc"
