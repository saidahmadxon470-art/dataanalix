"""Makes, lists, opens, downloads and deletes reports.

A report is made in one request, in this order: the sections are gathered (calculations reused
or made once, each checked by the independent verifier), the findings and the optional AI text
are added, the PDF and Excel files are rendered from that content, stored in the private
`reports` bucket with the user's own token, and only then is the report marked ready. A failure
at any point leaves no report: the row is removed and its files, if any, are queued for removal.
"""

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import quote
from uuid import UUID, uuid4

from dataanalix_engine import analytics
from dataanalix_engine import verification as verifier
from pg8000.exceptions import DatabaseError

from app.ai.service import AIService
from app.analysis import service as analysis
from app.dashboard import choice
from app.db.database import Database, Row, Session
from app.db.listing import Conditions, direction, fetch
from app.errors import NotFound, ReportRejected, ServiceUnavailable, sqlstate
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed
from app.profiling import service as profiling
from app.reports import ai as report_ai
from app.reports import collect, detect, findings, fmt, pdf, reading, xlsx
from app.reports import why as explanation
from app.reports.text import Words
from app.schemas.reports import ReportCreate
from app.services import datasets, projects
from app.uploads.storage import REPORTS, Storage, StorageError
from app.usage.meter import REPORT, Meter
from app.verification import service as verifying

logger = logging.getLogger("dataanalix.reports")

VERSION = "5"
PDF_TYPE = "application/pdf"
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_CONTENT_BYTES = 900_000
MAX_FILE_BYTES = 19 * 1024 * 1024
WAIT_FOR_INDEX = 25.0
# Rendering and checking use memory and a CPU: a few reports at a time are enough for one server.
_slots = threading.BoundedSemaphore(2)
# A report that finds every slot taken waits its turn this long before it is turned away.
QUEUE_SECONDS = 60.0


def set_parallel(count: int) -> None:
    """Sets how many run at once. Called when the application is built, before any request."""
    global _slots
    _slots = threading.BoundedSemaphore(count)


COLUMNS = """
  r.id, r.dataset_id, d.name as dataset_name, d.project_id, p.name as project_name, r.kind,
  r.title, r.language, r.status, r.verification_status, r.ai_state, r.pdf_bytes, r.xlsx_bytes,
  r.created_at
"""
SOURCE = """
  public.reports r
  join public.datasets d on d.id = r.dataset_id
  join public.projects p on p.id = d.project_id
"""
SORTS = {"created": "r.created_at", "title": "r.title"}


# --- reading the file ------------------------------------------------------------------------


@dataclass
class _Source:
    """What a report is made from: one sheet of the file and, for a sales report, its columns."""

    sheets: list[dict]
    number: int
    clear: bool  # whether it is clear that this is the sheet to take
    chosen: dict = field(default_factory=dict)  # the column of each role
    guessed: list[str] = field(default_factory=list)  # roles whose column is only the likeliest
    picked: bool = False  # the user chose columns, for this report or on the desk
    runs: list[Row] = field(default_factory=list)

    @property
    def info(self) -> dict:
        return self.sheets[self.number]


def _sheets(cache: PreviewCache, build, dataset: Row) -> list[dict]:
    """What is known of the file's sheets, waiting briefly while it is read."""
    end = time.monotonic() + WAIT_FOR_INDEX
    while True:
        path, failure = indexed(cache, build, dataset)
        if failure:
            raise ReportRejected("report_nothing_to_show")
        if path is not None:
            break
        if time.monotonic() >= end:
            raise ReportRejected("report_not_ready")
        time.sleep(0.5)
    return index.read_meta(path)


def _source(sheets: list[dict], asked: int | None, dataset: Row) -> _Source:
    """The sheet the user asked for, or else the one of the desk."""
    number, clear = (asked, True) if asked is not None else choice.sheet(dataset, sheets)
    if number >= len(sheets) or not sheets[number]["columns"]:
        raise ReportRejected("report_bad_columns")
    return _Source(sheets, number, clear)


def guess_columns(cache: PreviewCache, build, dataset: Row, sheet: int | None) -> dict:
    """What a sales report would use, shown to the user before they make one."""
    path, failure = indexed(cache, build, dataset)
    if failure:
        raise ReportRejected("report_nothing_to_show")
    if path is None:
        return {"status": "preparing"}
    source = _source(index.read_meta(path), sheet, dataset)
    info = source.info
    found = detect.detect(info)
    given = choice.columns(dataset, source.number, info)
    chosen = {role: given[role] if role in given else found[role] for role in detect.ROLES}
    unsure = [role for role in found["unsure"] if role not in given]
    # Also why a column that seems to hold numbers could not be taken.
    lost = {n["column"] for n in info.get("notes", ()) if n["code"] in ("unclear", "not_number")}
    told = reading.notes(
        source.sheets, source.number, lost | set(chosen.values()) - {None},
        chosen=chosen, guessed=unsure, sheet_sure=source.clear,
    )  # fmt: skip
    return {
        "status": "ready",
        "sheet": source.number,
        "sheets": [
            {"index": i, "name": str(source.sheets[i]["name"])[:80]}
            for i in detect.shown(source.sheets, source.number)
        ],
        "columns": [
            {"index": i, "name": str(c["name"])[:80], "type": c["type"]}
            for i, c in enumerate(info["columns"])
        ],
        "detected": chosen,
        "days": _days(path, source.number, chosen["date"], dataset),
        "amount_is_price": detect.is_price(info, chosen["amount"]),
        "unsure": unsure,
        # The roles in `unsure` are told apart from the other notes.
        "notes": [note for note in told if note["code"] != "chosen"],
    }


def _days(path, sheet: int, date: int | None, dataset: Row) -> dict | None:
    """The first and the last day of the file, for choosing among its months."""
    found = _covered(path, sheet, date, dataset)
    return found and {"first": found.first.isoformat(), "last": found.last.isoformat()}


def _covered(path, sheet: int, date: int | None, dataset: Row) -> profiling.Covered | None:
    if path is None or date is None:
        return None
    sent = dataset.get("created_at")
    return profiling.covered(path, sheet, date, sent and sent.date())


# --- making one ------------------------------------------------------------------------------


def generate(
    *,
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage | None,
    cache: PreviewCache,
    build,
    ai: AIService,
    settings,
    dataset: Row,
    body: ReportCreate,
    meter: Meter | None = None,
) -> Row:
    if storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")
    if not _slots.acquire(timeout=QUEUE_SECONDS):
        raise ReportRejected("report_busy")  # before anything is counted
    try:
        if meter is None:
            return _generate(
                database, principal, token, storage, cache, build, ai, settings, dataset, body
            )
        # Counted once the report exists; released when it could not be made (nothing is kept).
        with meter.charge(
            principal,
            REPORT,
            workspace_id=dataset["workspace_id"],
            metadata={"kind": body.kind, "language": body.language},
        ):
            return _generate(
                database, principal, token, storage, cache, build, ai, settings, dataset, body
            )
    finally:
        _slots.release()


def _load_runs(db: Session, dataset: Row, run_ids: list[UUID]) -> list[Row]:
    found = {
        row["id"]: row
        for row in db.all(
            "select id, operation, parameters, status, result from public.analysis_runs"
            " where dataset_id = :dataset and id = any(cast(:ids as uuid[]))",
            dataset=dataset["id"],
            ids=[str(i) for i in run_ids],
        )  # fmt: skip
    }
    runs = [found.get(run_id) for run_id in dict.fromkeys(run_ids)]
    if any(run is None or run["status"] != "succeeded" or run["result"] is None for run in runs):
        raise ReportRejected("report_bad_runs")  # also for runs of someone else's dataset
    for run in runs:
        if run["operation"] not in collect.view.SUPPORTED:
            raise ReportRejected("report_unsupported_run")
    return runs


def _generate(database, principal, token, storage, cache, build, ai, settings, dataset, body):
    words = Words(body.language)
    sheets = _sheets(cache, build, dataset)
    if body.kind == "sales":
        source = _source(sheets, body.sheet, dataset)
        columns = source.info["columns"]
        found = detect.detect(source.info)
        given = choice.columns(dataset, source.number, source.info)
        if body.columns:
            given |= body.columns.model_dump(exclude_unset=True)
        source.chosen = {
            role: given[role] if role in given else found[role] for role in detect.ROLES
        }
        source.guessed = [role for role in found["unsure"] if role not in given]
        source.picked = bool(given)
        problem = detect.check(columns, source.chosen)
        if problem == "amount" and source.chosen["amount"] is None:
            raise ReportRejected("report_no_amount_column")
        if problem:
            raise ReportRejected("report_bad_columns")
        if body.first and source.chosen["date"] is None:
            raise ReportRejected("report_no_dates")
        names = [str(columns[at]["name"]) for at in source.chosen.values() if at is not None]
    else:
        with database.session(principal) as db:
            runs = _load_runs(db, dataset, body.run_ids or [])
        source = _source(sheets, _sheet_of(runs[0]) if body.sheet is None else body.sheet, dataset)
        source.runs = runs
        names = [c["name"] for run in runs for c in run["result"]["columns"]]
    if not body.allow_sensitive and collect.sensitive_columns(names):
        raise ReportRejected("report_sensitive_column")

    title = body.title or _title(words, dataset, body)
    stem = uuid4().hex
    pdf_path = f"{principal.user_id}/{stem}.pdf"
    xlsx_path = f"{principal.user_id}/{stem}.xlsx"
    with database.session(principal) as db, db.writer():
        row = db.one(
            "insert into public.reports (workspace_id, dataset_id, kind, title, language,"
            " pdf_path, xlsx_path) values (:workspace, :dataset, :kind, :title, :language,"
            " :pdf, :xlsx) returning id, created_at",
            workspace=dataset["workspace_id"], dataset=dataset["id"], kind=body.kind,
            title=title, language=body.language, pdf=pdf_path, xlsx=xlsx_path,
        )  # fmt: skip
    report_id = row["id"]
    try:
        content = _content(
            database, principal, cache, build, ai, settings, dataset, body, source, title
        )
        pdf_bytes = pdf.render(content, str(report_id))
        xlsx_bytes = xlsx.render(content, str(report_id))
        stored = json.dumps(content, ensure_ascii=False, default=str)
        if (
            len(stored.encode()) > MAX_CONTENT_BYTES
            or len(pdf_bytes) > MAX_FILE_BYTES
            or len(xlsx_bytes) > MAX_FILE_BYTES
        ):
            raise ReportRejected("report_too_large")
        storage.upload_bytes(token, pdf_path, pdf_bytes, PDF_TYPE, REPORTS)
        storage.upload_bytes(token, xlsx_path, xlsx_bytes, XLSX_TYPE, REPORTS)
        try:
            _mark_ready(database, principal, report_id, content, stored, pdf_bytes, xlsx_bytes)
        except DatabaseError as exc:
            # The database measures the document in its own format, which can be several times
            # the size of the text (numbers especially), and has its own 1 MiB limit.
            if sqlstate(exc) == "23514":
                raise ReportRejected("report_too_large") from exc
            raise
    except StorageError as exc:
        _discard(database, principal, token, storage, report_id, (pdf_path, xlsx_path))
        raise ServiceUnavailable("The report could not be saved.") from exc
    except BaseException:
        _discard(database, principal, token, storage, report_id, (pdf_path, xlsx_path))
        raise
    with database.session(principal) as db:
        return get(db, report_id)


def _title(words: Words, dataset: Row, body: ReportCreate) -> str:
    kind = words(f"kind_{body.kind}")
    if body.first and body.last:
        return f"{kind}, {fmt.span(body.first, body.last, words.language)}"
    return f"{kind}: {dataset['name']}"[:120]


def _mark_ready(database, principal, report_id, content, stored, pdf_bytes, xlsx_bytes):
    with database.session(principal) as db, db.writer():
        db.one(
            "update public.reports set status = 'ready', verification_status = :verification,"
            " ai_state = :ai, content = cast(:content as jsonb), generator_version = :version,"
            " pdf_bytes = :pdf, xlsx_bytes = :xlsx where id = :id returning id",
            id=report_id, verification=content["verification"]["overall"],
            ai={"disabled": "off"}.get(content["ai"]["state"], content["ai"]["state"]),
            content=stored, version=VERSION, pdf=len(pdf_bytes), xlsx=len(xlsx_bytes),
        )  # fmt: skip


def _discard(database, principal, token, storage, report_id, paths) -> None:
    """A report that could not be finished leaves nothing behind, as far as can be helped."""
    try:
        with database.session(principal) as db:
            db.all("delete from public.reports where id = :id", id=report_id)
        for path in paths:
            storage.remove(token, path, REPORTS)  # the queue keeps them if this fails
    except Exception as exc:
        logger.error("Could not clean up a failed report: %s", type(exc).__name__)


def _sheet_of(run: Row) -> int:
    return (run["parameters"] or {}).get("sheet", 0)


def _content(
    database, principal, cache, build, ai, settings, dataset, body, source: _Source, title
) -> dict:
    limits = analytics.Limits(
        seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
    )
    collector = collect.Collector(
        database, principal, cache, build, dataset, source.number, limits,
        collect.Budget(settings.report_max_seconds),
    )  # fmt: skip
    limitations: list[str] = ["section_cap", "currency"]
    columns_used: dict[str, str | None] = {}
    info, chosen = source.info, source.chosen
    days = explained = None
    if body.kind == "sales":
        profile = profiling.have(database, principal, cache, build, dataset)
        asked = (body.first, body.last) if body.first and body.last else None
        path, _ = indexed(cache, build, dataset)
        covered = _covered(path, source.number, chosen["date"], dataset)
        sections, days = collect.sales_sections(
            collector, chosen, profile, asked, each=info.get("each"),
            months=covered and covered.monthly and (covered.first, covered.last) or None,
        )  # fmt: skip
        budget = collector.budget
        explained, unexplained = explanation.build(
            cache, build, dataset, source.number, chosen,
            (body.first, body.last), days, limits, budget,
        )  # fmt: skip
        if unexplained:
            limitations.append("why_left_out")
        names = info["columns"]
        columns_used = {
            role: (str(names[at]["name"])[:80] if at is not None else None)
            for role, at in chosen.items()
        }
        if not source.picked and not body.confirmed:
            limitations.append("columns_guessed")
        if detect.is_price(info, chosen["amount"]):
            limitations.append("amount_is_price")
        if chosen["date"] is None:
            limitations.append("no_date")
        if any(w["code"] == collect.EDGES for s in sections for w in s.get("warnings", [])):
            limitations.append("cut_edge")
        if any(s["id"] == "quality" and s.get("reason") == "profile_missing" for s in sections):
            limitations.append("no_profile")
    else:
        sections = [
            collector.existing(f"run{i}", run) for i, run in enumerate(source.runs, start=1)
        ]
    if not any(s["state"] == "ok" for s in sections):
        raise ReportRejected("report_no_rows" if body.first else "report_nothing_to_show")
    told = _how_read(source, sections, body.confirmed)

    statuses = [s["verification"]["status"] for s in sections if "verification" in s]
    counts = {
        status: statuses.count(status)
        for status in ("verified", "partially_verified", "unverified", "failed")
    } | {"errors": sum(s["state"] in ("error", "skipped") for s in sections)}
    found = findings.build(sections) if body.kind == "sales" else []
    state, text = _ai_text(ai, principal, settings, dataset, body, sections, found)
    if state == "written":
        limitations.append("ai_numbers")
    return {
        "version": 1,
        "kind": body.kind,
        "language": body.language,
        "title": title,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "days": days
        and {
            "first": days[0].isoformat(),
            "last": days[1].isoformat(),
            "whole": body.first is None,
        },  # fmt: skip
        "dataset": {
            "id": str(dataset["id"]),
            "name": str(dataset["name"])[:120],
            "filename": dataset.get("original_filename"),
            "format": dataset["source_format"],
            "version": "cleaned" if dataset.get("parent_id") else "original",
            "sheet": source.number,
            "sheet_name": str(info.get("name") or "")[:60] or None,
            "rows": info.get("rows"),
            "columns": len(index.own_columns(info)),
            "sha256": dataset["content_sha256"],
        },
        "columns_used": columns_used,
        "reading": told,
        "reading_confirmed": body.confirmed,
        "verification": {
            "overall": verifying.overall(statuses),
            "counts": counts,
            "reading": reading.only_guessed(sections),
        },
        "verifier": {"version": verifier.VERSION, "engine": analysis.VERSION},
        "calculation": {"calculated": collector.calculated, "reused": collector.reused},
        "sections": sections,
        "findings": found,
        "why": explained,
        "ai": {"state": state, **(text or {}), "model": ai.provider.model if text else None},
        "limitations": limitations,
    }


def _how_read(source: _Source, sections: list[dict], confirmed: bool) -> list[dict]:
    """What to say about the reading of the file. Lowers the status of the sections that rest on
    a guess, unless the user looked at it and said that it is right."""
    if not source.runs:
        used = {at for at in source.chosen.values() if at is not None}
        parts = [(source.info, sections, reading.notes(
            source.sheets, source.number, used, chosen=source.chosen, guessed=source.guessed,
            sheet_sure=source.clear,
        ))]  # fmt: skip
    else:
        parts = []
        for number in sorted({_sheet_of(run) for run in source.runs}):
            own = [
                section
                for run, section in zip(source.runs, sections, strict=True)
                if _sheet_of(run) == number
            ]
            used = {at for section in own for at in section.get("positions", ())}
            if number < len(source.sheets):
                notes = reading.notes(source.sheets, number, used)
                parts.append((source.sheets[number], own, notes))
    if not confirmed:
        for info, own, notes in parts:
            reading.mark(own, notes, info)
    return [note for _, _, notes in parts for note in notes]


def _ai_text(ai, principal, settings, dataset, body, sections, found) -> tuple[str, dict | None]:
    if not body.include_ai:
        return "off", None
    if not settings.ai_explain_results:  # results are not allowed to leave the server
        return "disabled", None
    return report_ai.write(
        ai, principal, dataset["workspace_id"], language=body.language, kind=body.kind,
        dataset_name=dataset["name"], sections=sections, findings=found,
    )  # fmt: skip


# --- history ---------------------------------------------------------------------------------


def search(
    db: Session,
    *,
    limit: int,
    offset: int,
    q: str | None = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
    kind: str | None = None,
    sort: str = "created",
    descending: bool = True,
) -> tuple[list[Row], int]:
    if dataset_id is not None:
        datasets.get(db, dataset_id)
    if project_id is not None:
        projects.get(db, project_id)
    conditions = Conditions()  # row level security keeps this to the caller's reports
    conditions.add_if(dataset_id, "r.dataset_id = :dataset", "dataset")
    conditions.add_if(project_id, "d.project_id = :project", "project")
    conditions.add_if(kind, "r.kind = :kind", "kind")
    conditions.search(q, "r.title", "d.name", "p.name")
    return fetch(
        db, columns=COLUMNS, source=SOURCE, conditions=conditions,
        order=f"{SORTS.get(sort, SORTS['created'])} {direction(descending)}, r.id",
        limit=limit, offset=offset,
    )  # fmt: skip


def get(db: Session, report_id: UUID) -> Row:
    row = db.one(
        f"select {COLUMNS}, r.content, r.generator_version from {SOURCE} where r.id = :id",
        id=report_id,
    )
    if row is None:
        raise NotFound()  # also for anyone else's: row level security hides it
    return row


def outline(content: dict | None, language: str) -> dict | None:
    """What a page shows of a stored report, worded in the report's language.

    Only wording is added here; every number and status is the stored one.
    """
    if not content:
        return None
    words = Words(language)
    sections = []
    for section in content.get("sections", []):
        reason = section.get("reason")
        told = words.reason(reason) if reason else None
        sections.append(
            {
                "id": section["id"],
                "title": words.title(section),
                "state": section["state"],
                "status": section["verification"]["status"] if "verification" in section else None,
                "note": told and told[:1].upper() + told[1:],
                "rows_used": section.get("rows_used"),
                "reused": bool(section.get("reused")),
                "before": fmt.days(section["view"], language, "")
                if section["id"] == "before" and section["state"] == "ok"
                else None,
            }
        )
    told = [
        {"text": findings.text(f, words), "status": f["status"], "section": f["section"]}
        for f in content.get("findings", [])
    ]
    return {
        "days": fmt.days(content.get("days"), language, words("whole_file")),
        "figures": findings.figures(content["sections"], words)
        if content.get("kind") == "sales"
        else [],
        "findings": told[: findings.KEY],
        "more_findings": told[findings.KEY :],
        "sections": sections,
        "limitations": [
            words(f"l_{code}", rows=pdf.PDF_ROWS) if code == "section_cap" else words(f"l_{code}")
            for code in content.get("limitations", [])
        ],
        "columns_used": content.get("columns_used"),
        "reading": [
            {"text": text, "check": doubtful} for text, doubtful in words.how_read(content)
        ],
        # Every number was confirmed; what is not certain is only how the file was read.
        "reading_guessed": bool(content["verification"].get("reading")),
        "ai": content.get("ai"),
        "why": explanation.told(content.get("why"), words),
    }


def delete(db: Session, report_id: UUID) -> None:
    get(db, report_id)
    db.all("delete from public.reports where id = :id", id=report_id)


def open_file(db: Session, storage: Storage | None, token: str, report_id: UUID, form: str):
    """The stored file in pieces, with the name to offer it under."""
    row = db.one(
        "select r.title, r.language, r.status, r.pdf_path, r.xlsx_path, r.created_at"
        " from public.reports r where r.id = :id",
        id=report_id,
    )
    if row is None:
        raise NotFound()
    path = row["pdf_path"] if form == "pdf" else row["xlsx_path"]
    if row["status"] != "ready" or not path:
        raise ReportRejected("report_not_available")
    if storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")
    try:
        chunks = storage.download(token, path, REPORTS)
    except StorageError as exc:
        raise ServiceUnavailable("The report file could not be read.") from exc
    stem = "".join(c if c.isalnum() or c in "-_ ." else "_" for c in row["title"])[:80].strip()
    name = quote(f"{stem or 'report'} {row['created_at']:%Y-%m-%d}.{form}", safe="")
    return chunks, (PDF_TYPE if form == "pdf" else XLSX_TYPE), name
