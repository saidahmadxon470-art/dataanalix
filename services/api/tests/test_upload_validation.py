import pytest
from files import CSV, PARTS, XLSX_TYPE, xlsx

from app.errors import FileRejected
from app.uploads import validation


def rejected(tmp_path, content: bytes, file_format: str) -> str | None:
    path = tmp_path / "file"
    path.write_bytes(content)
    try:
        validation.check(path, file_format)
    except FileRejected as error:
        return error.code
    return None


@pytest.mark.parametrize(
    "content",
    [
        CSV,
        "﻿hudud;savdo\nToshkent;120,5\nQo'qon;80\n".encode(),  # Excel: BOM and ;
        b"a\tb\n1\t2\n",
        b"name\nonly one column\n",
        b"a,b\n",  # a header and no rows yet
        b'a,b\n"two\nlines","say ""hi"""\n',
        b"a,b,c\n1,2\n\n",  # short and empty rows
        b'"x,y,z";b\n1;2\n',  # the separator is not the comma inside quotes
        b";;\nnom;soni;summa\nUn;1;5000\n",  # an empty row above the table
        "Савдо ҳисоботи\n\nНом;Сумма\nУн;5000\n".encode(),  # a title above the table
        "Товар;Сумма\r\nЧай чёрный;12 500,00\r\n".encode("cp1251"),  # Excel in Russian
        "Mahsulot;Summa\r\nUn;12\u00a0500\r\n".encode("cp1251"),  # a hard space, no other letter
        b"sep=;\r\nnom;summa\r\nUn;5000\r\n",  # Excel's own line about the separator
    ],
)
def test_accepts_csv(tmp_path, content):
    assert rejected(tmp_path, content, "csv") is None


@pytest.mark.parametrize(
    "content, code",
    [
        (b"", "empty_file"),
        (b"\n\n", "empty_file"),
        (b",,\n,,\n", "empty_file"),
        ("a,b\ncafé,1\n".encode("cp1252"), "not_utf8"),  # letters of another old encoding
        ("a,b\n北京,1\n".encode("gbk"), "not_utf8"),
        ("a,b\n1,2\n".encode("utf-16"), "not_utf8"),
        (b'a,b\n"never closed,1\n', "malformed_csv"),
        (b"a,b\n1,2,3\n", "malformed_csv"),
        (b"a,b\n1,\x002\n", "malformed_csv"),
        (b"a\n" + b"x" * 200_000 + b"\n", "malformed_csv"),
        (b"%PDF-1.7\n1 0 obj\n", "unsupported_type"),
        (b"MZ\x90\x00\x03", "unsupported_type"),
        (b"<!DOCTYPE html><html></html>", "unsupported_type"),
        (xlsx(), "unsupported_type"),
        (b",".join([b"c"] * 1001) + b"\n", "too_many_columns"),
    ],
)
def test_refuses_csv(tmp_path, content, code):
    assert rejected(tmp_path, content, "csv") == code


def test_accepts_xlsx(tmp_path):
    assert rejected(tmp_path, xlsx(), "xlsx") is None


@pytest.mark.parametrize(
    "content, code",
    [
        (CSV, "invalid_xlsx"),
        (b"\xd0\xcf\x11\xe0" + b"\0" * 100, "protected_workbook"),
        (xlsx()[:200], "invalid_xlsx"),  # cut off
        (xlsx(without=("xl/workbook.xml",)), "invalid_xlsx"),
        (xlsx(without=("xl/worksheets/sheet1.xml",)), "invalid_xlsx"),
        (xlsx({"xl/worksheets/sheet1.xml": "<worksheet><not closed>"}), "invalid_xlsx"),
        (xlsx({"xl/workbook.xml": '<!DOCTYPE x [<!ENTITY a "a">]><x>&a;</x>'}), "invalid_xlsx"),
        (xlsx({"../outside.xml": "<a/>"}), "invalid_xlsx"),
        (xlsx({"xl/vbaProject.bin": b"macro"}), "unsafe_workbook"),
        (xlsx({"xl/embeddings/object1.bin": b"ole"}), "unsafe_workbook"),
        (
            xlsx(
                {
                    "[Content_Types].xml": PARTS["[Content_Types].xml"].replace(
                        "sheet.main+xml", "sheet.macroEnabled.main+xml"
                    )
                }
            ),
            "unsafe_workbook",
        ),
        (xlsx({"xl/media/zeros.bin": b"\0" * (20 * validation.MB)}), "archive_too_large"),
    ],
)
def test_refuses_xlsx(tmp_path, content, code):
    assert rejected(tmp_path, content, "xlsx") == code


def test_a_damaged_entry_is_noticed(tmp_path):
    content = bytearray(xlsx({"xl/media/image.bin": bytes(range(256)) * 20}))
    name = content.find(b"xl/media/image.bin")
    content[name + 40] ^= 0xFF  # inside that entry's compressed data
    assert rejected(tmp_path, bytes(content), "xlsx") == "invalid_xlsx"


@pytest.mark.parametrize(
    "filename, content_type, expected",
    [
        ("a.csv", "text/csv", "csv"),
        ("A.CSV", "application/vnd.ms-excel", "csv"),  # what Windows often says
        ("book.xlsx", XLSX_TYPE, "xlsx"),
        ("book.xlsx", "", "xlsx"),
    ],
)
def test_names_and_types(filename, content_type, expected):
    assert validation.format_of(filename, content_type) == expected


@pytest.mark.parametrize(
    "filename, content_type",
    [
        ("a.txt", "text/csv"),
        ("a.csv.exe", "text/csv"),
        ("a.xls", "application/vnd.ms-excel"),
        ("a.xlsm", XLSX_TYPE),
        ("csv", "text/csv"),
        ("a.csv", "image/png"),
        ("a.xlsx", "text/html"),
    ],
)
def test_other_names_and_types_are_refused(filename, content_type):
    with pytest.raises(FileRejected):
        validation.format_of(filename, content_type)


@pytest.mark.parametrize(
    "sent, kept",
    [
        ("../../etc/passwd.csv", "passwd.csv"),
        ("C:\\Users\\x\\sales.csv", "sales.csv"),
        ("a\x00\nb.csv", "ab.csv"),
        ("Savdo hisoboti (1).xlsx", "Savdo hisoboti (1).xlsx"),
        ("x" * 300 + ".csv", "x" * 251 + ".csv"),
    ],
)
def test_file_names_are_cleaned(sent, kept):
    assert validation.clean_filename(sent) == kept
