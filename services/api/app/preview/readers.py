"""CSV and XLSX files as sheets of rows, read one row at a time.

A cell is a string (what the file says), "" (an empty field) or None (nothing there at all,
for example a CSV line that stops early). Nothing is cleaned or reinterpreted.
"""

import csv
import datetime as dt
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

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
        # (position after the header, cells). The first item is the header, at position 0.
        self.rows = rows
        self.delimiter = delimiter


@contextmanager
def open_sheets(path: Path, file_format: str) -> Iterator[Iterator[Sheet]]:
    try:
        if file_format == "csv":
            with path.open(encoding="utf-8-sig", newline="") as text:
                delimiter = validation.sniff_delimiter(text.readline(validation.MAX_FIELD_CHARS))
                text.seek(0)
                rows = csv.reader(text, delimiter=delimiter, strict=True)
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
    except UnicodeDecodeError:
        raise FileRejected("not_utf8") from None
    except csv.Error:
        raise FileRejected("malformed_csv") from None
    except Exception as exc:
        # openpyxl raises many kinds of errors for workbooks it cannot understand.
        if file_format == "xlsx" and not isinstance(exc, MemoryError | OSError):
            raise FileRejected("invalid_xlsx") from exc
        raise


def _sheet(worksheet) -> Sheet:
    worksheet.reset_dimensions()  # the size written in the file is often wrong
    rows = ([_text(value) for value in row] for row in worksheet.iter_rows(values_only=True))
    return Sheet(worksheet.title, _numbered(rows, trim=True))


def _numbered(rows, trim: bool = False) -> Iterator[tuple[int, Row]]:
    """Skips blank lines. The first line with anything in it is the header."""
    header_at = None
    for position, row in enumerate(rows):
        if trim:
            while row and row[-1] is None:  # formatting often reaches far past the data
                row.pop()
        if not any(row):
            continue
        if header_at is None:
            header_at = position
        yield position - header_at, list(row)


def _text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float):
        return format(value, ".15g")  # as Excel shows it: 0.3, not 0.30000000000000004
    if isinstance(value, dt.datetime):
        if value.time() == dt.time():
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, dt.date | dt.time):
        return value.isoformat()
    return str(value)


def _check_shared_strings(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.filename.lower().endswith("sharedstrings.xml"):
                if entry.file_size > MAX_SHARED_STRINGS_BYTES:
                    raise FileRejected("archive_too_large")
