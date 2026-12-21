"""Phase 25 speed-ups that need no database, checked against the plain way of doing the same."""

import sqlite3
import tempfile
import time
import tracemalloc
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from dataanalix_engine import cleaning
from helpers import make_settings

from app.analysis import service as analysis_service
from app.cleaning import engine as cleaning_engine
from app.cleaning import service as cleaning_service
from app.db.database import _begin_as
from app.main import create_app
from app.models import Principal
from app.preview import index
from app.reports import service as reports_service
from app.verification import service as verification_service


def test_the_sql_blank_test_agrees_with_the_python_one_for_the_first_character_of_every_cell():
    with closing(sqlite3.connect(":memory:")) as db:
        check_blank(db)


def check_blank(db):
    db.create_function("is_blank", 1, cleaning.is_blank, deterministic=True)
    db.execute("create table t (c text)")
    codes = [c for c in range(0x110000) if not 0xD800 <= c <= 0xDFFF and c != 0]
    db.executemany("insert into t values (?)", [(chr(c),) for c in codes])
    db.executemany("insert into t values (?)", [(chr(c) + "x",) for c in codes[:5000]])
    db.executemany("insert into t values (?)", [("  " + chr(c),) for c in codes[:5000]])
    db.executemany("insert into t values (?)", [(v,) for v in (None, "", " ", "\u00a0 \u2003")])
    expression = cleaning_engine._blank("c")
    wrong = db.execute(
        f"select c from t where ({expression}) != is_blank(c) or (c is null and not is_blank(c))"
    ).fetchall()
    assert wrong == []


def test_a_transaction_is_opened_as_the_user_in_one_statement_with_nothing_but_the_id_in_it():
    user = uuid4()
    opening = _begin_as(Principal(user_id=user))
    assert opening == (
        "begin; set local role authenticated;"
        f' set local request.jwt.claims = \'{{"sub": "{user}", "role": "authenticated"}}\''
    )
    assert opening.count("'") == 2 and "--" not in opening and "\\" not in opening


@pytest.mark.parametrize("bad", ["x'; drop table users; --", "not-a-uuid", "", "1"])
def test_an_id_that_is_not_a_uuid_never_reaches_the_server_as_text(bad):
    with pytest.raises(ValueError):
        _begin_as(Principal(user_id=bad))  # a wrong type is refused, not quoted


def test_a_uuid_is_always_written_in_its_one_plain_form():
    user = UUID("ABCDEF12-1234-5678-1234-567812345678")
    assert "abcdef12-1234-5678-1234-567812345678" in _begin_as(Principal(user_id=user))


@pytest.fixture
def restore_limits():
    yield
    for module in (analysis_service, verification_service, reports_service, cleaning_service):
        module.set_parallel(2)


def test_how_many_heavy_jobs_run_at_once_is_a_setting(restore_limits):
    create_app(
        make_settings(
            analysis_parallel=1, verification_parallel=3, report_parallel=1, cleaning_parallel=1,
            upload_parallel=2, preview_workers=1,
        )
    )  # fmt: skip

    def free(module):
        taken = 0
        while module._slots.acquire(blocking=False):
            taken += 1
        for _ in range(taken):
            module._slots.release()
        return taken

    assert free(analysis_service) == 1 and free(verification_service) == 3
    assert free(reports_service) == 1 and free(cleaning_service) == 1


@pytest.mark.parametrize("name", ["analysis_parallel", "report_parallel", "upload_parallel"])
@pytest.mark.parametrize("value", [0, -1])
def test_a_limit_of_nothing_is_refused_at_start(name, value):
    with pytest.raises(ValueError):
        make_settings(**{name: value})


def test_reading_a_file_into_an_index_keeps_memory_flat_and_finishes_in_reasonable_time():
    """A guard, not a benchmark: 20,000 rows must not be held in memory, and must not crawl.
    The bound is about 25 times what was measured, so a slow machine does not fail it."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "a.csv"
        with source.open("w", newline="") as out:
            out.write("day,city,qty,note\n")
            for i in range(20_000):
                out.write(f"2026-01-{1 + i % 28:02d},City{i % 5},{i % 9},row number {i}\n")
        tracemalloc.start()
        started = time.perf_counter()
        info = index.build(source, "csv", Path(folder) / "i.sqlite")
        elapsed = time.perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    assert info["sheets"][0]["rows"] == 20_000
    assert [c["type"] for c in info["sheets"][0]["columns"]] == ["date", "text", "integer", "text"]
    assert peak < 20 * 1024 * 1024, peak
    assert elapsed < 25, elapsed
