"""Gathers what a report shows: calculations that exist, or are made once, and their checks.

- A question already answered on this exact file (same operation, same settings, same engine
  version) is reused from the history, not calculated again. Its verification is reused too if
  it is still valid (same file, same stored result, same verifier); otherwise it is checked again
  and the new record is stored.
- Every section carries the status the independent verifier recorded. A section that failed
  verification keeps no numbers. Nothing here sets a status by itself.
- No rows of the dataset are read into a report: only the engine's totals and labels.
"""

import datetime as dt
import json
import logging
import re
import time

from dataanalix_engine import analytics
from dataanalix_engine import verification as verifier

from app.analysis import service as analysis
from app.db.database import Database, Row
from app.errors import AnalysisRejected, ReportRejected
from app.models import Principal
from app.preview.cache import PreviewCache
from app.reports import change, view
from app.verification import service as verifying

logger = logging.getLogger("dataanalix.reports")

BUSY_TRIES = 4
BUSY_WAIT = 1.0
# Transient reasons: a record with one of these is not worth reusing.
_TRANSIENT = {"busy", "verification_error", "file_not_ready", "timeout"}
SENSITIVE = re.compile(
    r"e-?mail|phone|telefon|tel\b|passport|pasport|pinfl|jshshir|\bssn\b|card|karta|"
    r"iban|password|parol|address|manzil|телефон|паспорт|карта",
    re.IGNORECASE,
)


class Budget:
    """The time a whole report may take. Past it, the remaining sections are skipped."""

    def __init__(self, seconds: float):
        self._end = time.monotonic() + seconds

    def left(self) -> float:
        return self._end - time.monotonic()

    @property
    def over(self) -> bool:
        return self.left() <= 0


class Collector:
    def __init__(
        self,
        database: Database,
        principal: Principal,
        cache: PreviewCache,
        build,
        dataset: Row,
        sheet: int,
        limits: analytics.Limits,
        budget: Budget,
    ):
        self.database = database
        self.principal = principal
        self.cache = cache
        self.build = build
        self.dataset = dataset
        self.sheet = sheet
        self.limits = limits
        self.budget = budget
        self.calculated = 0
        self.reused = 0

    # --- one section -----------------------------------------------------------------------

    def section(
        self, sid: str, title: str, operation: str, parameters: dict,
        filters: list | None = None, shape=None,
    ) -> dict:  # fmt: skip
        """A section from one engine operation: reused if it exists, calculated if not.
        `shape` picks what to show of the result, if not what is usual for the operation."""
        filters = filters or []
        base = {"id": sid, "title": title, "operation": operation, "run_id": None, "reused": False}
        if self.budget.over:
            return base | {"state": "skipped", "reason": "report_time_limit"}
        try:
            found = self._find_run(operation, parameters, filters)
            reused = found is not None
            if found is None:
                found = self._calculate(operation, parameters, filters)
                if found["status"] != "succeeded":
                    return base | {
                        "state": "error",
                        "reason": found.get("error_code") or "analysis_failed",
                    }
        except AnalysisRejected as exc:
            return base | {"state": "error", "reason": exc.code}
        asked = {"operation": operation, "parameters": parameters, "filters": filters}
        return self._assemble(
            base, operation, found["run_id"], found["result"], asked, reused, shape
        )

    def existing(self, sid: str, run: Row) -> dict:
        """A section from a calculation the user picked from the history of this dataset."""
        operation = run["operation"]
        base = {"id": sid, "title": "s_run", "operation": operation, "run_id": None,
                "reused": True}  # fmt: skip
        if self.budget.over:
            return base | {"state": "skipped", "reason": "report_time_limit"}
        stored = run["parameters"] or {}
        parameters = {k: v for k, v in stored.items() if k not in ("filters", "sheet")}
        asked = {"operation": operation, "parameters": parameters,
                 "filters": stored.get("filters") or []}  # fmt: skip
        return self._assemble(base, operation, run["id"], run["result"], asked, True)

    def _assemble(self, base, operation, run_id, result, asked, reused, shape=None) -> dict:
        status = self._verification(run_id, operation, asked, reused)
        section = base | {
            "run_id": str(run_id) if run_id else None,
            "reused": reused,
            "verification": status,
            "columns": view.used_columns(result["columns"]),
            "positions": [column["index"] for column in result["columns"]],
            "rows_used": result["rows_used"],
            "rows_total": result["rows_total"],
            "warnings": _warnings(result.get("warnings")),
        }
        if status["status"] == "failed":
            return section | {"state": "withheld"}  # the numbers are not carried any further
        if result["rows_used"] == 0:
            return section | {"state": "error", "reason": "no_rows"}
        self.reused += reused
        self.calculated += not reused
        data, columns = result["data"], result["columns"]
        shown = shape(data, columns) if shape else view.normalize(operation, data, columns)
        return section | {"state": "ok", "view": shown}

    def quality(self, sid: str, title: str, profile: dict | None) -> dict:
        """Duplicate rows from the stored profile, checked like an analyst answer's are."""
        base = {"id": sid, "title": title, "operation": "profile", "run_id": None, "reused": True}
        if profile is None or self.sheet >= len(profile["sheets"]):
            return base | {"state": "skipped", "reason": "profile_missing"}
        if self.budget.over:
            return base | {"state": "skipped", "reason": "report_time_limit"}
        shown = profile["sheets"][self.sheet]
        data = {
            "duplicate_rows": shown["duplicate_rows"],
            "duplicate_percent": shown["duplicate_percent"],
            "rows": shown["rows"],
        }
        report = verifying.verify_profile_step(
            self.cache, self.build, self.dataset, self.sheet, data,
            seconds=self.limits.seconds,
        )  # fmt: skip
        stored = self._store(report, None, "profile", "profile")
        status = {"status": report["status"], "reason": report.get("reason"), "id": stored}
        section = base | {
            "verification": status,
            "columns": [],
            "rows_used": data["rows"],
            "rows_total": data["rows"],
            "warnings": [],
        }
        if status["status"] == "failed":
            return section | {"state": "withheld"}
        found = view.normalize("profile", data, [])
        return section | {
            "state": "ok",
            "view": found | {"has_key": shown.get("key_column") is not None},
        }

    # --- finding and making a run ---------------------------------------------------------

    def _parameters(self, parameters: dict, filters: list) -> dict:
        return parameters | {"filters": filters, "sheet": self.sheet}

    def _find_run(self, operation: str, parameters: dict, filters: list) -> dict | None:
        stored = json.dumps(self._parameters(parameters, filters), sort_keys=True)
        with self.database.session(self.principal) as db:
            run = db.one(
                "select id, result from public.analysis_runs where dataset_id = :dataset"
                " and operation = :operation and operation_version = :version"
                " and status = 'succeeded' and result is not null"
                " and parameters = cast(:parameters as jsonb) order by created_at desc limit 1",
                dataset=self.dataset["id"], operation=operation, version=analysis.VERSION,
                parameters=stored,
            )  # fmt: skip
        if run is None:
            return None
        return {"status": "succeeded", "run_id": run["id"], "result": run["result"]}

    def _calculate(self, operation: str, parameters: dict, filters: list) -> dict:
        for attempt in range(BUSY_TRIES):
            try:
                done = analysis.run(
                    self.database, self.principal, self.cache, self.build, self.dataset,
                    operation=operation, parameters=parameters, filters=filters,
                    sheet=self.sheet, limits=self.limits,
                )  # fmt: skip
            except AnalysisRejected as exc:
                if exc.code != "analysis_busy" or attempt == BUSY_TRIES - 1:
                    raise
                time.sleep(BUSY_WAIT)
                continue
            if done["status"] == "preparing":
                raise AnalysisRejected("analysis_busy")
            if done["status"] != "succeeded":
                return done
            return {
                "status": "succeeded",
                "run_id": done.get("run_id"),
                "result": {
                    key: done[key]
                    for key in ("columns", "rows_total", "rows_used", "data", "warnings")
                },
            }
        raise AnalysisRejected("analysis_busy")

    # --- verification ---------------------------------------------------------------------

    def _verification(self, run_id, operation: str, asked: dict, reused: bool) -> dict:
        if run_id is None:  # not in the history: the number cannot be traced
            report = verifying.not_recorded(self.dataset)
            return {"status": report["status"], "reason": report.get("reason"), "id": None}
        if reused:
            kept = self._valid_record(run_id)
            if kept is not None:
                return {"status": kept["status"], "reason": kept["reason"], "id": str(kept["id"])}
        report = verifying.verify_run(
            self.database, self.principal, self.cache, self.build, self.dataset, run_id,
            seconds=self.limits.seconds, requested=asked,
        )  # fmt: skip
        stored = self._store(report, run_id, operation, "run")
        return {"status": report["status"], "reason": report.get("reason"), "id": stored}

    def _valid_record(self, run_id) -> Row | None:
        """The newest check of this run, if it still vouches for it. Never a guess."""
        with self.database.session(self.principal) as db:
            found = verifying.latest(db, run_ids=[run_id], message_ids=[]).get(str(run_id))
            if found is None:
                return None
            ok = (
                found["verifier_version"] == verifier.VERSION
                and found["engine_version"] == analysis.VERSION
                and found["dataset_sha256"] == self.dataset["content_sha256"]
                and verifying.integrity(db, run_id, found["result_sha256"]) is True
                and (found["status"] != "unverified" or found["reason"] not in _TRANSIENT)
            )
        return found if ok else None

    def _store(self, report: dict, run_id, operation: str, subject: str) -> str | None:
        """The check is recorded; failing to record it must not hide a result already worked out."""
        try:
            with self.database.session(self.principal) as db, db.writer():
                row = verifying.store(
                    db, self.dataset, report, run_id=run_id, message_id=None, plan_step=None,
                    operation=operation, subject=subject,
                )  # fmt: skip
            return str(row["id"])
        except Exception as exc:
            logger.error("Could not record a verification: %s", type(exc).__name__)
            return None


def _warnings(found) -> list[dict]:
    """The engine's notes, once each, without cell text."""
    seen: dict[str, dict] = {}
    for warning in found or []:
        seen.setdefault(warning["code"], {"code": warning["code"], "count": warning.get("count")})
    return list(seen.values())


# --- the plan of a sales report ----------------------------------------------------------------


def sales_period(first: str | None, last: str | None) -> str:
    """A period that gives a readable chart: days for a month or so, weeks, then months."""
    start, end = _date(first), _date(last)
    if start is None or end is None:
        return "month"
    days = (end - start).days + 1
    if days <= 45:
        return "day"
    if days <= 180:
        return "week"
    return "quarter" if days > 365 * 6 else "month"


def _date(moment) -> dt.date | None:
    try:
        return dt.datetime.fromisoformat(str(moment)).date()
    except ValueError:
        return None


Days = tuple[dt.date, dt.date]
# The order they are read in: what changes from day to day first, the tables for checking last.
READ = (
    "trend", "before", "products", "categories", "locations", "daily", "overview", "quantity",
    "quality",
)  # fmt: skip


def covered(asked: Days | None, file: Days | None) -> Days | None:
    """The days a report is about: those asked for, as far as the file has them."""
    if asked is None or file is None:
        return asked or file
    first, last = max(asked[0], file[0]), min(asked[1], file[1])
    if first > last:
        raise ReportRejected("report_no_rows")
    return asked if _length(asked) - _length((first, last)) <= _closed(asked) else (first, last)


def time_before(days: Days, file: Days | None) -> Days | None:
    """What to compare the days with: the month before a whole month, or else as many days before.
    None if the file does not have all of them: a part of a month is always less than a month."""
    first, last = days
    before = first - dt.timedelta(days=1)
    if first.day == 1 and (last + dt.timedelta(days=1)).day == 1 and _length(days) <= 31:
        found = before.replace(day=1), before
    else:
        found = first - dt.timedelta(days=_length(days)), before
    if file is None or (file[0] - found[0]).days > _closed(found):
        return None
    return found


def _length(days: Days) -> int:
    return (days[1] - days[0]).days + 1


def _closed(days: Days) -> int:
    """How many days at the edges may have no sales without the file lacking them: a month that
    begins on a day off is still that month."""
    return _length(days) // 15


# What the engine says of any weeks or months: "the first and the last may not be complete".
EDGES = "edge_periods_may_be_partial"


def sales_sections(
    collector: Collector, columns: dict, profile: dict | None, asked: Days | None = None,
    months: Days | None = None, each: str | None = None,
) -> tuple[list[dict], Days | None]:  # fmt: skip
    """The fixed set of questions a small shop wants answered, from the columns found, and the
    days they are about. With `asked`, only the sales of those days are looked at. `months` are
    the days of a file that has one date for each month, and `each` is what a row is where days
    stood side by side: one good's day, and not a sale."""
    amount, date = columns["amount"], columns.get("date")
    total = {"fn": "sum", "column": amount}
    file = (months or _file_days(collector, date)) if date is not None else None
    days = covered(asked, file)
    filters = [_between(date, days)] if asked and days else []

    def section(*args, shape=None, only=filters) -> dict:
        return collector.section(*args, only, shape)

    def overview(data: dict, names: list[dict]) -> dict:
        return view.normalize("summary", data, names) | ({"each": each} if each else {})

    def trend(data: dict, names: list[dict]) -> dict:
        shown = view.normalize("trend", data, names)
        if months and days:  # its last date is the first of a month, and tells of all of it
            shown |= {"first": days[0].isoformat(), "last": days[1].isoformat()}
        return shown

    sections = [section("overview", "s_overview", "summary", {"columns": [amount]}, shape=overview)]
    before = time_before(days, file) if asked and days else None
    if before and sections[0]["state"] == "ok":
        now = sections[0]["view"]["columns"][0]
        compared = section(
            "before", "s_before", "summary", {"columns": [amount]},
            only=[_between(date, before)], shape=lambda data, _: view.before(data, before, now),
        )  # fmt: skip
        if compared["state"] != "error":  # nothing was sold then
            sections.append(compared)
    if columns.get("quantity") is not None:
        sections.append(
            section("quantity", "s_quantity", "summary", {"columns": [columns["quantity"]]})
        )
    if date is not None:
        period = sales_period(*days) if days and not months else "month"
        over_time = section(
            "trend", "s_trend", "trend", {"column": date, "period": period, "measure": total},
            shape=trend,
        )  # fmt: skip
        if over_time["state"] == "ok":  # the engine cannot tell whether the file has all of them
            shown = over_time["view"]
            if len(change.whole(shown)) == len(shown["points"]):
                over_time["warnings"] = [w for w in over_time["warnings"] if w["code"] != EDGES]
        sections.append(over_time)
        daily = section(
            "daily", "s_daily", "aggregate",
            {
                "group_by": [{"column": date, "period": "day"}],
                "measures": [total],
                "limit": view.MAX_GROUPS,
            },
            shape=view.average_day,
        )  # fmt: skip
        if daily["state"] != "ok" or daily["view"]:  # some files do not tell days
            sections.append(daily)
    for sid, title, role in (
        ("products", "s_products", "product"),
        ("categories", "s_categories", "category"),
    ):
        if columns.get(role) is not None:
            sections.append(
                section(
                    sid, title, "ranking", {"category": columns[role], "measure": total, "n": 5}
                )
            )
    if columns.get("location") is not None:
        sections.append(
            section(
                "locations",
                "s_locations",
                "aggregate",
                {
                    "group_by": [columns["location"]],
                    "measures": [total, {"fn": "count"}],
                    "sort_by": 0,
                    "order": "desc",
                    "limit": view.MAX_GROUPS,
                },
            )  # fmt: skip
        )
    if not filters:  # what is stored about equal rows is about the whole file
        sections.append(collector.quality("quality", "s_quality", profile))
    return sorted(sections, key=lambda section: READ.index(section["id"])), days


def _file_days(collector: Collector, date: int) -> Days | None:
    """The first and the last day of the file. Not shown by itself."""
    span = collector.section("span", "s_trend", "summary", {"columns": [date]})
    if span["state"] != "ok":
        return None
    stats = span["view"]["columns"][0]
    first, last = _date(stats.get("min")), _date(stats.get("max"))
    return (first, last) if first and last else None


def _between(column: int, days: Days) -> dict:
    return {"column": column, "op": "between", "value": [day.isoformat() for day in days]}


def sensitive_columns(names: list[str]) -> list[str]:
    return [name for name in names if SENSITIVE.search(name)]
