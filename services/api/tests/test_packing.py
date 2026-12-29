"""A large CSV file is stored compressed, and everything that reads it sees the file itself."""

import gzip
import sqlite3
from contextlib import closing

import pytest

from app.errors import FileRejected
from app.preview import index
from app.uploads import packing, validation

TEXT = "".join(f"2026-10-01;Non;{i}\n" for i in range(20_000)).encode()


def test_what_is_packed_comes_back_byte_for_byte(tmp_path):
    path = tmp_path / "file"
    path.write_bytes(TEXT)
    packed, size, digest = packing.pack(path)
    assert size == packed.stat().st_size < len(TEXT) / 3 and len(digest) == 64
    assert b"".join(packing.unpacked([packed.read_bytes()])) == TEXT


def test_a_file_that_is_not_compressed_stays_as_it_is():
    for content in (b"", b"a", TEXT):
        pieces = (content[i : i + 1] for i in range(min(len(content), 3)))
        assert b"".join(packing.unpacked(pieces)) == content[:3]


def test_it_is_unpacked_however_it_arrives():
    small = gzip.compress(TEXT)
    for step in (1, 7, 100_000):
        pieces = (small[i : i + step] for i in range(0, len(small), step))
        assert b"".join(packing.unpacked(pieces)) == TEXT


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (gzip.compress(b"0" * 2000), "file_too_large"),
        (gzip.compress(TEXT[:900])[:-4], "unsupported_type"),
        (gzip.compress(b"a;b\n") + b"more", "unsupported_type"),
        (b"\x1f\x8b" + b"not compressed at all", "unsupported_type"),
    ],
)
def test_a_broken_or_endless_file_is_refused(content, code):
    with pytest.raises(FileRejected) as refused:
        b"".join(packing.unpacked([content], limit=1000))
    assert refused.value.code == code


def test_a_compressed_file_is_indexed_without_a_copy_of_it(tmp_path):
    for encoding in ("utf-8", "cp1251"):
        content = "Sana;Mahsulot;Summa\n2026-10-01;Нон;1000\n2026-10-02;Чой;2000\n".encode(encoding)
        made = []
        for name, stored in (("plain", content), ("packed", gzip.compress(content))):
            (tmp_path / name).write_bytes(stored)
            target = tmp_path / f"{name}-{encoding}.sqlite"
            index.build(tmp_path / name, "csv", target)
            with closing(sqlite3.connect(target)) as db:
                made.append(db.execute("select * from sheet0").fetchall())
        assert made[0] == made[1] and len(made[0]) == 2
    assert (
        len(list(tmp_path.iterdir())) == 6
    )  # the two files, written twice, and an index of each in each encoding


def test_a_compressed_upload_is_checked_without_a_copy_of_it(tmp_path):
    path = tmp_path / "file"
    path.write_bytes(gzip.compress(b"Sana;Summa\n2026-10-01;1000\n"))
    packing.check(path)
    validation.check(path, "csv")
    assert list(tmp_path.iterdir()) == [path]
