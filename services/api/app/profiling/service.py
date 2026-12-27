"""Profiles a dataset from its preview index and keeps the result with the dataset.

The numbers come from `dataanalix_engine.profiling`; this module only feeds it and stores what it
says. The original file is never opened here, only the index built from a copy of it.
"""

import json
from contextlib import closing
from pathlib import Path

from dataanalix_engine import profiling

from app.db.database import Database, Row
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed

WAIT_SECONDS = 15  # for a file of a million rows; most take less than one


def compute(path: Path) -> dict:
    """Every sheet of one indexed file. One column is in memory at a time."""
    sheets = []
    with closing(index.open_readonly(path)) as db:
        for number, info in enumerate(index.read_meta(path)):
            table = f"sheet{number:d}"  # positions only: nothing from the file reaches SQL text
            columns = [_column(db, number, info, i) for i in range(len(info["columns"]))]
            copies = []
            if columns:
                # A short line and an empty field are the same thing when comparing rows.
                every = ", ".join(f"ifnull(c{i:d}, '')" for i in range(len(columns)))
                copies = db.execute(
                    f"select count(*), min(n) from {table} group by {every} having count(*) > 1"
                )
            summary = profiling.summarise(info["rows"], columns, copies)
            sheets.append({"name": info["name"], "made": info.get("made")} | summary)
    return {"sheets": sheets}


def _column(db, sheet: int, info: dict, at: int) -> dict:
    return profiling.profile_column(
        info["columns"][at]["name"],
        info["columns"][at]["type"],
        db.execute(f"select c{at:d}, count(*), min(n) from sheet{sheet:d} group by c{at:d}"),
        comma=info["comma"],
    )


def days(path: Path, sheet: int, at: int) -> tuple[str, str] | None:
    """The first and the last day in a column of dates."""
    with closing(index.open_readonly(path)) as db:
        found = _column(db, sheet, index.read_meta(path)[sheet], at).get("date") or {}
    first, last = found.get("min"), found.get("max")
    return (first[:10], last[:10]) if first and last else None


def profile(
    database: Database,
    principal: Principal,
    cache: PreviewCache,
    build,
    dataset: Row,
    seconds: float = 0,
) -> dict:
    """The stored profile, or how far the work on it has got after waiting up to `seconds`."""
    stored = _stored(database, principal, dataset)
    if stored is None:
        path, failure = indexed(cache, build, dataset, seconds)  # the index the preview uses
        if path is not None:
            failure = cache.submit(
                f"profile-{dataset['id']}",
                lambda: _store(database, principal, dataset, compute(path)),
                seconds,
            )
        if failure:
            return {"status": "failed", "error_code": failure}
        stored = path and _stored(database, principal, dataset)
    return {"status": "ready", **stored} if stored else {"status": "preparing"}


def have(database: Database, principal: Principal, cache: PreviewCache, build, dataset: Row):
    """The profile, made now if nobody needed it before. None if that takes too long or fails:
    a report and the assistant say less without it, and go on."""
    found = profile(database, principal, cache, build, dataset, WAIT_SECONDS)
    return found if found["status"] == "ready" else None


def prepare(database: Database, principal: Principal, cache: PreviewCache, build, dataset: Row):
    """Makes it while nobody waits, so that it is there when a report or the assistant asks."""
    if cache.goes_on:
        profile(database, principal, cache, build, dataset)


def _stored(database: Database, principal: Principal, dataset: Row) -> dict | None:
    with database.session(principal) as db:
        row = db.one(
            "select profile from public.dataset_profiles where dataset_id = :id"
            " and version = :version and content_sha256 = :sha256",
            id=dataset["id"],
            version=profiling.VERSION,
            sha256=dataset["content_sha256"],
        )
    return row and row["profile"]


def _store(database: Database, principal: Principal, dataset: Row, result: dict) -> None:
    with database.session(principal) as db, db.writer():
        db.all(
            "insert into public.dataset_profiles"
            " (dataset_id, workspace_id, version, content_sha256, profile)"
            " values (:id, :workspace, :version, :sha256, cast(:profile as jsonb))"
            " on conflict (dataset_id) do update set version = excluded.version,"
            " content_sha256 = excluded.content_sha256, profile = excluded.profile,"
            " created_at = now()",
            id=dataset["id"],
            workspace=dataset["workspace_id"],
            version=profiling.VERSION,
            sha256=dataset["content_sha256"],
            profile=json.dumps(result, allow_nan=False),
        )
