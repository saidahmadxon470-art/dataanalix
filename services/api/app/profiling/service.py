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


def compute(path: Path) -> dict:
    """Every sheet of one indexed file. One column is in memory at a time."""
    sheets = []
    with closing(index.open_readonly(path)) as db:
        for number, info in enumerate(index.read_meta(path)):
            table = f"sheet{number:d}"  # positions only: nothing from the file reaches SQL text
            columns = [
                profiling.profile_column(
                    column["name"],
                    column["type"],
                    db.execute(f"select c{i:d}, count(*), min(n) from {table} group by c{i:d}"),
                    comma=info["comma"],
                )
                for i, column in enumerate(info["columns"])
            ]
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


def profile(
    database: Database, principal: Principal, cache: PreviewCache, build, dataset: Row
) -> dict:
    """The stored profile, or how far the work on it has got."""
    stored = _stored(database, principal, dataset)
    if stored is None:
        path, failure = indexed(cache, build, dataset)  # the same index the preview uses
        if path is not None:
            failure = cache.submit(
                f"profile-{dataset['id']}",
                lambda: _store(database, principal, dataset, compute(path)),
            )
        if failure:
            return {"status": "failed", "error_code": failure}
        stored = path and _stored(database, principal, dataset)
    return {"status": "ready", **stored} if stored else {"status": "preparing"}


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
