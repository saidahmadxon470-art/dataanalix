"""Runs an analysis of the caller's own dataset and records it. The data is only ever read."""

import json
import logging
import threading
import time
import traceback

from dataanalix_engine import analytics

from app.analysis.sheet import open_sheet
from app.db.database import Database, Row
from app.errors import AnalysisRejected
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed

logger = logging.getLogger("dataanalix.api")

# A result belongs to the rules that calculated it and to those that the file was read by: with
# other ones the same sheet may hold other numbers, and an old result is not used again.
VERSION = f"{analytics.VERSION}.{index.VERSION}"

# Each run may use hundreds of megabytes: a few at a time are enough for one server.
_slots = threading.BoundedSemaphore(2)
# A question that finds every slot taken waits its turn this long before it is turned away.
QUEUE_SECONDS = 25.0


def set_parallel(count: int) -> None:
    """Sets how many run at once. Called when the application is built, before any request."""
    global _slots
    _slots = threading.BoundedSemaphore(count)


def run(
    database: Database,
    principal: Principal,
    cache: PreviewCache,
    build,
    dataset: Row,
    *,
    operation: str,
    parameters: dict,
    filters: list[dict],
    sheet: int,
    limits: analytics.Limits,
) -> dict:
    answer = {
        "operation": operation,
        "operation_version": VERSION,
        "parameters": parameters,
        "filters": filters,
        "source": {
            "dataset_id": dataset["id"],
            "parent_id": dataset["parent_id"],  # set when this is a cleaned version
            "content_sha256": dataset["content_sha256"],
            "sheet": sheet,
        },
    }
    path, failure = indexed(cache, build, dataset)
    if failure:
        return answer | {"status": "failed", "error_code": failure}
    if path is None:
        return answer | {"status": "preparing"}
    answer |= execute(
        path, sheet, operation, parameters, filters, limits, dataset=dataset, wait=QUEUE_SECONDS
    )  # fmt: skip
    answer["run_id"] = _record(database, principal, dataset, answer)
    return answer


def execute(
    path, sheet, operation, parameters, filters, limits, *, dataset: Row | None = None,
    source=None, wait: float = 0,
) -> dict:  # fmt: skip
    """One guarded run: a free slot, a structured outcome and no data in the log. `source` is the
    sheet when it is open already; `wait` is how long a free slot is waited for."""
    if not (_slots.acquire(timeout=wait) if wait > 0 else _slots.acquire(blocking=False)):
        raise AnalysisRejected("analysis_busy")
    started = time.perf_counter()
    try:
        if source is None:
            result = _execute(path, sheet, dataset, operation, parameters, filters, limits)
        else:
            result = analytics.run(source, operation, parameters, filters, limits)
    except analytics.AnalyticsError as exc:
        outcome = {"status": "failed", "error_code": exc.code, "error_column": exc.column}
    except Exception as exc:
        # The exception text may quote cell values, so only its type and place are logged.
        logger.error(
            "Analysis %s failed: %s\n%s",
            operation,
            type(exc).__name__,
            "".join(traceback.format_tb(exc.__traceback__)),
        )
        outcome = {"status": "failed", "error_code": "analysis_failed"}
    else:
        outcome = {
            key: result[key]
            for key in ("status", "engine", "columns", "rows_total", "rows_used", "data")
        } | {"warnings": result["warnings"]}
    finally:
        _slots.release()
    outcome["duration_ms"] = round((time.perf_counter() - started) * 1000)
    return outcome


def _execute(path, sheet, dataset, operation, parameters, filters, limits) -> dict:
    source = open_sheet(path, sheet, dataset)
    if source is None:
        raise analytics.AnalyticsError("analysis_bad_parameter")
    return analytics.run(source, operation, parameters, filters, limits)


def _record(database: Database, principal: Principal, dataset: Row, answer: dict):
    """The history entry. Losing it must not hide a result that was already worked out."""
    stored = None
    if answer["status"] == "succeeded":
        data = answer["data"]
        if answer["operation"] == "rows":  # history keeps what was asked, not copies of rows
            data = {"columns": data["columns"], "matched": data["matched"]}
        stored = {
            key: answer[key]
            for key in ("source", "engine", "columns", "rows_total", "rows_used", "duration_ms")
        } | {"data": data, "warnings": answer["warnings"]}
    parameters = answer["parameters"] | {
        "filters": answer["filters"],
        "sheet": answer["source"]["sheet"],
    }
    try:
        with database.session(principal) as db, db.writer():
            run = db.one(
                "insert into public.analysis_runs (workspace_id, dataset_id, operation,"
                " operation_version, parameters, status, result, warnings, error_message,"
                " started_at, finished_at) values (:workspace, :dataset, :operation, :version,"
                " cast(:parameters as jsonb), :status, cast(:result as jsonb),"
                " cast(:warnings as jsonb), :error,"
                " now() - make_interval(secs => :seconds), now()) returning id",
                workspace=dataset["workspace_id"],
                dataset=dataset["id"],
                operation=answer["operation"],
                version=answer["operation_version"],
                parameters=json.dumps(parameters),
                status=answer["status"],
                result=None if stored is None else json.dumps(stored, default=str),
                warnings=json.dumps(sorted({w["code"] for w in answer.get("warnings", [])})),
                error=answer.get("error_code"),
                seconds=answer["duration_ms"] / 1000,
            )
        return run["id"]
    except Exception as exc:
        logger.error("Could not record an analysis run: %s", type(exc).__name__)
        return None
