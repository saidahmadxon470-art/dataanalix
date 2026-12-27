"""Checks a stored analysis result again, independently, and records the outcome.

What is checked is the run as it was stored in the history (not the in-memory answer): the
lineage (the run belongs to this dataset, and the dataset is the file the run was made from; the
step of the plan asked for exactly what the run holds), then every number again from the file
with the engine's independent verifier. The AI model has no part in this: it never sees or sets
a verification status.

Nothing here changes a dataset, a run or an earlier verification. A verification that cannot be
carried out (too large, busy, timed out, a verifier error) is `unverified`, never `verified`.
"""

import hashlib
import json
import logging
import threading
import time
from collections.abc import Callable

from dataanalix_engine import verification

from app.analysis.service import VERSION
from app.analysis.sheet import open_sheet
from app.analysis.source import IndexSource
from app.config import get_settings
from app.db.database import Database, Row, Session
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed

logger = logging.getLogger("dataanalix.verification")

# Each verification reads the table again: a few at a time are enough for one server.
_slots = threading.BoundedSemaphore(2)


def set_parallel(count: int) -> None:
    """Sets how many run at once. Called when the application is built, before any request."""
    global _slots
    _slots = threading.BoundedSemaphore(count)


MAX_CHECKS_BYTES = 60_000  # the table accepts 64 KB


def limits(seconds: float) -> verification.Limits:
    return verification.Limits(max_cells=get_settings().verification_max_cells, seconds=seconds)


def result_hash(result) -> str:
    """The same stored result always hashes the same; any changed number changes it."""
    text = json.dumps(result, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def _check(name: str, ok: bool, code: str) -> dict:
    return {
        "name": name, "kind": "lineage", "outcome": "passed" if ok else "failed",
        "code": None if ok else code, "compared": 1, "mismatches": [], "more": 0,
    }  # fmt: skip


def _lineage(run: Row, dataset: Row, sheet: int, requested: dict | None) -> list[dict]:
    result = run["result"] if isinstance(run["result"], dict) else {}
    source = result.get("source") or {}
    parameters = dict(run["parameters"] or {})
    checks = [
        _check("run_succeeded", run["status"] == "succeeded" and bool(result), "run_not_succeeded"),
        _check("run_belongs_to_dataset", run["dataset_id"] == dataset["id"], "run_wrong_dataset"),
        _check(
            "dataset_unchanged",
            str(source.get("dataset_id")) == str(dataset["id"])
            and source.get("content_sha256") == dataset["content_sha256"],
            "dataset_changed",
        ),
        _check("sheet", parameters.get("sheet") == sheet == source.get("sheet"), "sheet_mismatch"),
    ]
    if requested is not None:
        stored = {k: v for k, v in parameters.items() if k not in ("filters", "sheet")}
        same = (
            run["operation"] == requested.get("operation")
            and stored == requested.get("parameters")
            and (parameters.get("filters") or []) == (requested.get("filters") or [])
        )
        checks.append(_check("plan_matches_run", same, "plan_run_mismatch"))
    return checks


def _unavailable(code: str, started: float, dataset: Row, rhash: str | None = None) -> dict:
    check = {
        "name": "recompute", "kind": "recompute", "outcome": "skipped", "code": code,
        "compared": 0, "mismatches": [], "more": 0,
    }  # fmt: skip
    return _finish(verification.build_report([check], started), dataset, rhash)


def _finish(report: dict, dataset: Row, rhash: str | None) -> dict:
    report = report | {
        "engine_version": VERSION,
        "dataset_sha256": dataset["content_sha256"],
        "result_sha256": rhash,
    }
    if len(json.dumps(report["checks"], default=str)) > MAX_CHECKS_BYTES:
        report["checks"] = report["checks"][:8]  # a pile of mismatches is not worth more space
    return report


def _guarded(job: Callable[[], dict], started: float, dataset: Row, rhash) -> dict:
    """One bounded run: a free slot, and a failure of the verifier is `unverified`."""
    if not _slots.acquire(blocking=False):
        return _unavailable("busy", started, dataset, rhash)
    try:
        return job()
    except Exception as exc:  # the verifier must never take an answer down with it
        # Only the type is logged: the text may quote cell values.
        logger.error("Verification failed: %s", type(exc).__name__)
        return _unavailable("verification_error", started, dataset, rhash)
    finally:
        _slots.release()


def _own_rows(path, sheet: int) -> IndexSource | None:
    """The sheet with nothing but the columns of the file, which make its rows alike or not."""
    sheets = index.read_meta(path)
    if sheet >= len(sheets) or not sheets[sheet]["columns"]:
        return None
    return IndexSource(path, sheet, sheets[sheet])


def verify_run(
    database: Database,
    principal: Principal,
    cache: PreviewCache,
    build,
    dataset: Row,
    run_id,
    *,
    seconds: float,
    requested: dict | None = None,
) -> dict:
    """Verifies one stored run of this dataset. `requested` is the plan step that asked for it."""
    started = time.perf_counter()
    with database.session(principal) as db:
        run = db.one(
            "select id, dataset_id, operation, parameters, status, result"
            " from public.analysis_runs where id = :id",
            id=run_id,
        )
    if run is None:
        return _unavailable("run_not_found", started, dataset)
    rhash = result_hash(run["result"])
    sheet = (run["parameters"] or {}).get("sheet", 0)
    lineage = _lineage(run, dataset, sheet, requested)
    if any(c["outcome"] == "failed" for c in lineage):
        return _finish(verification.build_report(lineage, started), dataset, rhash)
    path, failure = indexed(cache, build, dataset)
    if failure or path is None:
        return _unavailable("file_not_ready", started, dataset, rhash)

    def job() -> dict:
        source = open_sheet(path, sheet, dataset)
        if source is None:
            return _unavailable("sheet_unreadable", started, dataset, rhash)
        parameters = {k: v for k, v in run["parameters"].items() if k not in ("filters", "sheet")}
        found = verification.verify(
            source, run["operation"], parameters, run["parameters"].get("filters") or [],
            run["result"], limits(seconds),
        )  # fmt: skip
        merged = verification.build_report(lineage + found["checks"], started)
        return _finish(merged, dataset, rhash)

    return _guarded(job, started, dataset, rhash)


def verify_profile_step(
    cache: PreviewCache, build, dataset: Row, sheet: int, shown: dict, *, seconds: float
) -> dict:
    """Duplicate rows come from the dataset profile, not from a run: calculated again here."""
    started = time.perf_counter()
    path, failure = indexed(cache, build, dataset)
    if failure or path is None:
        return _unavailable("file_not_ready", started, dataset)

    def job() -> dict:
        source = _own_rows(path, sheet)
        if source is None:
            return _unavailable("sheet_unreadable", started, dataset)
        return _finish(verification.verify_profile(source, shown, limits(seconds)), dataset, None)

    return _guarded(job, started, dataset, None)


def check_result(
    source, operation: str, parameters: dict, filters: list, result: dict, *, seconds: float,
    wait: float,
) -> str:  # fmt: skip
    """The status of a result that is shown and not kept. Whatever goes wrong is `unverified`."""
    if not _slots.acquire(timeout=wait):
        return "unverified"
    try:
        return verification.verify(source, operation, parameters, filters, result, limits(seconds))[
            "status"
        ]
    except Exception as exc:
        logger.error("Verification failed: %s", type(exc).__name__)
        return "unverified"
    finally:
        _slots.release()


def not_recorded(dataset: Row) -> dict:
    """The run could not be saved to the history, so the number cannot be traced."""
    return _unavailable("run_not_recorded", time.perf_counter(), dataset)


def store(
    db: Session, dataset: Row, report: dict, *, run_id, message_id, plan_step, operation, subject
) -> Row:
    """Appends a verification record (writer role). Records are never changed afterwards."""
    return db.one(
        "insert into public.result_verifications (workspace_id, dataset_id, subject, run_id,"
        " message_id, plan_step, operation, status, reason, verifier_version, engine_version,"
        " dataset_sha256, result_sha256, checks, duration_ms) values (:workspace, :dataset,"
        " :subject, :run, :message, :step, :operation, :status, :reason, :verifier, :engine,"
        " :dataset_sha, :result_sha, cast(:checks as jsonb), :duration)"
        " returning id, status, reason, created_at",
        workspace=dataset["workspace_id"], dataset=dataset["id"], subject=subject, run=run_id,
        message=message_id, step=plan_step, operation=operation, status=report["status"],
        reason=(report["reason"] or "")[:100] or None, verifier=report["version"],
        engine=report["engine_version"], dataset_sha=report["dataset_sha256"],
        result_sha=report["result_sha256"], checks=json.dumps(report["checks"], default=str),
        duration=report["duration_ms"],
    )  # fmt: skip


COLUMNS = (
    "id, run_id, message_id, plan_step, subject, operation, status, reason, verifier_version,"
    " engine_version, dataset_sha256, result_sha256, checks, duration_ms, created_at"
)


def latest(db: Session, *, run_ids: list, message_ids: list) -> dict[str, Row]:
    """The newest record per run (or per message and plan step for a profile step)."""
    found: dict[str, Row] = {}
    rows = db.all(
        f"select {COLUMNS} from public.result_verifications"
        " where run_id = any(cast(:runs as uuid[])) or message_id = any(cast(:messages as uuid[]))"
        " order by created_at, id",
        runs=[str(r) for r in run_ids] or None,
        messages=[str(m) for m in message_ids] or None,
    )
    for row in rows:  # oldest first, so the newest overwrites
        key = str(row["run_id"]) if row["run_id"] else f"{row['message_id']}:{row['plan_step']}"
        found[key] = row
    return found


def get(db: Session, verification_id) -> Row:
    return db.one(
        f"select {COLUMNS} from public.result_verifications where id = :id", id=verification_id
    )


def history(db: Session, run_id) -> list[Row]:
    return db.all(
        f"select {COLUMNS} from public.result_verifications where run_id = :id"
        " order by created_at desc, id desc limit 20",
        id=run_id,
    )


def integrity(db: Session, run_id, recorded: str | None) -> bool | None:
    """Is the stored result still the one that was verified? None when it cannot be told."""
    run = db.one("select result from public.analysis_runs where id = :id", id=run_id)
    if run is None or recorded is None:
        return None
    return result_hash(run["result"]) == recorded


def overall(statuses: list[str]) -> str | None:
    """One status for an answer. A failure anywhere wins; nothing is better than its parts."""
    if not statuses:
        return None
    if "failed" in statuses:
        return "failed"
    if all(s == "verified" for s in statuses):
        return "verified"
    if all(s == "unverified" for s in statuses):
        return "unverified"
    return "partially_verified"
