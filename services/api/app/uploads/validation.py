"""Checks that an uploaded file really is what its name says.

The name and the browser's content type are only the first filter; the bytes decide. Nothing
in a file is executed, extracted to disk or followed. Only the standard library is used, and
memory use does not grow with the number of rows.
"""

import csv
import re
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from xml.parsers import expat

from app.errors import FileRejected

MB = 1024 * 1024
MAX_COLUMNS = 1000
MAX_FIELD_CHARS = 128 * 1024
MAX_ZIP_ENTRIES = 5000
MAX_UNPACKED_BYTES = 300 * MB
MAX_COMPRESSION_RATIO = 200

XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# What is stored, and what a browser may call it. Windows often calls CSV an Excel type.
FORMATS = {
    "csv": (
        "text/csv",
        {
            "",
            "text/csv",
            "text/plain",
            "text/comma-separated-values",
            "application/csv",
            "application/vnd.ms-excel",
            "application/octet-stream",
        },
    ),
    "xlsx": (XLSX_TYPE, {"", XLSX_TYPE, "application/zip", "application/octet-stream"}),
}

_OLE = b"\xd0\xcf\x11\xe0"  # old .xls, and password-protected .xlsx
_BINARY = (b"PK\x03\x04", b"%PDF", b"MZ", _OLE, b"\x7fELF", b"\x89PNG", b"GIF8", b"\x1f\x8b")
_MARKUP = ("<!doctype", "<html", "<?xml", "<script", "<svg")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_QUOTED = re.compile(r'"[^"]*"')

csv.field_size_limit(MAX_FIELD_CHARS)


def clean_filename(value: str) -> str:
    """The last part of whatever was sent, without control characters. Display only."""
    name = re.split(r"[/\\]", value)[-1]
    return "".join(c for c in name if c.isprintable()).strip()[-255:]


def format_of(filename: str, content_type: str) -> str:
    suffix = Path(filename).suffix.lower().lstrip(".")
    declared = content_type.split(";")[0].strip().lower()
    if suffix not in FORMATS or declared not in FORMATS[suffix][1]:
        raise FileRejected("unsupported_type")
    return suffix


def check(path: Path, file_format: str) -> None:
    """Raises FileRejected unless the file is a sound CSV or XLSX."""
    with path.open("rb") as file:
        head = file.read(8)
    if not head:
        raise FileRejected("empty_file")
    (_check_csv if file_format == "csv" else _check_xlsx)(path, head)


def _check_csv(path: Path, head: bytes) -> None:
    if head.startswith(_BINARY):
        raise FileRejected("unsupported_type")
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise FileRejected("not_utf8")
    try:
        with path.open(encoding="utf-8-sig", newline="") as text:
            first = text.readline(MAX_FIELD_CHARS)
            if first.lstrip().lower().startswith(_MARKUP):
                raise FileRejected("unsupported_type")
            delimiter = sniff_delimiter(first)
            text.seek(0)
            rows = csv.reader(_printable(text), delimiter=delimiter, strict=True)
            header = next(rows, None)
            if not header or not any(cell.strip() for cell in header):
                raise FileRejected("empty_file")
            if len(header) > MAX_COLUMNS:
                raise FileRejected("too_many_columns")
            for row in rows:
                if len(row) > len(header):
                    raise FileRejected("malformed_csv")
    except UnicodeDecodeError:
        raise FileRejected("not_utf8") from None
    except csv.Error:
        raise FileRejected("malformed_csv") from None


def sniff_delimiter(first_line: str) -> str:
    """The separator used most in the header, ignoring what is inside quotes."""
    return max(",;\t|", key=_QUOTED.sub("", first_line).count)


def _printable(lines):
    for line in lines:
        if _CONTROL.search(line):
            raise FileRejected("malformed_csv")
        yield line


def _check_xlsx(path: Path, head: bytes) -> None:
    if head.startswith(_OLE):
        raise FileRejected("protected_workbook")
    if not head.startswith(b"PK\x03\x04"):
        raise FileRejected("invalid_xlsx")
    try:
        with zipfile.ZipFile(path) as archive:
            _check_entries(archive, path.stat().st_size)
            _read_entries(archive)
            types = archive.read("[Content_Types].xml")
            if b"macroEnabled" in types:
                raise FileRejected("unsafe_workbook")
            if b"spreadsheetml.sheet.main+xml" not in types:
                raise FileRejected("invalid_xlsx")
    except (zipfile.BadZipFile, zlib.error, expat.ExpatError, EOFError, OSError, ValueError):
        raise FileRejected("invalid_xlsx") from None
    except NotImplementedError:  # a compression method Python does not have
        raise FileRejected("invalid_xlsx") from None


def _check_entries(archive: zipfile.ZipFile, size: int) -> None:
    """What the archive's directory says, before anything is unpacked."""
    entries = archive.infolist()
    if len(entries) > MAX_ZIP_ENTRIES:
        raise FileRejected("archive_too_large")
    names = [entry.filename for entry in entries]
    if len(set(names)) != len(names):
        raise FileRejected("invalid_xlsx")
    for entry in entries:
        parts = PurePosixPath(entry.filename)
        if parts.is_absolute() or ".." in parts.parts or "\\" in entry.filename:
            raise FileRejected("invalid_xlsx")
        if entry.flag_bits & 0x1:
            raise FileRejected("protected_workbook")
        if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise FileRejected("invalid_xlsx")
    unpacked = sum(entry.file_size for entry in entries)
    bomb = unpacked > 10 * MB and unpacked > size * MAX_COMPRESSION_RATIO
    if unpacked > MAX_UNPACKED_BYTES or bomb:
        raise FileRejected("archive_too_large")

    lower = [name.lower() for name in names]
    if any(
        name.endswith("vbaproject.bin") or name.startswith(("xl/activex/", "xl/embeddings/"))
        for name in lower
    ):
        raise FileRejected("unsafe_workbook")
    required = {"[Content_Types].xml", "xl/workbook.xml"}
    if not required <= set(names) or not any(n.startswith("xl/worksheets/") for n in lower):
        raise FileRejected("invalid_xlsx")


def _read_entries(archive: zipfile.ZipFile) -> None:
    """Unpacks everything in memory, piece by piece: checksums, real size, and XML syntax."""

    def refuse_doctype(*_):  # entity definitions: not used by Office files, used by attacks
        raise FileRejected("invalid_xlsx")

    total = 0
    for entry in archive.infolist():
        parser = None
        if entry.filename.lower().endswith((".xml", ".rels")):
            parser = expat.ParserCreate()
            parser.StartDoctypeDeclHandler = refuse_doctype
        with archive.open(entry) as content:
            while chunk := content.read(64 * 1024):
                total += len(chunk)
                if total > MAX_UNPACKED_BYTES:
                    raise FileRejected("archive_too_large")
                if parser:
                    parser.Parse(chunk, False)
        if parser:
            parser.Parse(b"", True)
