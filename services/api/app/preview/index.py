"""A dataset file turned into a throwaway SQLite database that can be paged.

SQLite ships with Python, keeps memory flat for large files and takes every value as a
parameter. The index is a cache: it can be deleted at any time and built again from the
original. A later engine (DuckDB, Polars) would replace this module, not its callers.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from dataanalix_engine import values as types

from app.errors import FileRejected
from app.preview.readers import Sheet, open_sheets
from app.uploads import validation

BATCH = 2000
_SEPARATOR = "\x1f"


def build(source: Path, file_format: str, target: Path) -> dict:
    """Writes the index to `target` and returns what it learned about each sheet."""
    with closing(sqlite3.connect(target)) as db:
        db.executescript("pragma journal_mode=off; pragma synchronous=off;")
        sheets = []
        with open_sheets(source, file_format) as opened:
            for number, sheet in enumerate(opened):
                sheets.append(_load(db, number, sheet))
        if not sheets:
            raise FileRejected("empty_file")
        db.execute("create table meta (sheets text)")
        db.execute("insert into meta values (?)", (json.dumps(sheets),))
        db.commit()
    return {"sheets": sheets}


def _load(db: sqlite3.Connection, number: int, sheet: Sheet) -> dict:
    table = f"sheet{number}"  # our own names only: nothing from the file reaches SQL text
    comma = sheet.delimiter not in (None, ",")
    header = next(sheet.rows, (0, []))[1]
    names: list[str] = []
    detectors: list[types.Detector] = []
    db.execute(f"create table {table} (n integer primary key, search text)")

    def widen(width: int) -> None:
        if width > validation.MAX_COLUMNS:
            raise FileRejected("too_many_columns")
        while len(detectors) < width:
            at = len(detectors)
            db.execute(f"alter table {table} add column c{at} text")
            names.append((header[at] or "") if at < len(header) else "")
            detectors.append(types.Detector(comma))

    widen(len(header))
    count, batch = 0, []

    def flush() -> None:
        width = len(detectors)
        columns = "".join(f", c{i}" for i in range(width))
        marks = ", ?" * width
        db.executemany(
            f"insert into {table} (n, search{columns}) values (?, ?{marks})",
            [row + [None] * (width + 2 - len(row)) for row in batch],
        )
        batch.clear()

    for position, cells in sheet.rows:
        if len(cells) > len(detectors):
            flush()
            widen(len(cells))
        for detector, value in zip(detectors, cells, strict=False):
            detector.add(value)
        search = _SEPARATOR.join(value for value in cells if value).casefold()
        batch.append([position, search, *cells])
        count += 1
        if len(batch) >= BATCH:
            flush()
    flush()

    columns = [
        {"name": name, "type": detector.result}
        for name, detector in zip(names, detectors, strict=True)
    ]
    info = {"name": sheet.name, "rows": count, "columns": columns, "comma": comma}
    if sheet.delimiter:  # CSV only: a cleaned copy is written the same way
        info["delimiter"] = sheet.delimiter
    return info


def read_meta(path: Path) -> list[dict]:
    with closing(open_readonly(path)) as db:
        return json.loads(db.execute("select sheets from meta").fetchone()[0])


def read_page(
    path: Path,
    sheet: int,
    info: dict,
    *,
    offset: int,
    limit: int,
    search: str,
    sort: int | None,
    descending: bool,
    max_cell: int,
) -> tuple[list[dict], int]:
    """One page of rows, and how many rows match. `sheet` and `sort` are checked integers."""
    table, width = f"sheet{sheet:d}", len(info["columns"])
    where, values = "", []
    if search:
        where, values = "where instr(search, ?) > 0", [search.casefold()]

    order = "n"
    with closing(open_readonly(path)) as db:
        if sort is not None:
            key = _sort_expression(f"c{sort:d}", info["columns"][sort]["type"], info["comma"])
            db.create_function("casefold", 1, types.text_key, deterministic=True)
            direction = "desc" if descending else "asc"
            # Empty cells come last in both directions.
            order = f"{key} {direction} nulls last, n"

        total = info["rows"]
        if search:
            total = db.execute(f"select count(*) from {table} {where}", values).fetchone()[0]
        columns = "".join(f", substr(c{i}, 1, {max_cell + 1:d})" for i in range(width))
        rows = db.execute(
            f"select n{columns} from {table} {where} order by {order} limit ? offset ?",
            [*values, limit, offset],
        ).fetchall()

    def shorten(value):
        return value if value is None or len(value) <= max_cell else value[:max_cell] + "…"

    return [{"n": row[0], "values": [shorten(v) for v in row[1:]]} for row in rows], total


def _sort_expression(column: str, kind: str, comma: bool) -> str:
    """Every filled cell of a typed column is known to fit its type, so SQLite can convert
    them itself, which is several times faster than asking Python for each row."""
    filled = f"nullif(trim({column}, ' ' || char(9, 10, 13)), '')"
    if kind == "integer":
        return f"cast({filled} as integer)"
    if kind == "decimal":
        return f"cast({f"replace({filled}, ',', '.')" if comma else filled} as real)"
    if kind in ("date", "datetime"):  # to year-month-day, which sorts as text
        return (
            f"case when substr({filled}, 3, 1) = '.' then substr({filled}, 7, 4) || "
            f"substr({filled}, 4, 2) || substr({filled}, 1, 2) "
            f"else replace(replace({filled}, '-', ''), 'T', ' ') end"
        )
    if kind == "boolean":
        return f"lower({filled})"
    return f"casefold({column})"


def open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
