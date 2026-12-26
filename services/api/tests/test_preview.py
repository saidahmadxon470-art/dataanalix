"""Reading files into pages, without a database or storage."""

import datetime as dt
import hashlib
import io
import threading
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor

import pytest
from dataanalix_engine import values as types
from openpyxl import Workbook

from app.errors import FileRejected
from app.preview import index, service
from app.preview.cache import PreviewCache


def build(tmp_path, content: bytes, file_format: str = "csv"):
    source = tmp_path / "source"
    source.write_bytes(content)
    target = tmp_path / "index.sqlite"
    target.unlink(missing_ok=True)
    meta = index.build(source, file_format, target)
    assert source.read_bytes() == content  # the original is never touched
    return target, meta["sheets"]


def page(target, sheets, sheet=0, offset=0, limit=50, search="", sort=None, descending=False):
    return index.read_page(
        target,
        sheet,
        sheets[sheet],
        offset=offset,
        limit=limit,
        search=search,
        sort=sort,
        descending=descending,
        max_cell=1000,
    )


def values(result):
    return [row["values"] for row in result[0]]


def column(result, at):
    return [row["values"][at] for row in result[0]]


def workbook(*sheets) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets:
        worksheet = book.create_sheet(name)
        for row in rows:
            worksheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_csv_columns_types_and_cells(tmp_path):
    content = (
        "﻿name,count,price,joined,seen,active,code,note\n"
        'Ali,10,1.5,2026-01-31,2026-01-31 09:30,true,007,"a, b"\n'
        "Vali,,2,01.02.2026,2026-02-01T00:00:00,FALSE,012,\n"
        "Guli,-3\n"
    ).encode()
    target, sheets = build(tmp_path, content)

    assert [(c["name"], c["type"]) for c in index.own_columns(sheets[0])] == [
        ("name", "text"),
        ("count", "integer"),
        ("price", "decimal"),
        ("joined", "date"),
        ("seen", "datetime"),
        ("active", "boolean"),
        ("code", "text"),  # leading zeros are part of the value
        ("note", "text"),
    ]
    rows, total = page(target, sheets)
    assert total == 3
    assert rows[1]["values"][1] == "" and rows[1]["values"][7] == ""  # empty fields
    assert rows[2]["values"][2:8] == [None] * 6  # the line stopped early
    assert [row["n"] for row in rows] == [1, 2, 3]
    # The file has no column for the money of a sale, so it is calculated.
    assert sheets[0]["made"] == 8 and sheets[0]["columns"][8]["name"] == "price × count"
    assert index.money(sheets[0]).at == 8
    assert [row["values"][8] for row in rows] == ["15", None, None]


def test_semicolons_and_comma_decimals(tmp_path):
    target, sheets = build(tmp_path, b"hudud;savdo\nA;120,5\nB;9,25\n")

    assert sheets[0]["columns"][1]["type"] == "decimal"
    assert column(page(target, sheets, sort=1), 1) == ["9,25", "120,5"]


@pytest.mark.parametrize(
    "cells, kind",
    [
        (["1", "2.5"], "decimal"),
        (["1", "x"], "text"),
        (["2026-02-30"], "text"),  # not a real day
        (["03/04/2026"], "text"),  # March or April: not guessed
        (["NULL", "5"], "text"),  # a word is not silently turned into a gap
        (["1234567890123456789012"], "decimal"),
        (["", " "], "empty"),
        (["yes", "no"], "text"),
    ],
)
def test_types_are_decided_cautiously(cells, kind):
    detector = types.Detector(comma=False)
    for cell in cells:
        detector.add(cell)
    assert detector.result == kind


def test_blank_lines_are_skipped_and_positions_kept(tmp_path):
    target, sheets = build(tmp_path, b"\na,b\n1,2\n\n3,4\n")

    rows, total = page(target, sheets)
    assert total == 2 and [row["n"] for row in rows] == [1, 3]


def test_an_empty_dataset_has_columns_and_no_rows(tmp_path):
    target, sheets = build(tmp_path, b"a,b\n")

    assert sheets[0]["rows"] == 0
    assert [c["type"] for c in sheets[0]["columns"]] == ["empty", "empty"]
    assert page(target, sheets) == ([], 0)


def test_pages(tmp_path):
    target, sheets = build(tmp_path, ("n\n" + "".join(f"{i}\n" for i in range(1, 121))).encode())

    assert column(page(target, sheets, offset=50, limit=50), 0) == [str(i) for i in range(51, 101)]
    assert len(page(target, sheets, offset=100, limit=50)[0]) == 20
    assert page(target, sheets, offset=500)[0] == []


def test_search_ignores_case_in_any_alphabet_and_takes_text_literally(tmp_path):
    content = "city,note\nТошкент,50%\nSamarkand,a_b\nBukhara,x'); drop table sheet0; --\n"
    target, sheets = build(tmp_path, content.encode())

    for term, found in [
        ("тошКЕНТ", ["Тошкент"]),
        ("%", ["Тошкент"]),
        ("_", ["Samarkand"]),
        ("'); drop", ["Bukhara"]),
        ("nothing", []),
    ]:
        rows, matched = page(target, sheets, search=term)
        assert [row["values"][0] for row in rows] == found, term
        assert matched == len(found)
    assert page(target, sheets)[1] == 3
    # A term cannot match across the border between two cells.
    assert page(target, sheets, search="кент50")[1] == 0


@pytest.mark.parametrize(
    "cells, ascending",
    [
        (["10", "9", "-1", ""], ["-1", "9", "10", ""]),
        (["b", "A", "c", ""], ["A", "b", "c", ""]),
        (["02.01.2026", "2025-12-31", ""], ["2025-12-31", "02.01.2026", ""]),
        (["2026-01-02 10:00", "2026-01-02T09:00:00", "2026-01-02"], None),
        (["+5", " 40 ", "7"], ["+5", "7", " 40 "]),
        (["1e3", "999.5", "-.5"], ["-.5", "999.5", "1e3"]),
        (["true", "false", ""], ["false", "true", ""]),
    ],
)
def test_sorting_follows_the_type_with_empty_cells_last(tmp_path, cells, ascending):
    content = ("v,x\n" + "".join(f"{cell},1\n" for cell in cells)).encode()
    target, sheets = build(tmp_path, content)
    ascending = ascending or ["2026-01-02", "2026-01-02T09:00:00", "2026-01-02 10:00"]

    assert column(page(target, sheets, sort=0), 0) == ascending
    filled = [c for c in ascending if c]
    gaps = [c for c in ascending if not c]
    assert column(page(target, sheets, sort=0, descending=True), 0) == [*filled[::-1], *gaps]


def test_xlsx_sheets_dates_numbers_and_gaps(tmp_path):
    content = workbook(
        (
            "Savdo",
            [
                ["day", "at", "sum", "ok", "code", None],
                [dt.date(2026, 1, 5), dt.datetime(2026, 1, 5, 14, 30), 0.1 + 0.2, True, "007"],
                [None, None, 7, False, None, "extra"],  # wider than the header
                [None] * 6,
            ],
        ),
        ("Empty", []),
    )
    target, sheets = build(tmp_path, content, "xlsx")

    assert [s["name"] for s in sheets] == ["Savdo", "Empty"]
    assert [(c["name"], c["type"]) for c in sheets[0]["columns"]] == [
        ("day", "date"),
        ("at", "datetime"),
        ("sum", "decimal"),
        ("ok", "boolean"),
        ("code", "text"),
        ("", "text"),
    ]
    assert values(page(target, sheets)) == [
        ["2026-01-05", "2026-01-05 14:30:00", "0.3", "TRUE", "007", None],
        [None, None, "7", "FALSE", None, "extra"],
    ]
    assert sheets[1] == {"name": "Empty", "rows": 0, "columns": [], "comma": False}
    assert page(target, sheets, sheet=1) == ([], 0)


@pytest.mark.parametrize(
    "content, file_format, code",
    [
        (b"a,b\n\xff,1\n", "csv", "not_utf8"),
        (b'a,b\n"open,1\n', "csv", "malformed_csv"),
        (b"PK\x03\x04 nonsense", "xlsx", "invalid_xlsx"),
        (b",".join([b"c"] * 1001) + b"\n", "csv", "too_many_columns"),
    ],
)
def test_unreadable_files_are_named(tmp_path, content, file_format, code):
    source = tmp_path / "source"
    source.write_bytes(content)
    with pytest.raises(FileRejected) as rejected:
        index.build(source, file_format, tmp_path / "index.sqlite")
    assert rejected.value.code == code


def test_a_large_file_needs_little_memory(tmp_path):
    source = tmp_path / "big.csv"
    with source.open("w", encoding="utf-8", newline="") as file:
        file.write("id,city,amount,day\n")
        for i in range(200_000):
            file.write(f"{i},City {i % 100},{i % 977}.5,2026-01-{i % 28 + 1:02d}\n")
    target = tmp_path / "index.sqlite"

    tracemalloc.start()
    started = time.perf_counter()
    sheets = index.build(source, "csv", target)["sheets"]
    built = time.perf_counter() - started
    build_peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.reset_peak()
    started = time.perf_counter()
    rows, matched = page(target, sheets, offset=1000, sort=2, descending=True, search="city 7")
    queried = time.perf_counter() - started
    query_peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    print(
        f"\n200k rows, {source.stat().st_size / 1e6:.1f} MB: index {built:.1f}s "
        f"(peak {build_peak / 1e6:.1f} MB), search+sort page {queried:.2f}s "
        f"(peak {query_peak / 1e6:.1f} MB), index {target.stat().st_size / 1e6:.0f} MB"
    )
    assert sheets[0]["rows"] == 200_000 and len(rows) == 50 and matched > 20_000
    assert build_peak < 10e6 and query_peak < 5e6  # Python allocations, not the whole process


def test_the_cache_builds_once_reports_failures_and_stays_small(tmp_path):
    cache = PreviewCache(tmp_path / "cache", max_bytes=10)
    calls = []

    def good(target):
        calls.append(target)
        target.write_bytes(b"12345678")

    def bad(target):
        raise FileRejected("not_utf8")

    def wait(path):
        for _ in range(200):
            if cache.get(path):
                return
            time.sleep(0.01)
        raise AssertionError("not built")

    first, second = cache.path("a", "1" * 64), cache.path("b", "2" * 64)
    assert cache.request(first, good) is None
    wait(first)
    assert len(calls) == 1

    time.sleep(0.05)
    cache.request(second, good)
    wait(second)
    assert cache.get(first) is None  # over the limit: the older one went

    broken = cache.path("c", "3" * 64)
    cache.request(broken, bad)
    for _ in range(200):
        if cache.request(broken, bad) == "not_utf8":
            break
        time.sleep(0.01)
    assert cache.request(broken, good) == "not_utf8"  # remembered

    cache.discard("b")
    assert cache.get(second) is None
    cache.close()


def test_a_server_that_stops_between_requests_waits_for_the_file(tmp_path):
    waiting = PreviewCache(tmp_path / "cache", max_bytes=1000, wait_seconds=10)
    path = waiting.path("a", "1" * 64)
    calls, release = [], threading.Event()

    def build(target):
        calls.append(target)
        assert release.wait(5)
        target.write_bytes(b"1")

    with ThreadPoolExecutor() as people:  # who else needs the same file waits for the same work
        asked = [people.submit(waiting.request, path, build) for _ in range(3)]
        release.set()
        assert [found.result() for found in asked] == [None, None, None]
    assert waiting.get(path) == path and len(calls) == 1

    def outage(_):
        raise OSError("no connection")

    other = waiting.path("b", "2" * 64)
    assert waiting.request(other, outage) == "unavailable"  # told by the call that waited
    assert waiting.request(other, build) is None and waiting.get(other) == other
    waiting.close()

    impatient = PreviewCache(tmp_path / "other", max_bytes=1000, wait_seconds=0.05)
    release.clear()
    late = impatient.path("c", "3" * 64)
    assert impatient.request(late, build) is None and impatient.get(late) is None  # still preparing
    release.set()
    impatient.close()
    assert impatient.get(late) == late


def test_one_request_may_wait_longer_than_the_others(tmp_path):
    cache = PreviewCache(tmp_path / "cache", max_bytes=1000)
    path, release = cache.path("a", "1" * 64), threading.Event()

    def build(target):
        assert release.wait(5)
        target.write_bytes(b"1")

    assert cache.request(path, build) is None and cache.get(path) is None
    assert cache.request(path, build, 0.05) is None and cache.get(path) is None
    threading.Timer(0.1, release.set).start()
    assert cache.request(path, build, 5) is None and cache.get(path) == path
    cache.close()


def test_a_wide_table_gets_smaller_pages(tmp_path):
    header = ",".join(f"c{i}" for i in range(1000))
    target, sheets = build(tmp_path, f"{header}\n".encode() + b"x\n" * 100)

    class Cache:
        def path(self, *_):
            return target

        def get(self, path):
            return path

    dataset = {"storage_path": "o/p/f/original.csv", "content_sha256": hashlib.sha256().hexdigest()}
    result = service.page(
        Cache(), None, dataset, sheet=0, number=2, limit=200, search="", sort=None, descending=False
    )
    assert result["limit"] == 40 and result["rows"][0]["n"] == 41
