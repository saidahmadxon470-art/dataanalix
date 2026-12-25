"""CSV and XLSX files as sheets of rows, read one row at a time.

A cell is a string (what the file says), "" (an empty field) or None (nothing there at all,
for example a CSV line that stops early). Nothing is cleaned or reinterpreted here; a cell that a
workbook itself keeps as a number or a date is marked as such (`Stored`).
"""

import datetime as dt
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dataanalix_engine.reading import Stored
from openpyxl import load_workbook

from app.errors import FileRejected
from app.uploads import validation

MAX_SHEETS = 50
# Excel keeps every distinct text in one part that has to be held in memory.
MAX_SHARED_STRINGS_BYTES = 80 * validation.MB

Row = list[str | None]


class Sheet:
    def __init__(self, name: str, rows: Iterator[tuple[int, Row]], delimiter: str | None = None):
        self.name = name
        self.rows = rows  # (position in the file, cells), without blank lines
        self.delimiter = delimiter


@contextmanager
def open_sheets(path: Path, file_format: str) -> Iterator[Iterator[Sheet]]:
    try:
        if file_format == "csv":
            with validation.open_csv(path) as (rows, delimiter):
                yield iter([Sheet("", _numbered(rows), delimiter)])
        else:
            _check_shared_strings(path)
            # A file object, because openpyxl judges a path by its extension and ours has none.
            # data_only: the value Excel last calculated. Formulas are never evaluated.
            with path.open("rb") as file:
                book = load_workbook(file, read_only=True, data_only=True, keep_links=False)
                try:
                    yield (_sheet(ws) for ws in book.worksheets[:MAX_SHEETS])
                finally:
                    book.close()
    except FileRejected:
        raise
    except Exception as exc:
        # openpyxl raises many kinds of errors for workbooks it cannot understand.
        if file_format == "xlsx" and not isinstance(exc, MemoryError | OSError):
            raise FileRejected("invalid_xlsx") from exc
        raise


def _sheet(worksheet) -> Sheet:
    worksheet.reset_dimensions()  # the size written in the file is often wrong
    return Sheet(worksheet.title, _numbered(map(_cells, worksheet.iter_rows(values_only=True))))


def _numbered(rows) -> Iterator[tuple[int, Row]]:
    """Skips blank lines."""
    return ((position, row) for position, row in enumerate(rows) if any(row))


def _cells(row: tuple) -> Row:
    cells = [_text(value) for value in row]
    while cells and cells[-1] is None:  # formatting often reaches far past the data
        cells.pop()
    return cells


def _text(value) -> str | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return Stored("TRUE" if value else "FALSE")
    if isinstance(value, float):
        return Stored(format(value, ".15g"))  # as Excel shows it: 0.3, not 0.30000000000000004
    if isinstance(value, dt.datetime):
        if value.time() == dt.time():
            return Stored(value.date().isoformat())
        return Stored(value.isoformat(sep=" ", timespec="seconds"))
    if isinstance(value, dt.date):
        return Stored(value.isoformat())
    if isinstance(value, dt.time):
        return value.isoformat()
    return Stored(value) if isinstance(value, int) else str(value)


def _check_shared_strings(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.filename.lower().endswith("sharedstrings.xml"):
                if entry.file_size > MAX_SHARED_STRINGS_BYTES:
                    raise FileRejected("archive_too_large")
