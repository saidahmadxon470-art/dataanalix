"""Every error leaves the API as {"error": {"code", "message"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pg8000.exceptions import DatabaseError, InterfaceError
from starlette.exceptions import HTTPException

logger = logging.getLogger("dataanalix.api")


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    message = "Something went wrong."

    def __init__(self, message: str | None = None):
        self.message = message or self.message
        super().__init__(self.message)


class Unauthorized(AppError):
    status_code, code, message = 401, "unauthorized", "A valid access token is required."


class NotFound(AppError):
    # Also used for rows owned by someone else, so their existence is not revealed.
    status_code, code, message = 404, "not_found", "Resource not found."


class Conflict(AppError):
    status_code, code, message = 409, "conflict", "Not possible in this state."


class RateLimited(AppError):
    status_code, code = 429, "rate_limited"
    message = "Too many requests. Wait a moment and try again."


class ServiceUnavailable(AppError):
    status_code, code, message = 503, "service_unavailable", "The service is not available."


class CodeRejected(AppError):
    """Why a sign-in code did not work. The web app has a message for each code."""

    def __init__(self, code: str):
        self.code = code
        self.status_code, message = {
            "code_wrong": (422, "The code is not right."),
            "code_expired": (409, "The code no longer works. Ask the bot for a new one."),
        }[code]
        super().__init__(message)


# Why a file was refused. The web app has a message for each code.
_REJECTIONS: dict[str, tuple[int, str]] = {
    "unsupported_type": (415, "Only CSV (.csv) and Excel (.xlsx) files are accepted."),
    "file_too_large": (413, "The file is larger than the allowed size."),
    "empty_file": (422, "The file has no data."),
    "not_utf8": (422, "Save the CSV file with UTF-8 encoding."),
    "malformed_csv": (422, "The CSV file is not well formed."),
    "invalid_xlsx": (422, "The file is not a valid Excel workbook."),
    "protected_workbook": (422, "Password-protected and .xls workbooks are not accepted."),
    "unsafe_workbook": (422, "Workbooks with macros or embedded objects are not accepted."),
    "archive_too_large": (422, "The workbook expands to too much data."),
    "too_many_columns": (422, "The file has too many columns."),
    "quota_exceeded": (409, "Your storage limit has been reached."),
    "upload_busy": (503, "Too many uploads are in progress. Try again shortly."),
}


class FileRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _REJECTIONS[code]
        super().__init__(message)


# Why cleaning could not be done. The web app has a message for each code.
_CLEANING: dict[str, tuple[int, str]] = {
    "clean_bad_column": (422, "The sheet has no such column."),
    "clean_wrong_type": (422, "This step does not fit the column's type."),
    "clean_bad_value": (422, "The value does not fit the column's type."),
    "clean_no_change": (422, "These steps change nothing."),
    "clean_empty_result": (422, "These steps would remove every row."),
    "clean_too_large": (413, "The cleaned file is larger than the allowed size."),
    "clean_stale": (409, "Preview the changes again before applying them."),
    "clean_busy": (503, "Too many cleaning jobs are running. Try again shortly."),
}


class CleanRejected(AppError):
    step: int | None = None  # which step could not be applied, from 0

    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _CLEANING[code]
        super().__init__(message)


# Why files could not be made into one. The web app has a message for each code.
_COMBINING: dict[str, tuple[int, str]] = {
    "combine_empty": (422, "One of the files has no rows."),
    "combine_bad_column": (422, "A file has no such column."),
    "combine_two_files": (422, "Columns can be looked up between two files only."),
    "combine_nothing_common": (422, "The files have no names in common."),
    "combine_too_wide": (422, "The new file would have too many columns."),
    "combine_too_large": (413, "The new file is larger than the allowed size."),
    "combine_not_ready": (409, "Look at the files again before saving."),
    "combine_busy": (503, "Too many files are being combined. Try again shortly."),
}


class CombineRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _COMBINING[code]
        super().__init__(message)


# Why an analysis could not be run. Most are returned as a failed result, not as an HTTP
# error. The web app has a message for each code.
_ANALYSIS: dict[str, tuple[int, str]] = {
    "analysis_bad_column": (422, "The sheet has no such column."),
    "analysis_wrong_type": (422, "This analysis does not fit the column's type."),
    "analysis_bad_filter": (422, "A filter is not valid for its column."),
    "analysis_bad_parameter": (422, "A setting of the analysis is not valid."),
    "analysis_too_many_groups": (422, "The result would have too many groups."),
    "analysis_too_large": (413, "The data is too large for this analysis."),
    "analysis_timeout": (503, "The analysis took too long and was stopped."),
    "analysis_failed": (500, "The analysis could not be completed."),
    "analysis_busy": (503, "Too many analyses are running. Try again shortly."),
}


class AnalysisRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _ANALYSIS[code]
        super().__init__(message)


# Why a chart cannot be drawn or saved. The web app has a message for each code.
_CHART: dict[str, tuple[int, str]] = {
    "chart_needs_order": (422, "A line needs dates or numbers along the bottom."),
    "chart_needs_split": (422, "A stacked chart needs a column to stack by."),
    "chart_not_additive": (422, "Only counts and sums add up to a whole."),
    "chart_negative_values": (422, "Parts of a whole cannot be negative."),
    "chart_not_ready": (409, "The file is still being read. Try again shortly."),
    "chart_unreadable_file": (422, "The file could not be read."),
}


class ChartRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _CHART[code]
        super().__init__(message)


# Why the analyst could not take a question. The web app has a message for each code.
_ANALYST: dict[str, tuple[int, str]] = {
    "analyst_not_ready": (409, "The file is still being read. Try again shortly."),
    "analyst_unreadable_file": (422, "The file could not be read."),
    "analyst_bad_sheet": (422, "The sheet cannot be analysed."),
    "analyst_no_dataset": (409, "This conversation has no dataset to analyse."),
    "analyst_bad_question": (422, "Write a question of up to 1000 characters."),
    "analyst_plan_not_found": (404, "That plan was not found."),
    "analyst_plan_already_run": (409, "This plan was already run."),
    "analyst_plan_stale": (409, "The dataset changed since this plan was made. Ask again."),
    "analyst_pick_needed": (422, "Pick one of the offered names for each that was not found."),
}


class AnalystRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _ANALYST[code]
        super().__init__(message)


# Why a report could not be made. The web app has a message for each code.
_REPORTS: dict[str, tuple[int, str]] = {
    "report_bad_columns": (422, "Those columns cannot be used for this report."),
    "report_no_amount_column": (
        422,
        "No numeric sales column was found. Choose the column that holds the sales amount.",
    ),
    "report_bad_runs": (422, "Choose between 1 and 12 finished calculations of this dataset."),
    "report_unsupported_run": (422, "This kind of calculation cannot be put in a report yet."),
    "report_sensitive_column": (
        422,
        "A column looks like personal data (an e-mail, phone or card). Confirm to include it.",
    ),
    "report_not_ready": (409, "The file is still being read. Try again in a moment."),
    "report_no_dates": (422, "The file has no date column, so days cannot be chosen."),
    "report_no_rows": (422, "The file has no sales in these days."),
    "report_nothing_to_show": (422, "Nothing could be calculated for this report."),
    "report_too_large": (413, "The report is larger than the allowed size."),
    "report_busy": (503, "Too many reports are being made. Try again shortly."),
    "report_not_available": (409, "This report has no file."),
}


class ReportRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _REPORTS[code]
        super().__init__(message)


# Why an AI request failed. The web app has a message for each code; none quotes the provider.
_AI: dict[str, tuple[int, str]] = {
    "ai_unavailable": (503, "The AI provider is not available."),
    "ai_misconfigured": (503, "The AI provider is not set up correctly."),
    "ai_rate_limited": (429, "The AI provider is busy. Try again shortly."),
    "ai_timeout": (504, "The AI provider took too long to answer."),
    "ai_bad_request": (502, "The AI provider did not accept the request."),
    "ai_bad_response": (502, "The AI provider returned an answer that cannot be used."),
    "ai_failed": (502, "The AI provider could not complete the request."),
    "ai_input_too_large": (413, "The request is longer than the allowed size."),
    "ai_too_many_requests": (429, "Too many AI requests. Wait a moment and try again."),
}


class AIRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _AI[code]
        super().__init__(message)


# Why a limit was reached. The web app has a message for each `limit_<metric>` code.
_LIMITS: dict[str, str] = {
    "ai_requests": "AI request",
    "ai_tokens": "AI token",
    "analyses": "analysis",
    "reports": "report",
    "uploads": "upload",
    "upload_bytes": "upload size",
    "file_bytes": "file size",
    "projects": "project",
    "datasets": "dataset",
}
LIMIT_SQLSTATE = "DL001"  # raised by the database when a project or dataset total is reached


def _limit_message(metric: str) -> str:
    if metric == "ai_global":
        return "The service has reached its daily AI capacity. Try again tomorrow."
    return f"Your {_LIMITS.get(metric, metric)} limit has been reached. See Usage for details."


def _limit_details(metric, period, used, limit, resets_at) -> list[dict]:
    # The operator-wide ceiling is made of other people's usage: only its reset time is shown.
    shown = metric != "ai_global"
    return [
        {
            "metric": metric,
            "period": period,
            "used": used if shown else None,
            "limit": limit if shown else None,
            "resets_at": resets_at.isoformat() if resets_at else None,
        }
    ]


class LimitReached(AppError):
    """A usage limit stopped this request before any work was done (429)."""

    status_code = 429

    def __init__(self, metric: str, period: str, used=None, limit=None, resets_at=None):
        self.code = f"limit_{metric}"
        self.details = _limit_details(metric, period, used, limit, resets_at)
        super().__init__(_limit_message(metric))


class AILimitReached(AIRejected):
    """The same, for an AI call: optional AI steps catch AIRejected and carry on without it."""

    def __init__(self, metric: str, period: str, used=None, limit=None, resets_at=None):
        self.code = f"limit_{metric}"
        self.status_code = 429
        self.details = _limit_details(metric, period, used, limit, resets_at)
        AppError.__init__(self, _limit_message(metric))


def limit_from_database_error(exc: Exception) -> LimitReached:
    """`limit_reached:<metric>:total:<used>:<limit>` as written by the database trigger."""
    fields = exc.args[0] if exc.args else {}
    parts = str(fields.get("M", "") if isinstance(fields, dict) else "").split(":")
    try:
        return LimitReached(parts[1], parts[2], int(parts[3]), int(parts[4]))
    except (IndexError, ValueError):
        return LimitReached("projects", "total")


# PostgreSQL error codes (SQLSTATE) that a client can see.
_CONFLICT = (409, "conflict")
_INVALID = (422, "invalid_value", "A value is not allowed.")
_UNAVAILABLE = (503, "service_unavailable", "The database is not available.")
_SQLSTATES: dict[str, tuple[int, str, str]] = {
    "23505": (*_CONFLICT, "A record with these values already exists."),
    "23503": (*_CONFLICT, "A related record no longer exists."),
    "23502": _INVALID,
    "23514": _INVALID,
    "42501": (403, "forbidden", "You are not allowed to do this."),
    "57014": _UNAVAILABLE,  # statement timeout
}
# Whole classes: data exceptions, connection trouble, out of resources, shutting down.
_SQLSTATE_CLASSES = {"22": _INVALID, "08": _UNAVAILABLE, "53": _UNAVAILABLE, "57": _UNAVAILABLE}


def sqlstate(exc: Exception) -> str:
    fields = exc.args[0] if exc.args else None
    return fields.get("C", "") if isinstance(fields, dict) else ""


def error_body(code: str, message: str, details: list | None = None) -> dict:
    error: dict = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        if exc.status_code == 429 and exc.code == "rate_limited":
            headers = {"Retry-After": "30"}
        details = getattr(exc, "details", None)
        return JSONResponse(error_body(exc.code, exc.message, details), exc.status_code, headers)

    @app.exception_handler(RequestValidationError)
    def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # The rejected input is not echoed back.
        details = [
            {"field": ".".join(str(part) for part in e["loc"]), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(error_body("validation_error", "Invalid request.", details), 422)

    @app.exception_handler(HTTPException)
    def handle_http(_: Request, exc: HTTPException) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        return JSONResponse(error_body(code, str(exc.detail)), exc.status_code, exc.headers)

    @app.exception_handler(DatabaseError)
    def handle_database(_: Request, exc: DatabaseError) -> JSONResponse:
        code = sqlstate(exc)
        if code == LIMIT_SQLSTATE:  # a total limit refused by the database itself
            limit = limit_from_database_error(exc)
            return JSONResponse(error_body(limit.code, limit.message, limit.details), 429)
        known = _SQLSTATES.get(code) or _SQLSTATE_CLASSES.get(code[:2])
        if known is None:
            logger.error("Unexpected database error", exc_info=exc)
            return JSONResponse(error_body("internal_error", AppError.message), 500)
        status, error_code, message = known
        if status in (403, 503):
            logger.error("Database error %s: %s", code, exc)
        return JSONResponse(error_body(error_code, message), status)

    @app.exception_handler(InterfaceError)
    def handle_connection(_: Request, exc: InterfaceError) -> JSONResponse:
        logger.error("Database connection failed: %s", exc)
        status, error_code, message = _UNAVAILABLE
        return JSONResponse(error_body(error_code, message), status)

    # A database that accepts the connection but does not answer (stopped, frozen, overloaded)
    # ends in the driver's socket timeout, or a reset: also "unavailable", not an internal error.
    @app.exception_handler(TimeoutError)
    @app.exception_handler(ConnectionError)
    def handle_unresponsive(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Database did not respond: %s", type(exc).__name__)
        status, error_code, message = _UNAVAILABLE
        return JSONResponse(error_body(error_code, message), status)


# Why a knowledge action was refused. The web app has a message for each code.
_KNOWLEDGE: dict[str, tuple[int, str]] = {
    "knowledge_forbidden": (403, "Only knowledge administrators can do this."),
    "knowledge_unsafe": (422, "The text contains instructions or code that cannot be accepted."),
    "knowledge_duplicate": (409, "The same wording already exists."),
    "knowledge_slug_taken": (409, "An entry with this name already exists."),
    "knowledge_needs_source": (422, "Choose a source before this can be reviewed."),
    "knowledge_not_pending": (409, "This version is not waiting for review."),
    "knowledge_bad_state": (409, "This version cannot be changed that way."),
    "knowledge_self_review": (403, "Someone else must review what you wrote."),
    "knowledge_entry_archived": (409, "This entry is archived."),
    "knowledge_note_required": (422, "Write a note explaining the decision."),
    "knowledge_workspace_required": (422, "A private entry needs a workspace."),
    "knowledge_import_invalid": (422, "The import file is not valid."),
}


class KnowledgeRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _KNOWLEDGE[code]
        super().__init__(message)


class Forbidden(AppError):
    status_code, code, message = 403, "forbidden", "You are not allowed to do this."


_SETTINGS: dict[str, tuple[int, str]] = {
    "avatar_too_large": (413, "The picture is larger than 1 MB."),
    "avatar_type": (415, "Use a PNG, JPEG or WebP picture."),
    "avatar_empty": (422, "The picture is empty."),
    "confirm_mismatch": (422, "What you typed does not confirm deleting this account."),
    "deletion_incomplete": (
        503,
        "Your data was removed but some files could not be deleted yet. Try again.",
    ),
    "no_avatar": (404, "There is no picture."),
}


class SettingsRejected(AppError):
    def __init__(self, code: str):
        self.code = code
        self.status_code, message = _SETTINGS[code]
        super().__init__(message)
