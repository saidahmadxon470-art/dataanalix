"""Checks that an uploaded file really is what its name says.

The name and the browser's content type are only the first filter; the bytes decide. Nothing
in a file is executed, extracted to disk or followed. Only the standard library is used, and
memory use does not grow with the number of rows.
"""

import codecs
import csv
import gzip
import io
import re
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import chain, islice
from pathlib import Path, PurePosixPath
from typing import BinaryIO, TextIO
from xml.parsers import expat

from dataanalix_engine import layout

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
DELIMITERS = ",;\t|"
# Excel may write its separator on a line of its own, above the table.
_SEP_LINE = re.compile(r"sep=(.?)\s*", re.IGNORECASE)
# How many lines are looked at to find what separates the columns.
_SNIFFED_LINES = 20
_WORD = re.compile(r"[^\W\d_]{3,}")
_CYRILLIC_WORD = re.compile(r"[А-ЯЁЎ]?[а-яёў]+|[А-ЯЁЎ]+")  # as people write: not "уХННБ"
# Signs that are the same in each of Windows' old encodings, the hard space above all.
_SHARED = frozenset("\u00a0‘’“”„«»–—…•")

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
    with _bytes(path) if file_format == "csv" else path.open("rb") as file:
        head = file.read(8)
    if not head:
        raise FileRejected("empty_file")
    (_check_csv if file_format == "csv" else _check_xlsx)(path, head)


def _check_csv(path: Path, head: bytes) -> None:
    if head.startswith(_BINARY):
        raise FileRejected("unsupported_type")
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise FileRejected("not_utf8")
    with open_csv(path, unknown=True) as (rows, _):
        filled = (row for row in rows if any(row))
        first = list(islice(filled, layout.HEAD_ROWS))
        if not first or not any(cell.strip() for cell in first[0]):
            raise FileRejected("empty_file")
        header_at = layout.header_at(first)  # the same rule as when the table is read
        width = len(first[header_at])
        if max(map(len, first[: header_at + 1])) > MAX_COLUMNS:
            raise FileRejected("too_many_columns")
        for row in chain(first[header_at + 1 :], filled):
            if len(row) > width:
                raise FileRejected("malformed_csv")


@contextmanager
def open_csv(path: Path, *, unknown: bool = False) -> Iterator[tuple[Iterator[list[str]], str]]:
    """The lines of a CSV file as lists of cells, and what separates its columns. An `unknown`
    file, not checked before, is refused when it holds control characters."""
    try:
        with _text(path, _encoding(path)) as text:
            lines = [text.readline(MAX_FIELD_CHARS) for _ in range(_SNIFFED_LINES)]
            if lines[0].lstrip().lower().startswith(_MARKUP):
                raise FileRejected("unsupported_type")
            text.seek(0)
            delimiter = sniff_delimiter(lines)
            if said := _SEP_LINE.fullmatch(lines[0]):
                text.readline()
                delimiter = said[1] if said[1] in tuple(DELIMITERS) else delimiter
            content = _printable(text) if unknown else text
            yield csv.reader(content, delimiter=delimiter, strict=True), delimiter
    except UnicodeDecodeError:
        raise FileRejected("not_utf8") from None
    except csv.Error:
        raise FileRejected("malformed_csv") from None


def _bytes(path: Path) -> BinaryIO:
    """A CSV file as it was written, though it may lie here compressed. It is read as it is
    unpacked, with no second copy on a disk that may be small."""
    with path.open("rb") as file:
        packed = file.read(2) == b"\x1f\x8b"
    return gzip.open(path, "rb") if packed else path.open("rb")


def _text(path: Path, encoding: str) -> TextIO:
    return io.TextIOWrapper(_bytes(path), encoding=encoding, newline="")


def _encoding(path: Path) -> str:
    """UTF-8, unless the bytes cannot be that and make sense in Windows' old encoding, in which
    Excel still saves an ordinary CSV file: as Russian words, or as signs beside plain letters."""
    if _is_utf8(path):
        return "utf-8-sig"
    words: Counter[bool] = Counter()
    signs: set[str] = set()
    with _bytes(path) as file:
        while (chunk := file.read(MB)) and words.total() < 1000:
            text = chunk.decode("cp1251", "replace")
            signs |= {sign for sign in set(text) if not sign.isascii()}
            found = _WORD.findall(text)
            words.update(bool(_CYRILLIC_WORD.fullmatch(w)) for w in found if not w.isascii())
    russian = words[True] and words[True] >= 0.9 * words.total()
    return "cp1251" if russian or signs <= _SHARED else "utf-8-sig"


def _is_utf8(path: Path) -> bool:
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        with _bytes(path) as file:
            while chunk := file.read(MB):
                decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return False
    return True


def sniff_delimiter(lines: list[str]) -> str:
    """The separator that the most lines have, and have the same number of; inside quotes it is
    only text. A decimal comma is on many lines too, but not in the header."""

    def steadiness(delimiter: str) -> tuple[int, int, bool]:
        counts = Counter(_QUOTED.sub("", line).count(delimiter) for line in lines if line.strip())
        del counts[0]
        times, count = max(((times, n) for n, times in counts.items()), default=(0, 0))
        return times, count, count > 0 and delimiter != ","  # a comma may be part of the text

    return max(DELIMITERS, key=steadiness)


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
