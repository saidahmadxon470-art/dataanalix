"""Previews cleaning and saves its result as a new dataset. The source is never written to."""

import hashlib
import json
import logging
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dataanalix_engine import cleaning

from app.cleaning import engine
from app.db import crud
from app.db.database import Database, Row
from app.errors import AppError, CleanRejected
from app.models import Principal
from app.preview.cache import PreviewCache
from app.preview.service import file_id
from app.uploads import service as uploads
from app.uploads.storage import Storage

logger = logging.getLogger("dataanalix.api")

OPERATION = "clean"
# Each run copies and rewrites an index: a few at a time are enough for one server.
_slots = threading.BoundedSemaphore(2)


def token(dataset: Row, sheet: int, steps: list[dict]) -> str:
    """Ties a confirmation to the file and steps that were previewed."""
    seen = [cleaning.VERSION, str(dataset["id"]), dataset["content_sha256"], sheet, steps]
    return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()


def indexed(cache: PreviewCache, build, dataset: Row) -> tuple[Path | None, str | None]:
    """The preview index if ready; otherwise starts it and says why it failed, if it did."""
    path = cache.path(file_id(dataset["storage_path"]), dataset["content_sha256"])
    if cache.get(path) is not None:
        return path, None
    return None, cache.request(path, build)


@contextmanager
def _working() -> Iterator[Path]:
    if not _slots.acquire(blocking=False):
        raise CleanRejected("clean_busy")
    try:
        with tempfile.TemporaryDirectory(prefix="dataanalix-clean-") as folder:
            yield Path(folder)
    finally:
        _slots.release()


def preview(cache: PreviewCache, build, dataset: Row, sheet: int, steps: list[dict]) -> dict:
    path, failure = indexed(cache, build, dataset)
    if failure:
        return {"status": "failed", "error_code": failure}
    if path is None:
        return {"status": "preparing"}
    try:
        with _working() as folder:
            summary = engine.clean(path, sheet, steps, folder)
    except CleanRejected as exc:
        if exc.code == "clean_busy":
            raise
        return {"status": "failed", "error_code": exc.code, "failed_step": exc.step}
    return {"status": "ready", "token": token(dataset, sheet, steps), "summary": summary}


def apply(
    database: Database,
    principal: Principal,
    access_token: str,
    storage: Storage,
    cache: PreviewCache,
    build,
    dataset: Row,
    *,
    sheet: int,
    steps: list[dict],
    confirmed: str,
    name: str,
    max_bytes: int,
    quota_bytes: int,
) -> dict:
    """Saves the cleaned sheet as a new dataset, and records the run whether or not it worked."""
    if confirmed != token(dataset, sheet, steps):
        raise CleanRejected("clean_stale")
    path, _ = indexed(cache, build, dataset)
    if path is None:  # it was dropped since the preview
        raise CleanRejected("clean_stale")

    parameters = {"sheet": sheet, "steps": steps}
    try:
        with _working() as folder:
            output = folder / "cleaned.csv"
            summary = engine.clean(path, sheet, steps, folder, output)
            if not summary["rows_removed"] and not summary["cells_changed"]:
                raise CleanRejected("clean_no_change")
            if not summary["rows_after"]:
                raise CleanRejected("clean_empty_result")
            size = output.stat().st_size
            if size > max_bytes:
                raise CleanRejected("clean_too_large")
            with output.open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            stem = Path(dataset["original_filename"]).stem[:200]
            received = uploads.Received(output, f"{stem}-cleaned.csv", "csv", size, digest)
            created = uploads.store(
                database,
                principal,
                access_token,
                storage,
                dataset["project_id"],
                received,
                quota_bytes,
                name=name,
                parent_id=dataset["id"],
            )
    except Exception as exc:
        code = exc.code if isinstance(exc, AppError) else "internal_error"
        if code not in ("clean_busy", "clean_no_change"):
            _record(database, principal, dataset, parameters, "failed", None, [], code)
        raise

    result = {
        "result_dataset_id": str(created["id"]),
        **{
            key: summary[key]
            for key in ("rows_before", "rows_after", "rows_removed", "rows_changed")
        },
        "cells_changed": summary["cells_changed"],
        "steps": summary["steps"],
    }
    run = _record(
        database, principal, dataset, parameters, "succeeded", result, summary["warnings"], None
    )
    return {"dataset": created, "run": run}


def _record(
    database, principal, dataset, parameters, status, result, warnings, error
) -> Row | None:
    """The history entry. Losing it must not undo or hide what already happened."""
    try:
        with database.session(principal) as db, db.writer():
            return db.one(
                "insert into public.analysis_runs (workspace_id, dataset_id, operation,"
                " operation_version, parameters, status, result, warnings, error_message,"
                " finished_at) values (:workspace, :dataset, :operation, :version,"
                " cast(:parameters as jsonb), :status, cast(:result as jsonb),"
                " cast(:warnings as jsonb), :error, now()) returning *",
                workspace=dataset["workspace_id"],
                dataset=dataset["id"],
                operation=OPERATION,
                version=cleaning.VERSION,
                parameters=json.dumps(parameters),
                status=status,
                result=None if result is None else json.dumps(result),
                warnings=json.dumps(warnings),
                error=error,
            )
    except Exception:
        logger.exception("Could not record a cleaning run")
        return None


def versions(database: Database, principal: Principal, dataset_id) -> list[Row]:
    with database.session(principal) as db:
        crud.get(db, "datasets", dataset_id)  # 404 for anyone else's
        return db.all(
            "select * from public.datasets where parent_id = :id and status = 'ready'"
            " order by created_at desc limit 100",
            id=dataset_id,
        )
