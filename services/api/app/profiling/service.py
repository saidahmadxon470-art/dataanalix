"""Profiles a dataset from its preview index and keeps the result with the dataset.

The numbers come from `dataanalix_engine.profiling`; this module only feeds it and stores what it
says. The original file is never opened here, only the index built from a copy of it.
"""

import datetime as dt
import json
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

from dataanalix_engine import profiling, values
from dataanalix_engine.months import month, one_for_each

from app.db.database import Database, Row
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed

WAIT_SECONDS = 15  # for a file of a million rows; most take less than one
# A profile is of the sheets as the index has them: when either has other rules, it is made again.
VERSION = f"{profiling.VERSION}.{index.VERSION}"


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


class Covered(NamedTuple):
    first: dt.date
    last: dt.date
    monthly: bool  # one date for each month


def covered(path: Path, sheet: int, at: int, sent: dt.date | None = None) -> Covered | None:
    """The first and the last day that a column of dates tells of. In a file kept by months a date
    stands for all of its month, or for what had gone of it when the file was sent."""
    with closing(index.open_readonly(path)) as db:
        cells = db.execute(f"select distinct c{at:d} from sheet{sheet:d}")
        found = [values.date_key(cell) for (cell,) in cells if cell]
    days = [dt.date.fromisoformat(moment[:10]) for moment in found if moment]
    if not days:
        return None
    first, last = min(days), max(days)
    if not one_for_each(days):
        return Covered(first, last, False)
    begun, over = month(last)
    return Covered(month(first)[0], sent if sent and begun <= sent < over else over, True)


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
            version=VERSION,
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
            version=VERSION,
            sha256=dataset["content_sha256"],
            profile=json.dumps(result, allow_nan=False),
        )
