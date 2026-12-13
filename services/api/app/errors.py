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


class ServiceUnavailable(AppError):
    status_code, code, message = 503, "service_unavailable", "The service is not available."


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
        return JSONResponse(error_body(exc.code, exc.message), exc.status_code, headers)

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
